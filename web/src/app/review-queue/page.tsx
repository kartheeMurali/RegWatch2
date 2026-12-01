"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Check, Pencil, X, ChevronDown, ChevronUp } from "lucide-react";
import { apiFetch, ReviewQueueItem } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

const TABS = [
  { key: "PENDING_REVIEW", label: "Pending" },
  { key: "APPROVED", label: "Approved" },
  { key: "EDITED", label: "Edited" },
  { key: "REJECTED", label: "Rejected" },
  { key: "ALL", label: "All" },
];

function coverageBadge(status: string) {
  if (status === "COVERED")
    return "bg-emerald-50 text-emerald-700 border-emerald-200";
  if (status === "PARTIAL")
    return "bg-amber-50 text-amber-700 border-amber-200";
  return "bg-rose-50 text-rose-700 border-rose-200";
}

function coverageLabel(status: string) {
  if (status === "COVERED") return "Covered";
  if (status === "PARTIAL") return "Partial";
  if (status === "NOT_COVERED") return "Not Covered";
  return status;
}

function severityBadge(band: string) {
  if (band === "Critical") return "bg-rose-50 text-rose-700 border-rose-200";
  if (band === "High") return "bg-orange-50 text-orange-700 border-orange-200";
  if (band === "Medium") return "bg-amber-50 text-amber-700 border-amber-200";
  return "bg-slate-100 text-slate-600 border-slate-200";
}

