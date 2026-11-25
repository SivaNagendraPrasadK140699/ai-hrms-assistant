function formatDate(isoString) {
  return new Date(isoString).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function Sidebar({
  conversations,
  activeConversationId,
  onSelect,
  onNewConversation,
  disabled,
}) {
  return (
    <aside className="sidebar">
      <div className="sidebar-header">
        <h1>HRMS Assistant</h1>
        <button className="new-chat-btn" onClick={onNewConversation} disabled={disabled}>
          + New conversation
        </button>
      </div>

      <nav className="conversation-list" aria-label="Chat history">
        {conversations.length === 0 && <p className="sidebar-empty">No conversations yet</p>}

        {conversations.map((conversation) => (
          <button
            key={conversation.id}
            className={`conversation-item ${conversation.id === activeConversationId ? "active" : ""}`}
            onClick={() => onSelect(conversation.id)}
            disabled={disabled}
            title={conversation.title}
          >
            <span className="conversation-title">{conversation.title}</span>
            <span className="conversation-date">{formatDate(conversation.updated_at)}</span>
          </button>
        ))}
      </nav>
    </aside>
  );
}
