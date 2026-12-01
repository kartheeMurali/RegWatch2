"use client";

import React, { useState } from "react";
import { X, ShieldCheck } from "lucide-react";
import { useAuth } from "@/context/AuthContext";

export function LoginModal() {
  const { loginOpen, setLoginOpen, login } = useAuth();
  const [email, setEmail] = useState("officer@regwatch.local");
  const [password, setPassword] = useState("RegWatch@2026");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  if (!loginOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await login(email, password);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
      <div className="w-full max-w-md rounded-2xl bg-white shadow-2xl border border-slate-200 overflow-hidden">
        <div className="flex items-center justify-between bg-slate-900 px-6 py-4 text-white">
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="h-5 w-5 text-indigo-400" />
            <h2 className="font-semibold text-base">Sign in to RegWatch</h2>
          </div>
          <button
            onClick={() => setLoginOpen(false)}
            className="text-slate-400 hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          <div className="rounded-lg bg-indigo-50 border border-indigo-100 p-3 text-xs text-indigo-900 space-y-1.5">
            <div className="font-semibold">Demo Accounts (Click to fill)</div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => {
                  setEmail("officer@regwatch.local");
                  setPassword("RegWatch@2026");
                }}
                className="rounded bg-indigo-600 px-2.5 py-1 text-white font-medium hover:bg-indigo-700"
              >
                Officer (Approve/Edit/Reject)
              </button>
              <button
                type="button"
                onClick={() => {
                  setEmail("analyst@regwatch.local");
                  setPassword("Analyst@2026");
                }}
                className="rounded bg-white border border-indigo-200 px-2.5 py-1 text-indigo-700 font-medium hover:bg-indigo-100"
              >
                Analyst (Read + Scan)
              </button>
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">
              Email
            </label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">
              Password
            </label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          {error && (
            <div className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-lg bg-indigo-600 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {loading ? "Signing in..." : "Sign In"}
          </button>
        </form>
      </div>
    </div>
  );
}
