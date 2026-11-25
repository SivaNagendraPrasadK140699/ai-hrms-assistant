import { useEffect, useRef } from "react";

const SUGGESTIONS = [
  "How many annual leaves are available?",
  "What is the work-from-home policy?",
  "Get details for employee EMP001",
];

export default function MessageList({ messages, isSending }) {
  const bottomRef = useRef(null);

  // Keep the newest message in view.
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isSending]);

  if (messages.length === 0 && !isSending) {
    return (
      <div className="chat-empty">
        <h2>How can I help you today?</h2>
        <p>Ask about HR policies or employee information. For example:</p>
        <ul>
          {SUGGESTIONS.map((s) => (
            <li key={s}>{s}</li>
          ))}
        </ul>
      </div>
    );
  }

  return (
    <div className="message-list">
      {messages.map((message) => (
        <div
          key={message.id}
          className={`message message-${message.role} ${message.pending ? "pending" : ""}`}
        >
          <div className="message-role">{message.role === "user" ? "You" : "Assistant"}</div>
          <div className="message-content">{message.content}</div>
        </div>
      ))}

      {isSending && (
        <div className="message message-assistant">
          <div className="message-role">Assistant</div>
          <div className="typing-indicator" aria-label="Assistant is typing">
            <span />
            <span />
            <span />
          </div>
        </div>
      )}
      <div ref={bottomRef} />
    </div>
  );
}
