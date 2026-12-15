"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import type { TokenResponse } from "@/types/api";

interface AuthContextValue {
  user: TokenResponse | null;
  ready: boolean;
  saveSession: (session: TokenResponse) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  ready: false,
  saveSession: () => {},
  logout: () => {},
});

const STORAGE_USER_KEY = "ai_hiring_user";
const STORAGE_TOKEN_KEY = "ai_hiring_token";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<TokenResponse | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(STORAGE_USER_KEY);
      if (raw) {
        setUser(JSON.parse(raw) as TokenResponse);
      }
    } catch {
      localStorage.removeItem(STORAGE_USER_KEY);
      localStorage.removeItem(STORAGE_TOKEN_KEY);
    } finally {
      setReady(true);
    }
  }, []);

  const saveSession = (session: TokenResponse) => {
    localStorage.setItem(STORAGE_TOKEN_KEY, session.access_token);
    localStorage.setItem(STORAGE_USER_KEY, JSON.stringify(session));
    setUser(session);
  };

  const logout = () => {
    localStorage.removeItem(STORAGE_TOKEN_KEY);
    localStorage.removeItem(STORAGE_USER_KEY);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, ready, saveSession, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
