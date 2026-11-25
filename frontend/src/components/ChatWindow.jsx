import MessageInput from "./MessageInput";
import MessageList from "./MessageList";

export default function ChatWindow({ messages, isSending, isLoading, error, onDismissError, onSend }) {
  return (
    <main className="chat-window">
      {isLoading ? (
        <div className="chat-status">Loading conversation…</div>
      ) : (
        <MessageList messages={messages} isSending={isSending} />
      )}

      {error && (
        <div className="error-banner" role="alert">
          <span>{error}</span>
          <button onClick={onDismissError} aria-label="Dismiss error">
            ×
          </button>
        </div>
      )}

      <MessageInput onSend={onSend} disabled={isSending || isLoading} />
    </main>
  );
}
