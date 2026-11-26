import { createContext, useContext, useEffect, useState, useCallback } from "react";
import { api, getStoredToken, onUnauthorized, setAuthToken } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    onUnauthorized(() => setUser(null));
    (async () => {
      const token = getStoredToken();
      if (!token) {
        setChecking(false);
        return;
      }
      setAuthToken(token);
      try {
        const me = await api.me();
        setUser(me);
      } catch {
        setAuthToken(null);
      } finally {
        setChecking(false);
      }
    })();
  }, []);

  const login = useCallback(async (email, password) => {
    const result = await api.login(email, password);
    setAuthToken(result.token);
    setUser(result.user);
    return result.user;
  }, []);

  const register = useCallback(async (email, password, name) => {
    const result = await api.register(email, password, name);
    setAuthToken(result.token);
    setUser(result.user);
    return result.user;
  }, []);

  const demoLogin = useCallback(async () => {
    const result = await api.demoLogin();
    setAuthToken(result.token);
    setUser(result.user);
    return result.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } catch {
      /* ignore */
    }
    setAuthToken(null);
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, checking, login, register, demoLogin, logout }}>{children}</AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
