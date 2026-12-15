"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Bot,
  Briefcase,
  Code2,
  FileSearch,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

import { Badge, Button, Card, Input } from "@/components/ui";
import { apiFetch, getStoredUser, saveAuthSession } from "@/lib/api";
import type { TokenResponse } from "@/types/api";

type AuthMode = "login" | "register-company" | "register-candidate";

export default function HomePage() {
  const router = useRouter();
  const [mode, setMode] = useState<AuthMode>("register-company");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const [companyName, setCompanyName] = useState("");
  const [companySlug, setCompanySlug] = useState("");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  useEffect(() => {
    const existing = getStoredUser();
    if (existing) {
      router.replace("/dashboard");
    }
  }, [router]);

  function validateRegistrationPassword(value: string): string | null {
    if (value.length < 8) {
      return "Password must be at least 8 characters long.";
    }
    if (!/[A-Z]/.test(value)) {
      return "Password must include at least one uppercase letter (A-Z).";
    }
    if (!/[a-z]/.test(value)) {
      return "Password must include at least one lowercase letter (a-z).";
    }
    if (!/\d/.test(value)) {
      return "Password must include at least one number (0-9).";
    }
    return null;
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");

    if (mode !== "login") {
      const pwError = validateRegistrationPassword(password);
      if (pwError) {
        setError(pwError);
        return;
      }
    }

    setLoading(true);
    try {
      let resp: TokenResponse;
      if (mode === "login") {
        resp = await apiFetch<TokenResponse>("/api/v1/auth/login", {
          method: "POST",
          body: JSON.stringify({ email, password }),
        });
      } else if (mode === "register-company") {
        resp = await apiFetch<TokenResponse>("/api/v1/auth/register", {
          method: "POST",
          body: JSON.stringify({
            company_name: companyName,
            company_slug: companySlug,
            full_name: fullName,
            email,
            password,
          }),
        });
      } else {
        resp = await apiFetch<TokenResponse>("/api/v1/auth/register-candidate", {
          method: "POST",
          body: JSON.stringify({
            company_slug: companySlug,
            full_name: fullName,
            email,
            password,
          }),
        });
      }
      saveAuthSession(resp);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-indigo-50/40 to-slate-100">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-bold tracking-tight text-slate-900">
              Enterprise AI Hiring Platform
            </p>
          </div>
        </div>
      </header>

      <main className="mx-auto grid max-w-6xl gap-10 px-6 py-8 lg:grid-cols-12 lg:items-center">
        <section className="space-y-6 lg:col-span-7">
          <Badge tone="indigo">Intelligent Recruitment Platform</Badge>
          <h1 className="text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl">
            Automate first-round hiring with verifiable evidence.
          </h1>
          <p className="max-w-2xl text-base leading-relaxed text-slate-600">
            Screen resumes with cited evidence directly from candidate
            profiles, conduct adaptive interviews with zero repeated questions,
            evaluate live coding skills across 8 languages in a secure sandbox,
            and empower hiring teams with full human review.
          </p>

          <div className="grid gap-4 sm:grid-cols-2">
            {[
              {
                icon: FileSearch,
                title: "AI Resume Screening",
                desc: "Every match score highlights exact verified quotes from the candidate's resume.",
              },
              {
                icon: Bot,
                title: "Adaptive AI Interviews",
                desc: "Structured text and voice interviews with contextual follow-ups and no repeats.",
              },
              {
                icon: Code2,
                title: "Live Coding Assessments",
                desc: "Secure browser coding tests across 8 languages with automated quality feedback.",
              },
              {
                icon: ShieldCheck,
                title: "Enterprise Security & Privacy",
                desc: "Private company workspaces, role-based permissions, and complete audit history.",
              },
            ].map((item) => (
              <Card key={item.title} className="p-4">
                <div className="flex items-start gap-3">
                  <item.icon className="mt-0.5 h-5 w-5 text-indigo-600" />
                  <div>
                    <h3 className="text-sm font-semibold text-slate-900">
                      {item.title}
                    </h3>
                    <p className="mt-1 text-xs text-slate-600">{item.desc}</p>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        </section>

        <section className="lg:col-span-5">
          <Card className="p-6 shadow-md">
            <div className="mb-5 flex gap-1 rounded-lg bg-slate-100 p-1 text-xs font-medium">
              {(
                [
                  ["register-company", "New Company"],
                  ["login", "Sign In"],
                  ["register-candidate", "Candidate"],
                ] as const
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => {
                    setMode(key);
                    setError("");
                  }}
                  className={`flex-1 rounded-md py-2 transition ${
                    mode === key
                      ? "bg-white text-indigo-700 shadow-sm"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            <form onSubmit={handleSubmit} className="space-y-3.5">
              {mode === "register-company" && (
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Company Name
                  </label>
                  <Input
                    value={companyName}
                    onChange={(e) => setCompanyName(e.target.value)}
                    placeholder="Enter your company name"
                    autoComplete="organization"
                    required
                  />
                </div>
              )}

              {(mode === "register-company" || mode === "register-candidate") && (
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Company Workspace ID
                  </label>
                  <Input
                    value={companySlug}
                    onChange={(e) => setCompanySlug(e.target.value)}
                    placeholder={
                      mode === "register-company"
                        ? "e.g. AcmeCloud (optional, auto-created if blank)"
                        : "Enter your target company workspace ID"
                    }
                    required={mode === "register-candidate"}
                  />
                </div>
              )}

              {mode !== "login" && (
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Full Name
                  </label>
                  <Input
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Enter your full name"
                    autoComplete="name"
                    required
                  />
                </div>
              )}

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Work / Personal Email
                </label>
                <Input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Enter your email address"
                  autoComplete="email"
                  required
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Password
                </label>
                <Input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={
                    mode === "login"
                      ? "Enter your password"
                      : "Create a strong password"
                  }
                  minLength={mode === "login" ? 1 : 8}
                  autoComplete={mode === "login" ? "current-password" : "new-password"}
                  required
                />
                {mode !== "login" && (
                  <p className="mt-1 text-[11px] text-slate-500">
                    Must be 8+ characters and include uppercase (A-Z), lowercase
                    (a-z), and a number (0-9).
                  </p>
                )}
              </div>

              {error && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                  {error}
                </div>
              )}

              <Button type="submit" disabled={loading} className="w-full py-2.5">
                <Briefcase className="h-4 w-4" />
                {loading
                  ? "Please wait..."
                  : mode === "login"
                  ? "Sign In"
                  : mode === "register-company"
                  ? "Create Company Account"
                  : "Create Candidate Account"}
              </Button>
            </form>
          </Card>
        </section>
      </main>
    </div>
  );
}
