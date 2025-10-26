import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, cleanup } from "@testing-library/react";
import App from "./App";
import * as useServerStatusModule from "./lib/useServerStatus";

// Mock the useServerStatus hook
vi.mock("./lib/useServerStatus");

describe("App", () => {
  afterEach(() => {
    cleanup();
    vi.clearAllMocks();
  });

  it("renders the app header", () => {
    vi.spyOn(useServerStatusModule, "useServerStatus").mockReturnValue({
      statusPayload: { status: "ok", app: "Test App", environment: "test" },
      isLoading: false,
      error: undefined,
    });

    render(<App />);
    expect(screen.getByText("LLM Agent Template")).toBeInTheDocument();
  });

  it("displays loading state when checking backend", () => {
    vi.spyOn(useServerStatusModule, "useServerStatus").mockReturnValue({
      statusPayload: undefined,
      isLoading: true,
      error: undefined,
    });

    render(<App />);
    expect(screen.getByText("Probing backend status...")).toBeInTheDocument();
  });

  it("displays online status when backend is available", () => {
    vi.spyOn(useServerStatusModule, "useServerStatus").mockReturnValue({
      statusPayload: { status: "ok", app: "Test App", environment: "test" },
      isLoading: false,
      error: undefined,
    });

    render(<App />);
    expect(screen.getByText("Backend online")).toBeInTheDocument();
  });

  it("displays error message when backend check fails", () => {
    const testError = new Error("Connection failed");
    vi.spyOn(useServerStatusModule, "useServerStatus").mockReturnValue({
      statusPayload: undefined,
      isLoading: false,
      error: testError,
    });

    render(<App />);
    expect(screen.getByText("Backend error: Connection failed")).toBeInTheDocument();
  });

  it("renders the settings panel with RAG and Web Search toggles", () => {
    vi.spyOn(useServerStatusModule, "useServerStatus").mockReturnValue({
      statusPayload: { status: "ok", app: "Test App", environment: "test" },
      isLoading: false,
      error: undefined,
    });

    render(<App />);
    expect(screen.getByLabelText(/enable rag/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/enable web search/i)).toBeInTheDocument();
  });

  it("renders the message input form", () => {
    vi.spyOn(useServerStatusModule, "useServerStatus").mockReturnValue({
      statusPayload: { status: "ok", app: "Test App", environment: "test" },
      isLoading: false,
      error: undefined,
    });

    render(<App />);
    expect(screen.getByLabelText("Message input")).toBeInTheDocument();
  });
});
