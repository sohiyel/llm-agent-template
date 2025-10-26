"""Tool execution logic with retry and error handling."""

import json
import logging
from dataclasses import dataclass

import jsonschema
from langsmith import traceable
from langsmith.run_helpers import get_current_run_tree

from backend.providers.base import LLMProviderOptions, LLMResponse
from backend.tools import get_registry

logger = logging.getLogger(__name__)

# Constants for tool execution
MAX_CONSECUTIVE_TOOL_FAILURES = 3
TOOL_USE_PLACEHOLDER_MESSAGE = "[Using tools to answer your question]"
EMPTY_RESPONSE_FALLBACK = "I apologize, but I'm unable to provide a response at this time. Please try again."


@dataclass
class ToolExecutionResult:
    """Result from executing tools in an agentic loop."""

    final_response: LLMResponse
    tool_messages: list[dict]
    iterations: int
    consecutive_failures: int


class ToolExecutor:
    """Executes tools in an agentic loop with the LLM."""

    def __init__(self, settings):
        """Initialize tool executor with settings.

        Args:
            settings: Application settings object
        """
        self.settings = settings
        self.max_iterations = settings.tools_max_iterations
        self.max_consecutive_failures = MAX_CONSECUTIVE_TOOL_FAILURES

    async def execute_tool_loop(
        self,
        initial_response: LLMResponse,
        conversation_history: list[dict],
        provider,
        provider_options: LLMProviderOptions,
        tools: list[dict] | None,
        tool_choice: str | None,
    ) -> ToolExecutionResult:
        """Execute tool calls in a loop until completion.

        Args:
            initial_response: Initial LLM response that may contain tool calls
            conversation_history: Conversation context
            provider: LLM provider instance
            provider_options: Provider options for follow-up calls
            tools: Tool definitions for LLM
            tool_choice: Tool choice setting for LLM

        Returns:
            ToolExecutionResult with final response and metadata
        """
        llm_response = initial_response
        tool_iteration = 0
        consecutive_failures = 0
        tool_messages_for_memory = []

        while (
            llm_response.tool_calls
            and tools
            and tool_iteration < self.max_iterations
            and consecutive_failures < self.max_consecutive_failures
        ):
            tool_iteration += 1
            logger.info(
                "LLM requested %d tool calls (iteration %d/%d)",
                len(llm_response.tool_calls),
                tool_iteration,
                self.max_iterations,
            )

            registry = get_registry()
            iteration_has_failure = False

            # Add assistant message with tool calls ONCE per iteration
            conversation_history.append(
                {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": llm_response.tool_calls,
                }
            )

            # Execute each tool call
            for tool_call in llm_response.tool_calls:
                tool_name = tool_call["function"]["name"]
                tool_args_json = tool_call["function"]["arguments"]

                logger.debug("Executing tool: %s with args: %s", tool_name, tool_args_json)

                results_text, tool_failed = await self._execute_single_tool(
                    tool_name, tool_args_json, tool_call["id"], registry
                )

                if tool_failed:
                    iteration_has_failure = True

                # Append tool result to conversation
                if results_text:
                    conversation_history.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call["id"],
                            "content": results_text,
                        }
                    )
                    tool_messages_for_memory.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call["id"],
                            "content": results_text,
                            "tool_name": tool_name,
                        }
                    )

            # Update consecutive failure counter
            if iteration_has_failure:
                consecutive_failures += 1
                logger.warning(
                    "Tool iteration %d had failures (consecutive: %d/%d)",
                    tool_iteration,
                    consecutive_failures,
                    self.max_consecutive_failures,
                )
            else:
                consecutive_failures = 0

            # Make follow-up LLM call with tool results
            follow_up_tools = tools if tool_iteration < self.max_iterations else None
            follow_up_tool_choice = tool_choice if tool_iteration < self.max_iterations else None

            if follow_up_tools is None:
                logger.info("Disabling tools for follow-up call (iteration limit reached)")

            follow_up_options = LLMProviderOptions(
                model=provider_options.model,
                temperature=provider_options.temperature,
                max_tokens=provider_options.max_tokens,
                timeout=provider_options.timeout,
                stream=provider_options.stream,
                tools=follow_up_tools,
                tool_choice=follow_up_tool_choice,
            )

            # Convert conversation to prompt for provider
            from backend.orchestrator.prompts import PromptTemplates

            prompt_str = PromptTemplates.format_conversation_for_provider(conversation_history)
            llm_response = await provider.generate(prompt_str, follow_up_options)

        # Ensure response has content
        llm_response = self._ensure_response_content(llm_response, tool_iteration, consecutive_failures)

        return ToolExecutionResult(
            final_response=llm_response,
            tool_messages=tool_messages_for_memory,
            iterations=tool_iteration,
            consecutive_failures=consecutive_failures,
        )

    async def _execute_single_tool(
        self, tool_name: str, tool_args_json: str, tool_call_id: str, registry
    ) -> tuple[str, bool]:
        """Execute a single tool call.

        Args:
            tool_name: Name of the tool to execute
            tool_args_json: JSON string of tool arguments
            tool_call_id: Unique ID for this tool call
            registry: Tool registry instance

        Returns:
            Tuple of (results_text, tool_failed)
        """
        try:
            # Parse arguments
            tool_args = json.loads(tool_args_json)

            # Execute tool with tracing
            results_text, tool_failed = await self._execute_tool_with_tracing(tool_name, tool_args, registry)
            return results_text, tool_failed

        except json.JSONDecodeError as e:
            error_msg = f"Failed to parse tool arguments: {str(e)}"
            logger.error(error_msg)
            return f"Error: {error_msg}", True
        except Exception as e:
            error_msg = f"Tool execution failed: {str(e)}"
            logger.error("Tool execution failed: %s", str(e), exc_info=True)
            return f"Error: {error_msg}", True

    @traceable(name="tool_execution", run_type="tool")
    async def _execute_tool_with_tracing(
        self, tool_name: str, tool_args: dict, registry
    ) -> tuple[str, bool]:
        """Execute a tool with tracing.

        Args:
            tool_name: Name of the tool
            tool_args: Parsed tool arguments
            registry: Tool registry

        Returns:
            Tuple of (results_text, tool_failed)
        """
        results_text = None
        tool_failed = False

        try:
            # Get tool from registry
            tool = registry.get(tool_name)
            if not tool:
                error_msg = f"Tool '{tool_name}' not found in registry"
                logger.error(error_msg)
                return f"Error: {error_msg}", True

            # Validate arguments
            try:
                jsonschema.validate(instance=tool_args, schema=tool.input_schema)
            except jsonschema.ValidationError as ve:
                error_msg = f"Invalid arguments for tool '{tool_name}': {ve.message}"
                logger.error(error_msg)
                return f"Error: {error_msg}", True

            # Execute tool
            tool_result = await tool.execute(**tool_args)

            # Prepare tool response
            if tool_result.success:
                logger.info(
                    "Tool %s executed successfully: %d results",
                    tool_name,
                    len(tool_result.data.get("results", [])) if tool_result.data else 0,
                )

                # Use pre-formatted markdown if available
                if tool_result.metadata and "formatted_markdown" in tool_result.metadata:
                    results_text = tool_result.metadata["formatted_markdown"]
                elif tool_result.data:
                    results_text = str(tool_result.data)
                else:
                    results_text = "No results found."

                # Add metadata to trace
                self._add_success_metadata(tool_name, tool_result)
            else:
                error_msg = f"Tool execution failed: {tool_result.error}"
                logger.error("Tool %s failed: %s", tool_name, tool_result.error)
                results_text = error_msg
                tool_failed = True

                # Add error to trace
                self._add_error_metadata(tool_name, tool_result)

        except Exception as e:
            error_msg = f"Tool execution failed: {str(e)}"
            logger.error("Tool execution failed: %s", str(e), exc_info=True)
            results_text = f"Error: {error_msg}"
            tool_failed = True

        return results_text, tool_failed

    def _add_success_metadata(self, tool_name: str, tool_result):
        """Add success metadata to trace."""
        run_tree = get_current_run_tree()
        if run_tree:
            run_tree.extra = {
                **(run_tree.extra or {}),
                "tool_name": tool_name,
                "success": True,
                "num_results": len(tool_result.data.get("results", [])) if tool_result.data else 0,
            }

    def _add_error_metadata(self, tool_name: str, tool_result):
        """Add error metadata to trace."""
        run_tree = get_current_run_tree()
        if run_tree:
            run_tree.extra = {
                **(run_tree.extra or {}),
                "tool_name": tool_name,
                "success": False,
                "error": tool_result.error,
            }

    def _ensure_response_content(
        self, response: LLMResponse, iterations: int, consecutive_failures: int
    ) -> LLMResponse:
        """Ensure response has content, provide fallback if needed.

        Args:
            response: LLM response to check
            iterations: Number of tool iterations executed
            consecutive_failures: Number of consecutive failures

        Returns:
            Response with guaranteed content
        """
        if not response.content or response.content.strip() == "":
            logger.warning(
                "LLM response has empty content after tool execution, using fallback. "
                "Tool iterations: %d, consecutive failures: %d",
                iterations,
                consecutive_failures,
            )

            # Provide context-aware fallback
            if iterations > 0 and consecutive_failures >= MAX_CONSECUTIVE_TOOL_FAILURES:
                response.content = (
                    "I attempted to search for information to answer your question, "
                    "but encountered technical difficulties. Please try again or rephrase your question."
                )
            elif iterations > 0:
                response.content = (
                    "I searched for relevant information but was unable to formulate a complete response. "
                    "Please try asking your question in a different way."
                )
            else:
                response.content = EMPTY_RESPONSE_FALLBACK

        return response
