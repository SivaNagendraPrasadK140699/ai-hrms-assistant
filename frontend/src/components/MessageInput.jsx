import { useState } from "react";

const MAX_LENGTH = 4000; // keep in sync with MAX_MESSAGE_LENGTH in backend/app/schemas/chat.py

export default function MessageInput({ onSend, disabled }) {
  const [text, setText] = useState("");

  async function submit() {
    const trimmed = text.trim();
    if (!trimmed || disabled) return;

    setText(""); // clear immediately for a snappy feel...
    const ok = await onSend(trimmed);
    if (!ok) setText(trimmed); // ...but restore the text if sending failed
  }

  function handleKeyDown(event) {
    // Enter sends; Shift+Enter inserts a new line.
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submit();
    }
  }

  return (
    <form
      className="message-input"
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
    >
      <textarea
        value={text}
        onChange={(event) => setText(event.target.value)}
        onKeyDown={handleKeyDown}
        placeholder="Type your message…  (Enter to send, Shift+Enter for new line)"
        maxLength={MAX_LENGTH}
        rows={2}
        disabled={disabled}
        autoFocus
      />
      <button type="submit" disabled={disabled || !text.trim()}>
        Send
      </button>
    </form>
  );
}
