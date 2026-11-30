import { useState } from "react";
import { AuthProvider, useAuth } from "./context/AuthContext";
import ChatPage from "./pages/ChatPage";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";

function AppContent() {
  const { user, isRestoring } = useAuth();
  // Which screen a logged-out visitor sees. Three screens don't need a
  // router library yet; we can add react-router when pages multiply.
  const [authScreen, setAuthScreen] = useState("login");

  if (isRestoring) {
    return <div className="app-loading">Loading…</div>;
  }
  if (user) {
    // key={user.id}: if a different user logs in, React builds a brand-new
    // ChatPage, so no chat state from the previous user can leak across.
    return <ChatPage key={user.id} />;
  }
  return authScreen === "login" ? (
    <LoginPage onSwitchToRegister={() => setAuthScreen("register")} />
  ) : (
    <RegisterPage onSwitchToLogin={() => setAuthScreen("login")} />
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}
