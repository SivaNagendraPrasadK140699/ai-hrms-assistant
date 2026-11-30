import { useState } from "react";
import { useAuth } from "../context/AuthContext";

export default function LoginPage({ onSwitchToRegister }) {
  const { login, sessionMessage } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      await login(email, password);
      // On success AuthContext sets the user and App switches to the chat page.
    } catch (err) {
      setError(err.message);
      setPassword("");
    } finally {
      setIsSubmitting(false);
    }
  }

  const message = error ?? sessionMessage;

  return (
    <div className="login-page">
      <form className="login-card" onSubmit={handleSubmit}>
        <h1>HRMS Assistant</h1>
        <p className="login-subtitle">Sign in to continue</p>

        {message && (
          <div className="login-error" role="alert">
            {message}
          </div>
        )}

        <label htmlFor="email">Email</label>
        <input
          id="email"
          type="email"
          autoComplete="username"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
          autoFocus
        />

        <label htmlFor="password">Password</label>
        <input
          id="password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />

        <button type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Signing in…" : "Sign in"}
        </button>

        <p className="auth-switch">
          New here?{" "}
          <button type="button" className="link-btn" onClick={onSwitchToRegister}>
            Create an account
          </button>
        </p>
      </form>
    </div>
  );
}
