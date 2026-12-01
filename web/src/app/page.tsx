"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Calendar,
  Clock,
  CheckCircle2,
  FileText,
  Eye,
  Sparkles,
  ShieldCheck,
  ArrowRight,
  X,
} from "lucide-react";
import {
  apiFetch,
  CircularSummary,
  DashboardMetrics,
  ObligationItem,
} from "@/lib/api";

function coverageBadge(status: string | null) {
  switch (status) {
    case "COVERED":
      return "bg-emerald-50 text-emerald-700 border-emerald-200";
    case "PARTIAL":
      return "bg-amber-50 text-amber-700 border-amber-200";
    case "NOT_COVERED":
      return "bg-rose-50 text-rose-700 border-rose-200";
    default:
      return "bg-slate-100 text-slate-600 border-slate-200";
  }
}

function coverageLabel(status: string | null) {
  if (status === "COVERED") return "Covered";
  if (status === "PARTIAL") return "Partial";
  if (status === "NOT_COVERED") return "Not Covered";
  return status || "Unknown";
}

function severityBadge(band: string | null) {
  switch (band) {
    case "Critical":
      return "bg-rose-50 text-rose-700 border-rose-200";
    case "High":
      return "bg-orange-50 text-orange-700 border-orange-200";
    case "Medium":
      return "bg-amber-50 text-amber-700 border-amber-200";
    case "Low":
      return "bg-slate-100 text-slate-600 border-slate-200";
    default:
      return "bg-slate-100 text-slate-600 border-slate-200";
  }
}

