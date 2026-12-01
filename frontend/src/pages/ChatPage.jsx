import { useState } from "react";
import ChatWindow from "../components/ChatWindow";
import Sidebar from "../components/Sidebar";
import { useAuth } from "../context/AuthContext";
import { useChat } from "../hooks/useChat";
import DocumentsPage from "./DocumentsPage";

// Hiding the Documents button from employees is only for a cleaner UI.
// The real protection is on the backend, which returns 403 for employees.
const DOCUMENT_MANAGER_ROLES = ["hr", "admin"];

export default function ChatPage() {
  const { user, logout } = useAuth();
  const chat = useChat();
  const [view, setView] = useState("chat"); // "chat" | "documents"

  const canManageDocuments = DOCUMENT_MANAGER_ROLES.includes(user.role);

  return (
    <div className="app">
      <Sidebar
        conversations={chat.conversations}
        activeConversationId={view === "chat" ? chat.activeConversationId : null}
        onSelect={(id) => {
          setView("chat");
          chat.selectConversation(id);
        }}
        onNewConversation={() => {
          setView("chat");
          chat.startNewConversation();
        }}
        onOpenDocuments={canManageDocuments ? () => setView("documents") : null}
        isDocumentsOpen={view === "documents"}
        disabled={chat.isSending}
        user={user}
        onLogout={logout}
      />
      {view === "documents" ? (
        <DocumentsPage onBack={() => setView("chat")} />
      ) : (
        <ChatWindow
          messages={chat.messages}
          isSending={chat.isSending}
          isLoading={chat.isLoadingConversation}
          error={chat.error}
          onDismissError={chat.dismissError}
          onSend={chat.sendMessage}
        />
      )}
    </div>
  );
}
