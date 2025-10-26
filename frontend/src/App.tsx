import { useMemo } from "react";

import { useServerStatus } from "./lib/useServerStatus";
import { useChat } from "./lib/useChat";
import { MessageList } from "./components/MessageList";
import { ChatInput } from "./components/ChatInput";
import { SettingsPanel } from "./components/SettingsPanel";
import { DocumentIngestion } from "./components/DocumentIngestion";
import "./App.css";

function formatStatus(status: string | undefined, error: Error | undefined) {
  if (error) {
    return `Backend error: ${error.message}`;
  }
  if (!status) {
    return "Checking backend...";
  }
  return status === "ok" ? "Backend online" : "Backend offline";
}

export default function App() {
  const { statusPayload, isLoading: statusLoading, error: statusError } = useServerStatus();
  const {
    messages,
    isLoading: chatLoading,
    sessionId,
    settings,
    sendMessage,
    updateSettings,
  } = useChat();

  const statusLabel = useMemo(
    () => formatStatus(statusPayload?.status, statusError),
    [statusPayload, statusError]
  );

  const isBackendOnline = statusPayload?.status === "ok";

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="app-header__content">
          <h1>LLM Agent Template</h1>
          <div className="app-header__status">
            <span
              className={`status-indicator ${isBackendOnline ? "status-indicator--online" : "status-indicator--offline"}`}
              aria-label={statusLabel}
            />
            <p>{statusLoading ? "Probing backend status..." : statusLabel}</p>
          </div>
        </div>
        {sessionId && (
          <div className="app-header__session">
            Session: <code>{sessionId}</code>
          </div>
        )}
      </header>

      <main className="app-content">
        <div className="app-layout">
          <div className="app-layout__main">
            <section className="chat-section">
              <MessageList messages={messages} isLoading={chatLoading} />
            </section>

            <div className="input-section">
              <ChatInput
                onSend={sendMessage}
                disabled={!isBackendOnline || chatLoading}
                placeholder="Type your message... (Ctrl+Enter to send)"
              />
            </div>
          </div>

          <aside className="app-layout__sidebar">
            <DocumentIngestion disabled={!isBackendOnline} />
            <SettingsPanel
              settings={settings}
              onSettingsChange={updateSettings}
              disabled={chatLoading}
            />
          </aside>
        </div>
      </main>
    </div>
  );
}
