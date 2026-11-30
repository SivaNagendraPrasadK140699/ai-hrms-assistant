import ChatWindow from "../components/ChatWindow";
import Sidebar from "../components/Sidebar";
import { useAuth } from "../context/AuthContext";
import { useChat } from "../hooks/useChat";

export default function ChatPage() {
  const { user, logout } = useAuth();
  const chat = useChat();

  return (
    <div className="app">
      <Sidebar
        conversations={chat.conversations}
        activeConversationId={chat.activeConversationId}
        onSelect={chat.selectConversation}
        onNewConversation={chat.startNewConversation}
        disabled={chat.isSending}
        user={user}
        onLogout={logout}
      />
      <ChatWindow
        messages={chat.messages}
        isSending={chat.isSending}
        isLoading={chat.isLoadingConversation}
        error={chat.error}
        onDismissError={chat.dismissError}
        onSend={chat.sendMessage}
      />
    </div>
  );
}
