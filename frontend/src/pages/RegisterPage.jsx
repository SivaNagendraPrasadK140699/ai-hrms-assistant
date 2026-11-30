import { useState } from "react";
import { useAuth } from "../context/AuthContext";

const MIN_PASSWORD_LENGTH = 8; // keep in sync with backend/app/services/auth_service.py

export default function RegisterPage({ onSwitchToLogin }) {
  const { register } = useAuth();
  const [form, setForm] = useState({ fullName: "", email: "", password: "", confirm: "" });
  const [error, setError] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const update = (field) => (event) => setForm({ ...form, [field]: event.target.value });

  async function handleSubmit(event) {
    event.preventDefault();
    setError(null);

    // Quick checks in the browser for instant feedback. The backend validates
    // everything again: client-side checks are a convenience, not security.
    if (form.password.length < MIN_PASSWORD_LENGTH) {
      setError(`Password must be at least ${MIN_PASSWORD_LENGTH} characters`);
      return;
    }
    if (form.password !== form.confirm) {
      setError("Passwords do not match");
      return;
    }

    setIsSubmitting(true);
    try {
      await register(form.fullName.trim(), form.email, form.password);
      // On success AuthContext sets the user and App switches to the chat page.
    } catch (err) {
      setError(err.message);
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="login-page">
      <form className="login-card" onSubmit={handleSubmit}>
        <h1>Create account</h1>
        <p className="login-subtitle">Register to use the HRMS Assistant</p>

        {error && (
          <div className="login-error" role="alert">
            {error}
          </div>
        )}

        <label htmlFor="fullName">Full name</label>
        <input
          id="fullName"
          autoComplete="name"
          value={form.fullName}
          onChange={update("fullName")}
          maxLength={150}
          required
          autoFocus
        />

        <label htmlFor="email">Work email</label>
        <input
          id="email"
          type="email"
          autoComplete="email"
          value={form.email}
          onChange={update("email")}
          required
        />

        <label htmlFor="password">Password</label>
        <input
          id="password"
          type="password"
          autoComplete="new-password"
          value={form.password}
          onChange={update("password")}
          minLength={MIN_PASSWORD_LENGTH}
          maxLength={128}
          required
        />

        <label htmlFor="confirm">Confirm password</label>
        <input
          id="confirm"
          type="password"
          autoComplete="new-password"
          value={form.confirm}
          onChange={update("confirm")}
          required
        />

        <button type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Creating account…" : "Create account"}
        </button>

        <p className="auth-switch">
          Already have an account?{" "}
          <button type="button" className="link-btn" onClick={onSwitchToLogin}>
            Sign in
          </button>
        </p>
      </form>
    </div>
  );
}
