"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { apiFetch, UserInfo } from "@/lib/api";

interface AuthContextValue {
  user: UserInfo | null;
  token: string | null;
  loginOpen: boolean;
  setLoginOpen: (open: boolean) => void;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  scanning: boolean;
  runScan: () => Promise<void>;
  scanBanner: string | null;
  setScanBanner: (msg: string | null) => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserInfo | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loginOpen, setLoginOpen] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [scanBanner, setScanBanner] = useState<string | null>(null);

  useEffect(() => {
    const savedToken = localStorage.getItem("regwatch_token");
    const savedUser = localStorage.getItem("regwatch_user");
    if (savedToken && savedUser) {
      setToken(savedToken);
      try {
        setUser(JSON.parse(savedUser));
      } catch {
        localStorage.removeItem("regwatch_token");
        localStorage.removeItem("regwatch_user");
      }
    }
  }, []);

  const login = async (email: string, password: string) => {
    const res = await apiFetch<{ access_token: string; user: UserInfo }>(
      "/auth/login",
      {
        method: "POST",
        body: JSON.stringify({ email, password }),
      }
    );
    localStorage.setItem("regwatch_token", res.access_token);
    localStorage.setItem("regwatch_user", JSON.stringify(res.user));
    setToken(res.access_token);
    setUser(res.user);
    setLoginOpen(false);
  };

  const logout = () => {
    localStorage.removeItem("regwatch_token");
    localStorage.removeItem("regwatch_user");
    setToken(null);
    setUser(null);
  };

  const runScan = async () => {
    if (!token) {
      setLoginOpen(true);
      return;
    }
    setScanning(true);
    setScanBanner(null);
    try {
      const res = await apiFetch<{
        documents_processed: number;
        obligations_extracted: number;
        gaps_queued: number;
      }>("/pipeline/run", {
        method: "POST",
        body: JSON.stringify({ use_samples: true, use_scope: true }),
      });
      setScanBanner(
        `Scan complete: ${res.documents_processed} docs, ${res.obligations_extracted} obligations, ${res.gaps_queued} findings queued.`
      );
      window.dispatchEvent(new CustomEvent("regwatch:refresh"));
    } catch (err) {
      setScanBanner(
        err instanceof Error ? `Scan failed: ${err.message}` : "Scan failed"
      );
    } finally {
      setScanning(false);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loginOpen,
        setLoginOpen,
        login,
        logout,
        scanning,
        runScan,
        scanBanner,
        setScanBanner,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
