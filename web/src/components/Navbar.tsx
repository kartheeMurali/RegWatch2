"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutGrid,
  Library,
  FileText,
  ShieldCheck,
  MessageSquare,
  History,
  Play,
  LogOut,
  LogIn,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", icon: LayoutGrid },
  { href: "/library", label: "Library", icon: Library },
  { href: "/circulars", label: "Circular Detail", icon: FileText },
  { href: "/review-queue", label: "Review Queue", icon: ShieldCheck },
  { href: "/qa", label: "Policy Q&A", icon: MessageSquare },
  { href: "/audit", label: "Audit Trail", icon: History },
];

export function Navbar() {
  const pathname = usePathname();
  const { user, setLoginOpen, logout, scanning, runScan, scanBanner, setScanBanner } =
    useAuth();

  return (
    <>
      <header className="sticky top-0 z-40 bg-[#13172b] text-slate-200 border-b border-slate-800">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 gap-4">
          <div className="flex items-center gap-6 overflow-x-auto">
            <Link href="/" className="flex items-center gap-2.5 shrink-0">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600 text-xs font-bold text-white shadow">
                RW
              </span>
              <span className="font-semibold text-white tracking-tight">
                RegWatch
              </span>
            </Link>

            <nav className="flex items-center gap-1">
              {NAV_ITEMS.map((item) => {
                const active =
                  item.href === "/"
                    ? pathname === "/"
                    : pathname.startsWith(item.href);
                const Icon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium whitespace-nowrap transition ${
                      active
                        ? "bg-indigo-600 text-white shadow-sm"
                        : "text-slate-300 hover:bg-slate-800 hover:text-white"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {item.label}
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <button
              onClick={runScan}
              disabled={scanning}
              className="flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-indigo-500 to-violet-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow hover:opacity-95 disabled:opacity-60"
            >
              <Play className="h-3.5 w-3.5" />
              {scanning ? "Scanning..." : "Run Scan"}
            </button>

            {user ? (
              <>
                <span
                  title={user.name}
                  className="rounded-md bg-slate-800 border border-slate-700 px-2.5 py-1 text-[11px] font-semibold tracking-wider text-indigo-300"
                >
                  {user.role}
                </span>
                <button
                  onClick={logout}
                  title="Sign out"
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
                >
                  <LogOut className="h-4 w-4" />
                </button>
              </>
            ) : (
              <button
                onClick={() => setLoginOpen(true)}
                className="flex items-center gap-1 rounded-lg bg-slate-800 border border-slate-700 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
              >
                <LogIn className="h-3.5 w-3.5" />
                Sign In
              </button>
            )}
          </div>
        </div>
      </header>

      {scanBanner && (
        <div className="bg-indigo-600 text-white text-xs px-4 py-2">
          <div className="mx-auto max-w-7xl flex items-center justify-between">
            <span>{scanBanner}</span>
            <button
              onClick={() => setScanBanner(null)}
              className="underline ml-4"
            >
              Dismiss
            </button>
          </div>
        </div>
      )}
    </>
  );
}
