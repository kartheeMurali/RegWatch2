"use client";

import React, { useEffect, useState } from "react";
import { ExternalLink, FileText } from "lucide-react";
import {
  API_BASE,
  apiFetch,
  CircularDetail,
  CircularSummary,
} from "@/lib/api";

export default function CircularsPage() {
  const [circulars, setCirculars] = useState<CircularSummary[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<CircularDetail | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const paramId = params.get("docId");
    apiFetch<CircularSummary[]>("/circulars")
      .then((list) => {
        setCirculars(list);
        if (paramId && list.some((c) => c.id === Number(paramId))) {
          setSelectedId(Number(paramId));
        } else if (list.length > 0) {
          setSelectedId(list[0].id);
        }
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    apiFetch<CircularDetail>(`/circulars/${selectedId}`).then(setDetail);
  }, [selectedId]);

  if (loading) {
    return (
      <div className="py-16 text-center text-sm text-slate-500">
        Loading circulars...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Circular Detail</h1>
          <p className="text-sm text-slate-500 mt-1">
            Inspect parsed regulatory clauses and stream the source PDF.
          </p>
        </div>

        <select
          value={selectedId ?? ""}
          onChange={(e) => setSelectedId(Number(e.target.value))}
          className="rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm shadow-sm"
        >
          {circulars.map((c) => (
            <option key={c.id} value={c.id}>
              [{c.regulator}] {c.circular_no} — {c.title}
            </option>
          ))}
        </select>
      </div>

      {detail && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-3">
            <div className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="rounded bg-indigo-50 border border-indigo-100 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                    {detail.regulator}
                  </span>
                  <h2 className="mt-2 text-lg font-bold text-slate-900">
                    {detail.title}
                  </h2>
                  <div className="text-xs text-slate-500 mt-1">
                    {detail.circular_no} · Effective:{" "}
                    {detail.effective_date || "N/A"} · {detail.clauses_count}{" "}
                    clauses
                  </div>
                </div>
                <a
                  href={`${API_BASE}/circulars/${detail.id}/pdf`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                  Open Raw PDF
                </a>
              </div>
            </div>

            <div className="space-y-3">
              {detail.clauses.map((cl) => (
                <div
                  key={cl.id}
                  className="rounded-xl bg-white border border-slate-200 p-4 shadow-sm"
                >
                  <div className="flex items-center justify-between text-xs font-semibold text-indigo-700 mb-1.5">
                    <span>{cl.clause_ref}</span>
                    <span className="text-slate-400 font-normal">
                      Page {cl.page_no}
                    </span>
                  </div>
                  <p className="text-sm text-slate-700 leading-relaxed">
                    {cl.text}
                  </p>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-2xl bg-white border border-slate-200 p-4 shadow-sm h-[640px] flex flex-col">
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-600 mb-3">
              <FileText className="h-4 w-4 text-indigo-600" />
              Source PDF Preview
            </div>
            <iframe
              src={`${API_BASE}/circulars/${detail.id}/pdf`}
              className="w-full flex-1 rounded-lg border border-slate-200"
              title={detail.title}
            />
          </div>
        </div>
      )}
    </div>
  );
}