export default function DashboardPage() {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [circulars, setCirculars] = useState<CircularSummary[]>([]);
  const [obligations, setObligations] = useState<ObligationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [coverageFilter, setCoverageFilter] = useState<string | null>(null);
  const [severityFilter, setSeverityFilter] = useState<string | null>(null);
  const [docFilter, setDocFilter] = useState<number | null>(null);
  const [selectedOb, setSelectedOb] = useState<ObligationItem | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [m, c, o] = await Promise.all([
        apiFetch<DashboardMetrics>("/dashboard-metrics"),
        apiFetch<CircularSummary[]>("/circulars"),
        apiFetch<ObligationItem[]>("/obligations"),
      ]);
      setMetrics(m);
      setCirculars(c);
      setObligations(o);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
    const handler = () => loadData();
    window.addEventListener("regwatch:refresh", handler);
    return () => window.removeEventListener("regwatch:refresh", handler);
  }, [loadData]);

  const coveredCount = metrics?.by_coverage?.COVERED ?? 0;
  const partialCount = metrics?.by_coverage?.PARTIAL ?? 0;
  const notCoveredCount = metrics?.by_coverage?.NOT_COVERED ?? 0;
  const totalCov = coveredCount + partialCount + notCoveredCount;
  const readinessScore =
    totalCov > 0
      ? Math.round(((coveredCount + partialCount * 0.5) / totalCov) * 100)
      : 0;

  const filteredObligations = useMemo(() => {
    return obligations.filter((ob) => {
      if (coverageFilter && ob.coverage_status !== coverageFilter) return false;
      if (severityFilter && ob.severity_band !== severityFilter) return false;
      if (docFilter && ob.doc_id !== docFilter) return false;
      return true;
    });
  }, [obligations, coverageFilter, severityFilter, docFilter]);

  if (loading && !metrics) {
    return (
      <div className="py-16 text-center text-sm text-slate-500">
        Loading Compliance Command Center...
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
        {error}
      </div>
    );
  }

  const totalOpenSeverity =
    (metrics?.by_severity?.Critical ?? 0) +
    (metrics?.by_severity?.High ?? 0) +
    (metrics?.by_severity?.Medium ?? 0) +
    (metrics?.by_severity?.Low ?? 0);

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <section className="rounded-2xl bg-gradient-to-r from-[#171b36] via-[#22284e] to-[#2c3163] p-6 md:p-8 text-white shadow-lg">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">
          <div className="space-y-3 max-w-2xl">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 border border-white/15 px-3 py-1 text-[11px] font-semibold tracking-wider text-indigo-200 uppercase">
              <Sparkles className="h-3 w-3" />
              Continuous Regulatory Readiness
            </span>
            <h1 className="text-2xl md:text-3xl font-bold tracking-tight">
              Compliance Command Center
            </h1>
            <p className="text-sm text-slate-300 leading-relaxed">
              Click any metric, coverage segment, or obligation row to drill into
              clause-level citations, mapped controls, and officer sign-off
              actions.
            </p>
          </div>

          <div className="flex flex-wrap items-stretch gap-3">
            <div className="rounded-xl bg-white/10 border border-white/15 px-5 py-3.5 min-w-[190px] flex flex-col justify-between">
              <div className="flex items-center justify-between text-xs text-slate-300">
                <span>Readiness Score</span>
                <span className="font-bold text-emerald-300 text-sm">
                  {readinessScore}%
                </span>
              </div>
              <div className="my-2 h-2 w-full rounded-full bg-white/15 overflow-hidden">
                <div
                  className="h-full rounded-full bg-emerald-400 transition-all"
                  style={{ width: `${readinessScore}%` }}
                />
              </div>
              <div className="text-[11px] text-slate-300">
                {metrics?.total_documents ?? 0} circulars ·{" "}
                {metrics?.total_obligations ?? 0} obligations
              </div>
            </div>

            <div className="flex flex-col gap-2">
              <Link
                href="/review-queue"
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-500 hover:bg-indigo-400 px-4 py-2.5 text-xs font-semibold text-white shadow transition"
              >
                <ShieldCheck className="h-4 w-4" />
                Review Queue ({metrics?.pending_reviews ?? 0})
              </Link>
              <Link
                href="/library"
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-white/10 hover:bg-white/20 border border-white/15 px-4 py-2.5 text-xs font-medium text-white transition"
              >
                Upload Company Policy PDF
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* 4 KPI Cards */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Open by Severity</span>
            <AlertTriangle className="h-4 w-4 text-indigo-500" />
          </div>
          <div className="mt-2 text-3xl font-bold text-slate-900">
            {totalOpenSeverity}
          </div>
          <div className="mt-3 flex flex-wrap gap-1.5 text-[11px] font-semibold">
            {(["Critical", "High", "Medium", "Low"] as const).map((band) => {
              const short = band[0];
              const count = metrics?.by_severity?.[band] ?? 0;
              const active = severityFilter === band;
              return (
                <button
                  key={band}
                  onClick={() =>
                    setSeverityFilter(active ? null : band)
                  }
                  className={`rounded px-1.5 py-0.5 border transition ${
                    active ? "ring-2 ring-indigo-500" : ""
                  } ${severityBadge(band)}`}
                >
                  {short}: {count}
                </button>
              );
            })}
          </div>
        </div>

        <div className="rounded-2xl bg-white border border-amber-200/80 p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Upcoming Due Dates</span>
            <Calendar className="h-4 w-4 text-amber-500" />
          </div>
          <div className="mt-2 text-3xl font-bold text-slate-900">
            {metrics?.upcoming_due_30d ?? 0}
          </div>
          <div className="mt-3 text-xs text-slate-500">
            {metrics?.upcoming_due_7d ?? 0} due in 7d ·{" "}
            {metrics?.upcoming_due_30d ?? 0} in 30d
          </div>
        </div>

        <div className="rounded-2xl bg-white border border-rose-200/80 p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Overdue Obligations</span>
            <Clock className="h-4 w-4 text-rose-500" />
          </div>
          <div className="mt-2 text-3xl font-bold text-rose-600">
            {metrics?.overdue_count ?? 0}
          </div>
          <div className="mt-3 text-xs text-slate-500">
            Effective date elapsed prior to closure
          </div>
        </div>

        <div className="rounded-2xl bg-white border border-emerald-200/80 p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Review Gate Progress</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-500" />
          </div>
          <div className="mt-2 text-3xl font-bold text-slate-900">
            {metrics?.approved_findings ?? 0}
            <span className="text-base font-normal text-slate-400">
              {" "}
              / {metrics?.total_obligations ?? 0}
            </span>
          </div>
          <div className="mt-3 text-xs text-slate-500">
            {metrics?.pending_reviews ?? 0} pending ·{" "}
            {metrics?.rejected_findings ?? 0} rejected
          </div>
        </div>
      </section>

      {/* Interactive Coverage Breakdown */}
      <section className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-[11px] font-semibold tracking-wider text-slate-500 uppercase">
            Interactive Coverage Breakdown (Click to Filter)
          </span>
          <div className="flex flex-wrap items-center gap-2 text-xs font-medium">
            <button
              onClick={() =>
                setCoverageFilter(
                  coverageFilter === "COVERED" ? null : "COVERED"
                )
              }
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 transition ${
                coverageFilter === "COVERED"
                  ? "ring-2 ring-emerald-500"
                  : ""
              } bg-emerald-50 text-emerald-700 border-emerald-200`}
            >
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              Covered: {coveredCount}
            </button>
            <button
              onClick={() =>
                setCoverageFilter(
                  coverageFilter === "PARTIAL" ? null : "PARTIAL"
                )
              }
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 transition ${
                coverageFilter === "PARTIAL"
                  ? "ring-2 ring-amber-500"
                  : ""
              } bg-amber-50 text-amber-700 border-amber-200`}
            >
              <span className="h-2 w-2 rounded-full bg-amber-500" />
              Partial: {partialCount}
            </button>
            <button
              onClick={() =>
                setCoverageFilter(
                  coverageFilter === "NOT_COVERED" ? null : "NOT_COVERED"
                )
              }
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 transition ${
                coverageFilter === "NOT_COVERED"
                  ? "ring-2 ring-rose-500"
                  : ""
              } bg-rose-50 text-rose-700 border-rose-200`}
            >
              <span className="h-2 w-2 rounded-full bg-rose-500" />
              Not Covered: {notCoveredCount}
            </button>
          </div>
        </div>

        <div className="flex h-3 w-full overflow-hidden rounded-full bg-slate-100">
          {totalCov > 0 && (
            <>
              <button
                title={`Covered: ${coveredCount}`}
                onClick={() =>
                  setCoverageFilter(
                    coverageFilter === "COVERED" ? null : "COVERED"
                  )
                }
                className="bg-emerald-500 hover:opacity-90 transition-all"
                style={{ width: `${(coveredCount / totalCov) * 100}%` }}
              />
              <button
                title={`Partial: ${partialCount}`}
                onClick={() =>
                  setCoverageFilter(
                    coverageFilter === "PARTIAL" ? null : "PARTIAL"
                  )
                }
                className="bg-amber-400 hover:opacity-90 transition-all"
                style={{ width: `${(partialCount / totalCov) * 100}%` }}
              />
              <button
                title={`Not Covered: ${notCoveredCount}`}
                onClick={() =>
                  setCoverageFilter(
                    coverageFilter === "NOT_COVERED" ? null : "NOT_COVERED"
                  )
                }
                className="bg-rose-500 hover:opacity-90 transition-all"
                style={{ width: `${(notCoveredCount / totalCov) * 100}%` }}
              />
            </>
          )}
        </div>
      </section>

      {/* Circulars Grid */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {circulars.map((c) => {
          const active = docFilter === c.id;
          return (
            <button
              key={c.id}
              onClick={() => setDocFilter(active ? null : c.id)}
              className={`text-left rounded-2xl bg-white border p-4 shadow-sm transition hover:border-indigo-300 ${
                active
                  ? "border-indigo-500 ring-2 ring-indigo-500/20"
                  : "border-slate-200"
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <span className="rounded-md bg-indigo-50 border border-indigo-100 px-2 py-0.5 text-[11px] font-semibold text-indigo-700">
                  {c.regulator}
                </span>
                <FileText className="h-4 w-4 text-slate-400" />
              </div>
              <div className="text-xs font-semibold text-slate-900 truncate">
                {c.circular_no}
              </div>
              <div className="mt-1 text-xs text-slate-500 line-clamp-1">
                {c.title}
              </div>
              <div className="mt-3 text-[11px] text-slate-400">
                {c.clauses_count} clauses · {c.obligations_count} obligations
              </div>
            </button>
          );
        })}
      </section>

      {/* Active Filter Chips */}
      {(coverageFilter || severityFilter || docFilter) && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="text-slate-500 font-medium">Active filters:</span>
          {coverageFilter && (
            <button
              onClick={() => setCoverageFilter(null)}
              className="inline-flex items-center gap-1 rounded-full bg-indigo-50 border border-indigo-200 px-2.5 py-0.5 text-indigo-700"
            >
              Coverage: {coverageLabel(coverageFilter)}
              <X className="h-3 w-3" />
            </button>
          )}
          {severityFilter && (
            <button
              onClick={() => setSeverityFilter(null)}
              className="inline-flex items-center gap-1 rounded-full bg-indigo-50 border border-indigo-200 px-2.5 py-0.5 text-indigo-700"
            >
              Severity: {severityFilter}
              <X className="h-3 w-3" />
            </button>
          )}
          {docFilter && (
            <button
              onClick={() => setDocFilter(null)}
              className="inline-flex items-center gap-1 rounded-full bg-indigo-50 border border-indigo-200 px-2.5 py-0.5 text-indigo-700"
            >
              Circular #{docFilter}
              <X className="h-3 w-3" />
            </button>
          )}
          <button
            onClick={() => {
              setCoverageFilter(null);
              setSeverityFilter(null);
              setDocFilter(null);
            }}
            className="text-slate-500 underline ml-2"
          >
            Clear all
          </button>
        </div>
      )}

      {/* Obligations Table */}
      <section className="rounded-2xl bg-white border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50/70 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <th className="py-3 px-4">Regulator</th>
                <th className="py-3 px-4">Obligation & Mapped Controls</th>
                <th className="py-3 px-4">Coverage</th>
                <th className="py-3 px-4">Severity</th>
                <th className="py-3 px-4">Owner</th>
                <th className="py-3 px-4">Due Date</th>
                <th className="py-3 px-4">Confidence</th>
                <th className="py-3 px-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {filteredObligations.map((ob) => {
                const confPct = Math.round((ob.confidence || 0) * 100);
                return (
                  <tr
                    key={ob.id}
                    className="hover:bg-slate-50/80 transition-colors"
                  >
                    <td className="py-3.5 px-4 align-top whitespace-nowrap">
                      <span className="inline-block rounded-md bg-indigo-50 border border-indigo-100 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                        {ob.regulator}
                      </span>
                      <div className="mt-1 text-[11px] text-slate-400">
                        {ob.clause_ref}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 align-top max-w-md">
                      <div className="font-medium text-slate-900 line-clamp-2">
                        {ob.what}
                      </div>
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        {ob.policy_code && (
                          <span className="rounded bg-slate-100 border border-slate-200 px-1.5 py-0.5 text-[11px] font-mono text-slate-600">
                            {ob.policy_code}
                          </span>
                        )}
                        {ob.control_code && (
                          <span className="rounded bg-slate-100 border border-slate-200 px-1.5 py-0.5 text-[11px] font-mono text-slate-600">
                            {ob.control_code}
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 align-top whitespace-nowrap">
                      <span
                        className={`inline-block rounded-md border px-2 py-0.5 text-xs font-medium ${coverageBadge(
                          ob.coverage_status
                        )}`}
                      >
                        {coverageLabel(ob.coverage_status)}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 align-top whitespace-nowrap">
                      {ob.severity_band ? (
                        <span
                          className={`inline-block rounded-md border px-2 py-0.5 text-xs font-medium ${severityBadge(
                            ob.severity_band
                          )}`}
                        >
                          {ob.severity_band}
                        </span>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="py-3.5 px-4 align-top whitespace-nowrap text-xs text-slate-700">
                      {ob.owner || "Unassigned"}
                    </td>
                    <td className="py-3.5 px-4 align-top whitespace-nowrap text-xs text-slate-600">
                      {ob.due_date || "—"}
                    </td>
                    <td className="py-3.5 px-4 align-top whitespace-nowrap">
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
                        <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                        {confPct}%
                      </span>
                    </td>
                    <td className="py-3.5 px-4 align-top text-right whitespace-nowrap">
                      <button
                        onClick={() => setSelectedOb(ob)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        <Eye className="h-3.5 w-3.5" />
                        Inspect
                      </button>
                    </td>
                  </tr>
                );
              })}
              {filteredObligations.length === 0 && (
                <tr>
                  <td
                    colSpan={8}
                    className="py-10 text-center text-sm text-slate-500"
                  >
                    No obligations match the current filter.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Obligation Inspect Modal */}
      {selectedOb && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
          <div className="w-full max-w-2xl rounded-2xl bg-white shadow-2xl border border-slate-200 overflow-hidden max-h-[90vh] flex flex-col">
            <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
              <div>
                <div className="flex items-center gap-2">
                  <span className="rounded bg-indigo-50 border border-indigo-100 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                    {selectedOb.regulator}
                  </span>
                  <span className="text-xs text-slate-500">
                    {selectedOb.circular_no} · {selectedOb.clause_ref} (Page{" "}
                    {selectedOb.page_no})
                  </span>
                </div>
                <h3 className="mt-1 font-semibold text-slate-900">
                  Obligation Citation & Mapping
                </h3>
              </div>
              <button
                onClick={() => setSelectedOb(null)}
                className="text-slate-400 hover:text-slate-700"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="p-6 space-y-4 overflow-y-auto text-sm">
              <div>
                <div className="text-xs font-semibold uppercase text-slate-500 mb-1">
                  Extracted Obligation
                </div>
                <p className="text-slate-900 font-medium">{selectedOb.what}</p>
              </div>
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-4">
                <div className="text-xs font-semibold uppercase text-slate-500 mb-1">
                  Verbatim Circular Quote
                </div>
                <p className="italic text-slate-700 text-xs leading-relaxed">
                  &ldquo;{selectedOb.verbatim_quote}&rdquo;
                </p>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="rounded-lg border border-slate-200 p-2.5">
                  <div className="text-slate-400">Who</div>
                  <div className="font-medium text-slate-800 mt-0.5">
                    {selectedOb.who}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-200 p-2.5">
                  <div className="text-slate-400">Type</div>
                  <div className="font-medium text-slate-800 mt-0.5">
                    {selectedOb.obligation_type}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-200 p-2.5">
                  <div className="text-slate-400">Policy</div>
                  <div className="font-mono font-medium text-slate-800 mt-0.5">
                    {selectedOb.policy_code || "—"}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-200 p-2.5">
                  <div className="text-slate-400">Control</div>
                  <div className="font-mono font-medium text-slate-800 mt-0.5">
                    {selectedOb.control_code || "—"}
                  </div>
                </div>
              </div>
            </div>
            <div className="border-t border-slate-200 px-6 py-3 flex justify-end gap-2 bg-slate-50">
              <Link
                href={`/circulars?docId=${selectedOb.doc_id}`}
                className="rounded-lg border border-slate-300 bg-white px-3.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
              >
                Open Circular Detail
              </Link>
              <button
                onClick={() => setSelectedOb(null)}
                className="rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
