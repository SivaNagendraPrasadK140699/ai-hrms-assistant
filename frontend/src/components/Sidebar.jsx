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
  onOpenDocuments, // null for users who may not manage documents
  isDocumentsOpen,
  disabled,
  user,
  onLogout,
}) {
  return (
    <aside className="sidebar">
      <div className="sidebar-header">
        <h1>HRMS Assistant</h1>
        <button className="new-chat-btn" onClick={onNewConversation} disabled={disabled}>
          + New conversation
        </button>
        {onOpenDocuments && (
          <button
            className={`new-chat-btn documents-nav-btn ${isDocumentsOpen ? "active" : ""}`}
            onClick={onOpenDocuments}
            disabled={disabled}
          >
            📄 HR Documents
          </button>
        )}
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

      <div className="sidebar-footer">
        <div className="sidebar-user">
          <span className="sidebar-user-name">{user.full_name}</span>
          <span className="sidebar-user-role">{user.role}</span>
        </div>
        <button className="logout-btn" onClick={onLogout}>
          Log out
        </button>
      </div>
    </aside>
  );
}
