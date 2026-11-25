import ChatWindow from "./components/ChatWindow";
import Sidebar from "./components/Sidebar";
import { useChat } from "./hooks/useChat";

export default function App() {
  const chat = useChat();

  return (
    <div className="app">
      <Sidebar
        conversations={chat.conversations}
        activeConversationId={chat.activeConversationId}
        onSelect={chat.selectConversation}
        onNewConversation={chat.startNewConversation}
        disabled={chat.isSending}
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