export default function ReviewQueuePage() {
  const { token, setLoginOpen } = useAuth();
  const [statusTab, setStatusTab] = useState("PENDING_REVIEW");
  const [items, setItems] = useState<ReviewQueueItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<Record<number, boolean>>({});
  const [busyId, setBusyId] = useState<number | null>(null);

  const [editTarget, setEditTarget] = useState<ReviewQueueItem | null>(null);
  const [editSeverity, setEditSeverity] = useState("Critical");
  const [editDueDate, setEditDueDate] = useState("");
  const [editRedline, setEditRedline] = useState("");
  const [editReason, setEditReason] = useState("Adjusted remediation details");

  const [rejectTarget, setRejectTarget] = useState<ReviewQueueItem | null>(
    null
  );
  const [rejectReason, setRejectReason] = useState("");

  const loadQueue = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<ReviewQueueItem[]>(
        `/review-queue?status=${encodeURIComponent(statusTab)}`
      );
      setItems(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load review queue"
      );
    } finally {
      setLoading(false);
    }
  }, [statusTab]);

  useEffect(() => {
    loadQueue();
    const handler = () => loadQueue();
    window.addEventListener("regwatch:refresh", handler);
    return () => window.removeEventListener("regwatch:refresh", handler);
  }, [loadQueue]);

  const handleApprove = async (item: ReviewQueueItem) => {
    if (!token) {
      setLoginOpen(true);
      return;
    }
    setBusyId(item.finding_id);
    setError(null);
    try {
      await apiFetch(`/findings/${item.finding_id}/approve`, {
        method: "POST",
        body: JSON.stringify({
          reason: "Approved after review gate verification",
        }),
      });
      await loadQueue();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approve failed");
    } finally {
      setBusyId(null);
    }
  };

  const openEditModal = (item: ReviewQueueItem) => {
    if (!token) {
      setLoginOpen(true);
      return;
    }
    setEditTarget(item);
    setEditSeverity(item.severity_band);
    setEditDueDate(item.due_date);
    setEditRedline(item.policy_redline || "");
    setEditReason("Adjusted remediation details");
  };

  const submitEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editTarget) return;
    setBusyId(editTarget.finding_id);
    setError(null);
    try {
      await apiFetch(`/findings/${editTarget.finding_id}/edit`, {
        method: "POST",
        body: JSON.stringify({
          severity_band: editSeverity,
          due_date: editDueDate,
          policy_redline: editRedline,
          reason: editReason,
        }),
      });
      setEditTarget(null);
      await loadQueue();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Edit failed");
    } finally {
      setBusyId(null);
    }
  };

  const submitReject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!rejectTarget) return;
    setBusyId(rejectTarget.finding_id);
    setError(null);
    try {
      await apiFetch(`/findings/${rejectTarget.finding_id}/reject`, {
        method: "POST",
        body: JSON.stringify({ reason: rejectReason }),
      });
      setRejectTarget(null);
      setRejectReason("");
      await loadQueue();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reject failed");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Human-in-the-Loop Review Gate
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Draft remediation tasks remain blocked until an officer approves,
            edits, or rejects each finding.
          </p>
        </div>

        <div className="inline-flex rounded-xl bg-white border border-slate-200 p-1 shadow-sm self-start">
          {TABS.map((t) => (
            <button
              key={t.key}
              onClick={() => setStatusTab(t.key)}
              className={`rounded-lg px-3.5 py-1.5 text-xs font-medium transition ${
                statusTab === t.key
                  ? "bg-slate-900 text-white"
                  : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-16 text-center text-sm text-slate-500">
          Loading review queue...
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-2xl bg-white border border-slate-200 p-12 text-center text-sm text-slate-500">
          No findings in &ldquo;{TABS.find((t) => t.key === statusTab)?.label}&rdquo;.
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((item) => {
            const confPct = Math.round((item.confidence || 0) * 100);
            const isOpen = !!expanded[item.finding_id];
            return (
              <div
                key={item.finding_id}
                className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm space-y-4"
              >
                <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-4">
                  <div className="space-y-2 flex-1">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span className="rounded-md bg-indigo-50 border border-indigo-100 px-2 py-0.5 font-semibold text-indigo-700">
                        {item.regulator}
                      </span>
                      <span className="text-slate-500 font-medium">
                        {item.clause_ref} (Page {item.page_no})
                      </span>
                      <span
                        className={`rounded-md border px-2 py-0.5 font-medium ${coverageBadge(
                          item.coverage_status
                        )}`}
                      >
                        {coverageLabel(item.coverage_status)}
                      </span>
                      <span
                        className={`rounded-md border px-2 py-0.5 font-medium ${severityBadge(
                          item.severity_band
                        )}`}
                      >
                        {item.severity_band}
                      </span>
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 font-semibold text-emerald-700">
                        <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                        {confPct}%
                      </span>
                      <span className="text-slate-500">
                        Due {item.due_date}
                      </span>
                    </div>

                    <h2 className="text-base font-semibold text-slate-900">
                      {item.what}
                    </h2>

                    <p className="border-l-2 border-slate-300 pl-3 text-xs italic text-slate-500">
                      &ldquo;{item.verbatim_quote}&rdquo;
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <button
                      disabled={busyId === item.finding_id}
                      onClick={() => handleApprove(item)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 px-3.5 py-2 text-xs font-semibold text-white disabled:opacity-60"
                    >
                      <Check className="h-3.5 w-3.5" />
                      Approve
                    </button>
                    <button
                      disabled={busyId === item.finding_id}
                      onClick={() => openEditModal(item)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 px-3.5 py-2 text-xs font-medium text-slate-700"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                      Edit
                    </button>
                    <button
                      disabled={busyId === item.finding_id}
                      onClick={() => {
                        if (!token) {
                          setLoginOpen(true);
                          return;
                        }
                        setRejectTarget(item);
                      }}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50 hover:bg-rose-100 px-3.5 py-2 text-xs font-medium text-rose-700"
                    >
                      <X className="h-3.5 w-3.5" />
                      Reject
                    </button>
                    <button
                      onClick={() =>
                        setExpanded((prev) => ({
                          ...prev,
                          [item.finding_id]: !isOpen,
                        }))
                      }
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 px-3 py-2 text-xs font-medium text-slate-600"
                    >
                      Details
                      {isOpen ? (
                        <ChevronUp className="h-3.5 w-3.5" />
                      ) : (
                        <ChevronDown className="h-3.5 w-3.5" />
                      )}
                    </button>
                  </div>
                </div>

                {/* Two side-by-side panels */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="rounded-xl bg-slate-50 border border-slate-200 p-4">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                      Mapping Judge · {item.policy_code || "N/A"} /{" "}
                      {item.control_code || "N/A"}
                    </div>
                    <p className="text-xs text-slate-700 leading-relaxed">
                      {item.reasoning}
                    </p>
                  </div>

                  <div className="rounded-xl bg-slate-50 border border-slate-200 p-4">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                      Draft Policy Redline
                    </div>
                    <p className="text-xs text-slate-700 leading-relaxed">
                      {item.policy_redline || "No redline drafted."}
                    </p>
                  </div>
                </div>

                {isOpen && (
                  <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-4 space-y-3 text-xs">
                    <div className="font-semibold text-slate-800">
                      Action Items ({item.action_items.length})
                    </div>
                    {item.action_items.map((ai) => (
                      <div
                        key={ai.id}
                        className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 rounded-lg bg-white border border-slate-200 p-3"
                      >
                        <div>
                          <div className="font-medium text-slate-900">
                            {ai.title}
                          </div>
                          <div className="text-slate-500 mt-0.5">
                            {ai.acceptance_criteria}
                          </div>
                        </div>
                        <div className="text-right shrink-0 text-slate-600">
                          <div>Owner: {ai.owner}</div>
                          <div>
                            Due: {ai.due_date} ·{" "}
                            <span className="font-semibold">{ai.status}</span>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Edit Modal */}
      {editTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <form
            onSubmit={submitEdit}
            className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl space-y-4"
          >
            <h3 className="font-semibold text-base text-slate-900">
              Edit Finding #{editTarget.finding_id}
            </h3>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Severity Band
                </label>
                <select
                  value={editSeverity}
                  onChange={(e) => setEditSeverity(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  <option>Critical</option>
                  <option>High</option>
                  <option>Medium</option>
                  <option>Low</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Due Date
                </label>
                <input
                  type="date"
                  value={editDueDate}
                  onChange={(e) => setEditDueDate(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Policy Redline
              </label>
              <textarea
                rows={3}
                value={editRedline}
                onChange={(e) => setEditRedline(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Audit Reason
              </label>
              <input
                required
                value={editReason}
                onChange={(e) => setEditReason(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setEditTarget(null)}
                className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-medium"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white"
              >
                Save & Mark Edited
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Reject Modal */}
      {rejectTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <form
            onSubmit={submitReject}
            className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl space-y-4"
          >
            <h3 className="font-semibold text-base text-slate-900">
              Reject Finding #{rejectTarget.finding_id}
            </h3>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Rejection Reason (required for audit trail)
              </label>
              <textarea
                required
                minLength={3}
                rows={3}
                value={rejectReason}
                onChange={(e) => setRejectReason(e.target.value)}
                placeholder="Explain why this finding is not applicable or false positive..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setRejectTarget(null)}
                className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-medium"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="rounded-lg bg-rose-600 px-4 py-2 text-xs font-semibold text-white"
              >
                Confirm Rejection
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
