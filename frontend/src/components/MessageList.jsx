import { useEffect, useRef, useState } from "react";
import { api } from "../services/api";

const SLOW_REPLY_MS = 8000;

// Shows "..." and, if the reply is slow, a reassuring note.
function TypingIndicator() {
  const [isSlow, setIsSlow] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setIsSlow(true), SLOW_REPLY_MS);
    return () => clearTimeout(timer); // cleanup when the reply arrives
  }, []);

  return (
    <div className="message message-assistant">
      <div className="message-role">Assistant</div>
      <div className="typing-indicator" aria-label="Assistant is typing">
        <span />
        <span />
        <span />
      </div>
      {isSlow && (
        <div className="typing-note">Still thinking… local AI models can take up to a minute.</div>
      )}
    </div>
  );
}

const SUGGESTIONS = [
  "How many annual leaves are available?",
  "What is the work-from-home policy?",
  "What is the notice period for confirmed employees?",
];

// Citations under an assistant reply. Clicking one opens the PDF at that page,
// so users can check the answer against the original policy.
function Sources({ sources }) {
  async function open(source) {
    try {
      await api.openDocument(source.document_id, source.page);
    } catch (err) {
      window.alert(`Could not open the document: ${err.message}`);
    }
  }

  return (
    <div className="message-sources">
      <span>Sources:</span>
      {sources.map((source, i) => (
        <button
          key={`${source.document_id}-${source.page}`}
          className="source-chip"
          onClick={() => open(source)}
          title="Open the document at this page"
        >
          [{i + 1}] {source.title}, p. {source.page}
        </button>
      ))}
    </div>
  );
}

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
        <p>Ask about the company's HR policies. For example:</p>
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
          {message.sources?.length > 0 && <Sources sources={message.sources} />}
        </div>
      ))}

      {isSending && <TypingIndicator />}
      <div ref={bottomRef} />
    </div>
  );
}
