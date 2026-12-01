"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Upload, Globe, Trash2, CheckSquare, Square } from "lucide-react";
import { apiFetch, LibraryDocument } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

export default function LibraryPage() {
  const { token, setLoginOpen } = useAuth();
  const [docs, setDocs] = useState<LibraryDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [file, setFile] = useState<File | null>(null);
  const [kind, setKind] = useState<"company" | "regulatory">("company");
  const [regulator, setRegulator] = useState("RBI");
  const [title, setTitle] = useState("");
  const [uploading, setUploading] = useState(false);

  const [webUrl, setWebUrl] = useState("");
  const [webRegulator, setWebRegulator] = useState("RBI");
  const [fetching, setFetching] = useState(false);

  const loadDocs = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch<LibraryDocument[]>("/library/documents");
      setDocs(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load library");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDocs();
  }, [loadDocs]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) {
      setLoginOpen(true);
      return;
    }
    if (!file) return;
    setUploading(true);
    setError(null);
    setNotice(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("kind", kind);
      fd.append("regulator", kind === "company" ? "COMPANY" : regulator);
      if (title.trim()) fd.append("title", title.trim());
      await apiFetch("/library/upload", { method: "POST", body: fd });
      setFile(null);
      setTitle("");
      setNotice("PDF uploaded and indexed successfully.");
      await loadDocs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleFetchWeb = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) {
      setLoginOpen(true);
      return;
    }
    if (!webUrl.trim()) return;
    setFetching(true);
    setError(null);
    setNotice(null);
    try {
      await apiFetch("/library/fetch-web", {
        method: "POST",
        body: JSON.stringify({
          url: webUrl.trim(),
          regulator: webRegulator,
          kind: "regulatory",
        }),
      });
      setWebUrl("");
      setNotice("Regulatory circular fetched and saved.");
      await loadDocs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Fetch failed");
    } finally {
      setFetching(false);
    }
  };

  const toggleScope = async (doc: LibraryDocument) => {
    if (!token) {
      setLoginOpen(true);
      return;
    }
    const currentIds = docs.filter((d) => d.in_scope).map((d) => d.id);
    const nextIds = doc.in_scope
      ? currentIds.filter((id) => id !== doc.id)
      : [...currentIds, doc.id];
    try {
      await apiFetch("/library/set-scope", {
        method: "POST",
        body: JSON.stringify({ doc_ids: nextIds }),
      });
      await loadDocs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update scope");
    }
  };

  const handleDelete = async (id: number) => {
    if (!token) {
      setLoginOpen(true);
      return;
    }
    try {
      await apiFetch(`/library/documents/${id}`, { method: "DELETE" });
      await loadDocs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Document Library</h1>
        <p className="text-sm text-slate-500 mt-1">
          Upload internal company policies or regulatory circulars, fetch from
          trusted portals, and configure scan scope.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
          {notice}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <form
          onSubmit={handleUpload}
          className="rounded-2xl bg-white border border-slate-200 p-6 shadow-sm space-y-4"
        >
          <div className="flex items-center gap-2 font-semibold text-slate-900">
            <Upload className="h-4 w-4 text-indigo-600" />
            Upload PDF Document
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Document Kind
              </label>
              <select
                value={kind}
                onChange={(e) =>
                  setKind(e.target.value as "company" | "regulatory")
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="company">Company Policy PDF</option>
                <option value="regulatory">Regulatory Circular PDF</option>
              </select>
            </div>
            {kind === "regulatory" && (
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Regulator
                </label>
                <input
                  value={regulator}
                  onChange={(e) => setRegulator(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            )}
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">
              Title (optional)
            </label>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Information Security Policy 2026"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <input
              type="file"
              accept="application/pdf,.pdf"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              required
              className="block w-full text-xs text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-indigo-50 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-indigo-700 hover:file:bg-indigo-100"
            />
          </div>
          <button
            type="submit"
            disabled={uploading}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {uploading ? "Uploading..." : "Upload & Index PDF"}
          </button>
        </form>

        <form
          onSubmit={handleFetchWeb}
          className="rounded-2xl bg-white border border-slate-200 p-6 shadow-sm space-y-4"
        >
          <div className="flex items-center gap-2 font-semibold text-slate-900">
            <Globe className="h-4 w-4 text-indigo-600" />
            Fetch Regulatory Circular from Web
          </div>
          <p className="text-xs text-slate-500">
            Permitted domains: rbi.org.in, sebi.gov.in, meity.gov.in,
            irdai.gov.in, finmin.nic.in, npci.org.in, cert-in.org.in.
          </p>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">
              PDF URL
            </label>
            <input
              type="url"
              required
              value={webUrl}
              onChange={(e) => setWebUrl(e.target.value)}
              placeholder="https://www.rbi.org.in/..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">
              Regulator Tag
            </label>
            <input
              value={webRegulator}
              onChange={(e) => setWebRegulator(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            disabled={fetching}
            className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
          >
            {fetching ? "Fetching..." : "Fetch Circular PDF"}
          </button>
        </form>
      </div>

      <div className="rounded-2xl bg-white border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <th className="py-3 px-4">In Scope</th>
                <th className="py-3 px-4">Kind</th>
                <th className="py-3 px-4">Regulator</th>
                <th className="py-3 px-4">Circular / Policy</th>
                <th className="py-3 px-4">Clauses</th>
                <th className="py-3 px-4">Obligations</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-slate-500">
                    Loading documents...
                  </td>
                </tr>
              ) : (
                docs.map((d) => (
                  <tr key={d.id} className="hover:bg-slate-50">
                    <td className="py-3 px-4">
                      <button
                        onClick={() => toggleScope(d)}
                        className="text-indigo-600 hover:text-indigo-800"
                        title="Toggle scan scope"
                      >
                        {d.in_scope ? (
                          <CheckSquare className="h-4 w-4" />
                        ) : (
                          <Square className="h-4 w-4 text-slate-400" />
                        )}
                      </button>
                    </td>
                    <td className="py-3 px-4">
                      <span
                        className={`rounded-md px-2 py-0.5 text-xs font-medium ${
                          d.kind === "company"
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-indigo-50 text-indigo-700"
                        }`}
                      >
                        {d.kind}
                      </span>
                    </td>
                    <td className="py-3 px-4 font-semibold text-xs">
                      {d.regulator}
                    </td>
                    <td className="py-3 px-4">
                      <div className="font-medium text-slate-900">
                        {d.title}
                      </div>
                      <div className="text-xs text-slate-400">
                        {d.circular_no}
                      </div>
                    </td>
                    <td className="py-3 px-4 text-xs text-slate-600">
                      {d.clauses_count}
                    </td>
                    <td className="py-3 px-4 text-xs text-slate-600">
                      {d.obligations_count}
                    </td>
                    <td className="py-3 px-4 text-right">
                      <button
                        onClick={() => handleDelete(d.id)}
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                        title="Delete document"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
