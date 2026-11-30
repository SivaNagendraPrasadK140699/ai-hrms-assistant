// Holds "who is logged in" for the whole app.
// Any component can call useAuth() to get { user, login, logout, ... }.

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, setUnauthorizedHandler, tokenStorage } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  // True while we check a token saved from a previous visit, so the login
  // page does not flash on screen for already-logged-in users.
  const [isRestoring, setIsRestoring] = useState(() => Boolean(tokenStorage.get()));
  const [sessionMessage, setSessionMessage] = useState(null);

  // Any 401 from the API (token expired/invalid) logs the user out.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUser(null);
      setSessionMessage("Your session has expired. Please log in again.");
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  // On page load: if a token is stored, ask the backend who it belongs to.
  useEffect(() => {
    if (!tokenStorage.get()) return;
    api
      .getCurrentUser()
      .then(setUser)
      .catch((err) => {
        // A 401 was already handled above; this shows other errors
        // such as "Cannot reach the server".
        if (tokenStorage.get()) setSessionMessage(err.message);
      })
      .finally(() => setIsRestoring(false));
  }, []);

  // Login and register both return {access_token, user}; store them the same way.
  const startSession = useCallback((result) => {
    tokenStorage.set(result.access_token);
    setSessionMessage(null);
    setUser(result.user);
  }, []);

  const login = useCallback(
    async (email, password) => startSession(await api.login(email, password)),
    [startSession],
  );

  const register = useCallback(
    async (fullName, email, password) =>
      startSession(await api.register(fullName, email, password)),
    [startSession],
  );

  const logout = useCallback(() => {
    tokenStorage.clear();
    setSessionMessage(null);
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, isRestoring, sessionMessage, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <AuthProvider>");
  return context;
}
