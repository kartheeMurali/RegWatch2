"use client";

import React, { useState } from "react";
import { Send, MessageSquare } from "lucide-react";
import { apiFetch, AssistantResponse } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

export default function PolicyQaPage() {
  const { token, setLoginOpen } = useAuth();
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AssistantResponse | null>(null);

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) {
      setLoginOpen(true);
      return;
    }
    if (!question.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<AssistantResponse>("/assistant/ask", {
        method: "POST",
        body: JSON.stringify({ question: question.trim() }),
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Query failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Policy Q&amp;A</h1>
        <p className="text-sm text-slate-500 mt-1">
          Ask compliance questions grounded strictly in approved internal
          policies and controls.
        </p>
      </div>

      <form
        onSubmit={handleAsk}
        className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm flex gap-3"
      >
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="e.g. Within how many hours must we report a cyber security incident to RBI?"
          className="flex-1 rounded-xl border border-slate-300 px-4 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
        >
          <Send className="h-4 w-4" />
          {loading ? "Searching..." : "Ask"}
        </button>
      </form>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {result && (
        <div className="space-y-4">
          <div className="rounded-2xl bg-indigo-50 border border-indigo-200 p-5">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-indigo-700 mb-2">
              <MessageSquare className="h-4 w-4" />
              Grounded Answer
            </div>
            <p className="text-sm text-slate-800 leading-relaxed">
              {result.answer}
            </p>
          </div>

          <div className="space-y-3">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Citations ({result.citations.length})
            </h2>
            {result.citations.map((c, idx) => (
              <div
                key={idx}
                className="rounded-xl bg-white border border-slate-200 p-4 shadow-sm"
              >
                <div className="flex items-center justify-between text-xs mb-1.5">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-semibold text-slate-700">
                      {c.kind}
                    </span>
                    <span className="font-mono font-semibold text-indigo-700">
                      {c.code}
                    </span>
                    <span className="text-slate-500">{c.title}</span>
                  </div>
                  <span className="text-slate-400">
                    Score {(c.score * 100).toFixed(0)}%
                  </span>
                </div>
                <p className="text-xs text-slate-700 leading-relaxed">
                  {c.excerpt}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
