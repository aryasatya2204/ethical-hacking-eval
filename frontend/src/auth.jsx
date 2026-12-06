import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, setUnauthorizedHandler } from "./api";

const AuthCtx = createContext(null);
export const useAuth = () => useContext(AuthCtx);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(!!localStorage.getItem("token"));

  const logout = useCallback(() => {
    localStorage.removeItem("token");
    setUser(null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(logout);
    if (!localStorage.getItem("token")) return;
    api("/api/auth/me")
      .then(setUser)
      .catch(() => localStorage.removeItem("token"))
      .finally(() => setLoading(false));
  }, [logout]);

  const accept = (data) => {
    localStorage.setItem("token", data.access_token);
    setUser(data.user);
    return data.user;
  };

  const value = {
    user,
    loading,
    logout,
    login: async (email, password) => accept(await api("/api/auth/login", { method: "POST", body: { email, password } })),
    register: async (name, email, password) =>
      accept(await api("/api/auth/register", { method: "POST", body: { name, email, password } })),
    google: async (credential) => accept(await api("/api/auth/google", { method: "POST", body: { credential } })),
  };
  return <AuthCtx.Provider value={value}>{children}</AuthCtx.Provider>;
}
