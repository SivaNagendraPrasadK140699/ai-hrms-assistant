// All chat state and behaviour lives here; components only render it.

import { useCallback, useEffect, useState } from "react";
import { api } from "../services/api";

export function useChat() {
  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [isSending, setIsSending] = useState(false);
  const [isLoadingConversation, setIsLoadingConversation] = useState(false);
  const [error, setError] = useState(null);

  const refreshConversations = useCallback(async () => {
    try {
      setConversations(await api.listConversations());
    } catch (err) {
      setError(err.message);
    }
  }, []);

  // Load the sidebar once when the page opens.
  useEffect(() => {
    refreshConversations();
  }, [refreshConversations]);

  const selectConversation = useCallback(async (conversationId) => {
    setError(null);
    setIsLoadingConversation(true);
    try {
      const conversation = await api.getConversation(conversationId);
      setActiveConversationId(conversation.id);
      setMessages(conversation.messages);
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoadingConversation(false);
    }
  }, []);

  const startNewConversation = useCallback(() => {
    setActiveConversationId(null);
    setMessages([]);
    setError(null);
  }, []);

  // Returns true on success so the input box knows whether to keep the text.
  const sendMessage = useCallback(
    async (text) => {
      // Optimistic update: show the user's message immediately, before the
      // server answers. It is replaced by the saved version on success.
      const tempId = `pending-${Date.now()}`;
      setMessages((prev) => [...prev, { id: tempId, role: "user", content: text, pending: true }]);
      setIsSending(true);
      setError(null);

      try {
        const result = await api.sendMessage(text, activeConversationId);
        setMessages((prev) => [
          ...prev.filter((m) => m.id !== tempId),
          result.user_message,
          result.assistant_message,
        ]);
        setActiveConversationId(result.conversation_id);
        refreshConversations();
        return true;
      } catch (err) {
        setMessages((prev) => prev.filter((m) => m.id !== tempId));
        setError(err.message);
        return false;
      } finally {
        setIsSending(false);
      }
    },
    [activeConversationId, refreshConversations],
  );

  return {
    conversations,
    activeConversationId,
    messages,
    isSending,
    isLoadingConversation,
    error,
    dismissError: () => setError(null),
    selectConversation,
    startNewConversation,
    sendMessage,
  };
}
