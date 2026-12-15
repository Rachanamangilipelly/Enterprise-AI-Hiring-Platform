"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  BarChart3,
  Briefcase,
  CheckCircle2,
  ClipboardCheck,
  FileText,
  LogOut,
  Plus,
  Search,
  Shield,
  Sparkles,
  Trash2,
  Upload,
  Users,
  Video,
} from "lucide-react";

import { Badge, Button, Card, Input, Textarea } from "@/components/ui";
import { apiFetch, clearAuthSession, getStoredUser } from "@/lib/api";
import type {
  AnalyticsSummary,
  Application,
  AuditLog,
  Candidate,
  CompanySettings,
  Interview,
  InterviewReport,
  Job,
  QuestionBankItem,
  RAGSearchHit,
  Resume,
  User,
} from "@/types/api";

type Tab = "overview" | "jobs" | "candidates" | "applications" | "reports";

export default function DashboardPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [tab, setTab] = useState<Tab>("overview");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const [company, setCompany] = useState<CompanySettings | null>(null);
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [questions, setQuestions] = useState<QuestionBankItem[]>([]);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [resumesByCand, setResumesByCand] = useState<Record<string, Resume[]>>(
    {}
  );
  const [applications, setApplications] = useState<Application[]>([]);
  const [interviews, setInterviews] = useState<Interview[]>([]);
  const [reports, setReports] = useState<InterviewReport[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [ragHits, setRagHits] = useState<RAGSearchHit[]>([]);

  // Form states
  const [jobTitle, setJobTitle] = useState("");
  const [jobSkills, setJobSkills] = useState("");
  const [jobDesc, setJobDesc] = useState("");
  const [qbSkill, setQbSkill] = useState("");
  const [qbText, setQbText] = useState("");

  const [candName, setCandName] = useState("");
  const [candEmail, setCandEmail] = useState("");
  const [ragQuery, setRagQuery] = useState("");

  const [applyJobId, setApplyJobId] = useState("");
  const [applyCandId, setApplyCandId] = useState("");

  const [overrideTargetId, setOverrideTargetId] = useState("");
  const [overrideRec, setOverrideRec] = useState("STRONG_HIRE");
  const [overrideNotes, setOverrideNotes] = useState("");

  const isStaff =
    user?.role === "COMPANY_ADMIN" ||
    user?.role === "RECRUITER" ||
    user?.role === "PLATFORM_ADMIN";

  const refreshAll = useCallback(async (activeUser: User) => {
    try {
      const staff = activeUser.role !== "CANDIDATE";
      const [compData, jobsData, candData, appData, intData] = await Promise.all([
        apiFetch<CompanySettings>("/api/v1/companies/current"),
        apiFetch<Job[]>("/api/v1/jobs"),
        apiFetch<Candidate[]>("/api/v1/candidates"),
        apiFetch<Application[]>("/api/v1/applications"),
        apiFetch<Interview[]>("/api/v1/interviews"),
      ]);
      setCompany(compData);
      setJobs(jobsData);
      let resolvedCandidates = candData;
      if (!staff && candData.length === 0) {
        const selfCand = await apiFetch<Candidate>("/api/v1/candidates/me", {
          method: "POST",
        });
        resolvedCandidates = [selfCand];
      }
      setCandidates(resolvedCandidates);
      setApplications(appData);
      setInterviews(intData);
      if (jobsData.length > 0) setApplyJobId((p) => p || jobsData[0].id);
      if (resolvedCandidates.length > 0) {
        setApplyCandId((p) => p || resolvedCandidates[0].id);
      }

      const resumeMap: Record<string, Resume[]> = {};
      await Promise.all(
        resolvedCandidates.map(async (c) => {
          resumeMap[c.id] = await apiFetch<Resume[]>(
            `/api/v1/candidates/${c.id}/resumes`
          );
        })
      );
      setResumesByCand(resumeMap);

      if (staff) {
        const [anData, repData, audData, qbData] = await Promise.all([
          apiFetch<AnalyticsSummary>("/api/v1/reports/analytics/summary"),
          apiFetch<InterviewReport[]>("/api/v1/reports"),
          apiFetch<AuditLog[]>("/api/v1/companies/current/audit-logs"),
          apiFetch<QuestionBankItem[]>("/api/v1/jobs/question-bank"),
        ]);
        setAnalytics(anData);
        setReports(repData);
        setAuditLogs(audData);
        setQuestions(qbData);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load workspace");
    }
  }, []);

  useEffect(() => {
    const stored = getStoredUser();
    if (!stored) {
      router.replace("/");
      return;
    }
    setUser(stored);
    void refreshAll(stored);
  }, [router, refreshAll]);

  function flash(msg: string) {
    setError("");
    setNotice(msg);
  }

  async function handleCreateJob(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/api/v1/jobs", {
        method: "POST",
        body: JSON.stringify({
          title: jobTitle,
          description: jobDesc,
          required_skills: jobSkills
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
        }),
      });
      setJobTitle("");
      setJobSkills("");
      setJobDesc("");
      flash("Job requisition published successfully.");
      if (user) await refreshAll(user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create job");
    }
  }

  async function handleAddQuestion(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/api/v1/jobs/question-bank", {
        method: "POST",
        body: JSON.stringify({
          category: "TECHNICAL",
          skill: qbSkill,
          difficulty: "MEDIUM",
          question_text: qbText,
        }),
      });
      setQbSkill("");
      setQbText("");
      flash("Question added to your Question Bank.");
      if (user) await refreshAll(user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add question");
    }
  }

  async function handleCreateCandidate(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/api/v1/candidates", {
        method: "POST",
        body: JSON.stringify({
          full_name: candName,
          email: candEmail,
          consent_given: true,
        }),
      });
      setCandName("");
      setCandEmail("");
      flash("Candidate created with AI consent recorded.");
      if (user) await refreshAll(user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create candidate");
    }
  }

  async function handleUploadResume(candidateId: string, file: File | null) {
    if (!file) return;
    try {
      const form = new FormData();
      form.append("file", file);
      const res = await apiFetch<Resume>(
        `/api/v1/candidates/${candidateId}/resumes`,
        { method: "POST", body: form }
      );
      flash(
        `Parsed '${res.filename}' (${res.chunk_count} profile sections indexed).`
      );
      if (user) await refreshAll(user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Resume upload failed");
    }
  }

  async function handleRagSearch(e: React.FormEvent) {
    e.preventDefault();
    try {
      const hits = await apiFetch<RAGSearchHit[]>(
        "/api/v1/candidates/rag/search",
        {
          method: "POST",
          body: JSON.stringify({ query: ragQuery, top_k: 5 }),
        }
      );
      setRagHits(hits);
    } catch (err) {
      setError(err instanceof Error ? err.message : "RAG search failed");
    }
  }

  async function handleApply(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/api/v1/applications", {
        method: "POST",
        body: JSON.stringify({ job_id: applyJobId, candidate_id: applyCandId }),
      });
      flash("Application submitted.");
      if (user) await refreshAll(user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Application failed");
    }
  }

  async function handleScreen(appId: string) {
    try {
      const res = await apiFetch<{ overall_score: number; recommendation: string }>(
        `/api/v1/applications/${appId}/screen`,
        { method: "POST" }
      );
      flash(
        `AI Screening complete: ${res.recommendation} (${res.overall_score}/100)`
      );
      if (user) await refreshAll(user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Screening failed");
    }
  }

  async function handleScheduleInterview(appId: string, mode: "TEXT" | "VOICE" | "VIDEO") {
    try {
      const iv = await apiFetch<Interview>("/api/v1/interviews", {
        method: "POST",
        body: JSON.stringify({
          application_id: appId,
          mode,
          timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
        }),
      });
      flash(`Scheduled ${mode} AI interview (${iv.id.slice(0, 8)}).`);
      if (user) await refreshAll(user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Scheduling failed");
    }
  }

  async function handleGenerateReport(interviewId: string) {
    try {
      await apiFetch(`/api/v1/reports/interviews/${interviewId}/generate`, {
        method: "POST",
      });
      flash("Explainable scorecard generated for HR review.");
      if (user) await refreshAll(user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Report generation failed");
    }
  }

  async function handleOverrideReport(e: React.FormEvent) {
    e.preventDefault();
    if (!overrideTargetId) return;
    try {
      await apiFetch(`/api/v1/reports/${overrideTargetId}/override`, {
        method: "PATCH",
        body: JSON.stringify({
          override_recommendation: overrideRec,
          hr_notes: overrideNotes,
        }),
      });
      setOverrideTargetId("");
      setOverrideNotes("");
      flash("HR human override recorded & audited.");
      if (user) await refreshAll(user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Override failed");
    }
  }

  async function handleDeleteCandidate(candId: string) {
    try {
      await apiFetch(`/api/v1/candidates/${candId}`, { method: "DELETE" });
      flash("Candidate record and resume files permanently deleted.");
      if (user) await refreshAll(user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Candidate deletion failed");
    }
  }

  function formatRole(role: string): string {
    switch (role) {
      case "COMPANY_ADMIN":
        return "Company Admin";
      case "RECRUITER":
        return "Recruiter";
      case "PLATFORM_ADMIN":
        return "Platform Admin";
      case "CANDIDATE":
        return "Candidate";
      default:
        return role;
    }
  }

  if (!user) return null;

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold text-slate-900">
                {company?.name || "Hiring Workspace"}
              </h1>
              <p className="text-xs text-slate-500">
                {user.full_name} • <span className="font-medium">{formatRole(user.role)}</span>
                {company?.slug ? ` • Workspace ID: ${company.slug}` : ""}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <Button
              variant="secondary"
              onClick={() => {
                clearAuthSession();
                router.push("/");
              }}
            >
              <LogOut className="h-4 w-4" /> Sign Out
            </Button>
          </div>
        </div>
      </header>

      <div className="mx-auto max-w-7xl px-6 py-6">
        {notice && (
          <div className="mb-4 flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
            <CheckCircle2 className="h-4 w-4" />
            {notice}
          </div>
        )}
        {error && (
          <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
            {error}
          </div>
        )}

        {/* Navigation Tabs */}
        <div className="mb-6 flex flex-wrap gap-2">
          {(
            [
              ["overview", "Overview", BarChart3],
              ["jobs", "Jobs & Questions", Briefcase],
              ["candidates", "Candidates & Search", Users],
              ["applications", "Applications & Screening", ClipboardCheck],
              ...(isStaff ? [["reports", "Reports & Activity Log", Shield]] : []),
            ] as [Tab, string, React.ComponentType<{ className?: string }>][]
          ).map(([key, label, Icon]) => (
            <button
              key={key}
              type="button"
              onClick={() => setTab(key)}
              className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition ${
                tab === key
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-100"
              }`}
            >
              <Icon className="h-4 w-4" />
              {label}
            </button>
          ))}
        </div>

        {/* OVERVIEW TAB */}
        {tab === "overview" && (
          <div className="space-y-6">
            {analytics && (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {[
                  ["Open Jobs", `${analytics.open_jobs} / ${analytics.total_jobs}`],
                  ["Candidates", String(analytics.total_candidates)],
                  ["Completed Interviews", `${analytics.completed_interviews} / ${analytics.total_interviews}`],
                  ["Avg AI Score", `${analytics.avg_overall_score}%`],
                ].map(([title, val]) => (
                  <Card key={title}>
                    <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                      {title}
                    </p>
                    <p className="mt-2 text-2xl font-bold text-slate-900">{val}</p>
                  </Card>
                ))}
              </div>
            )}

            <Card>
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900">
                  Scheduled & Active AI Interviews
                </h2>
                <Badge tone="slate">{interviews.length} total</Badge>
              </div>
              {interviews.length === 0 ? (
                <p className="text-sm text-slate-500">
                  No interviews scheduled yet. Screen an application in the Applications tab to schedule one.
                </p>
              ) : (
                <div className="space-y-3">
                  {interviews.map((iv) => (
                    <div
                      key={iv.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-3.5"
                    >
                      <div>
                        <p className="text-sm font-semibold text-slate-900">
                          {iv.candidate_name || "Candidate"} — {iv.job_title || "Role"}
                        </p>
                        <p className="text-xs text-slate-500">
                          Mode: {iv.mode} • Stage: {iv.current_stage} • Turns: {iv.turns.length}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge tone={iv.status === "COMPLETED" ? "emerald" : "indigo"}>
                          {iv.status}
                        </Badge>
                        <Link
                          href={`/interview/${iv.id}`}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
                        >
                          <Video className="h-3.5 w-3.5" /> Open Interview Room
                        </Link>
                        {isStaff && (
                          <Button
                            variant="secondary"
                            onClick={() => handleGenerateReport(iv.id)}
                          >
                            <FileText className="h-3.5 w-3.5" /> Generate Report
                          </Button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>
        )}

        {/* JOBS TAB */}
        {tab === "jobs" && (
          <div className="grid gap-6 lg:grid-cols-12">
            {isStaff && (
              <div className="space-y-6 lg:col-span-5">
                <Card>
                  <h2 className="mb-3 text-base font-semibold">Create Job Requisition</h2>
                  <form onSubmit={handleCreateJob} className="space-y-3">
                    <Input
                      placeholder="Job Title (e.g., Senior AI Engineer)"
                      value={jobTitle}
                      onChange={(e) => setJobTitle(e.target.value)}
                      required
                    />
                    <Input
                      placeholder="Required skills (comma-separated, e.g. Python, SQL, React)"
                      value={jobSkills}
                      onChange={(e) => setJobSkills(e.target.value)}
                    />
                    <Textarea
                      rows={4}
                      placeholder="Detailed job description, responsibilities, and qualifications..."
                      value={jobDesc}
                      onChange={(e) => setJobDesc(e.target.value)}
                      required
                    />
                    <Button type="submit" className="w-full">
                      <Plus className="h-4 w-4" /> Publish Job
                    </Button>
                  </form>
                </Card>

                <Card>
                  <h2 className="mb-3 text-base font-semibold">Add Interview Question</h2>
                  <form onSubmit={handleAddQuestion} className="space-y-3">
                    <Input
                      placeholder="Target skill (e.g. System Design, SQL, Leadership)"
                      value={qbSkill}
                      onChange={(e) => setQbSkill(e.target.value)}
                      required
                    />
                    <Textarea
                      rows={3}
                      placeholder="Interview question prompt..."
                      value={qbText}
                      onChange={(e) => setQbText(e.target.value)}
                      required
                    />
                    <Button type="submit" variant="secondary" className="w-full">
                      Save to Question Bank
                    </Button>
                  </form>
                </Card>
              </div>
            )}

            <div className={isStaff ? "space-y-4 lg:col-span-7" : "space-y-4 lg:col-span-12"}>
              <Card>
                <h2 className="mb-3 text-base font-semibold">Open Requisitions ({jobs.length})</h2>
                <div className="space-y-3">
                  {jobs.map((j) => (
                    <div key={j.id} className="rounded-lg border border-slate-200 p-4">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <h3 className="text-sm font-semibold text-slate-900">{j.title}</h3>
                          <p className="text-xs text-slate-500">
                            {j.department} • {j.location} • {j.employment_type}
                          </p>
                        </div>
                        <Badge tone="emerald">{j.status}</Badge>
                      </div>
                      <p className="mt-2 text-xs leading-relaxed text-slate-600">{j.description}</p>
                      <div className="mt-2.5 flex flex-wrap gap-1.5">
                        {j.required_skills.map((s) => (
                          <Badge key={s} tone="indigo">{s}</Badge>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </Card>

              {isStaff && questions.length > 0 && (
                <Card>
                  <h2 className="mb-3 text-base font-semibold">Company Question Bank ({questions.length})</h2>
                  <ul className="space-y-2 text-xs text-slate-700">
                    {questions.map((q) => (
                      <li key={q.id} className="rounded border border-slate-100 bg-slate-50 p-2.5">
                        <span className="font-semibold text-indigo-700">[{q.skill}]</span> {q.question_text}
                      </li>
                    ))}
                  </ul>
                </Card>
              )}
            </div>
          </div>
        )}

        {/* CANDIDATES & RAG TAB */}
        {tab === "candidates" && (
          <div className="grid gap-6 lg:grid-cols-12">
            <div className="space-y-6 lg:col-span-5">
              <Card>
                <h2 className="mb-3 text-base font-semibold">Add Candidate</h2>
                <form onSubmit={handleCreateCandidate} className="space-y-3">
                  <Input
                    placeholder="Candidate Full Name"
                    value={candName}
                    onChange={(e) => setCandName(e.target.value)}
                    required
                  />
                  <Input
                    type="email"
                    placeholder="Candidate Email"
                    value={candEmail}
                    onChange={(e) => setCandEmail(e.target.value)}
                    required
                  />
                  <Button type="submit" className="w-full">
                    <Plus className="h-4 w-4" /> Register Candidate
                  </Button>
                </form>
              </Card>

              {isStaff && (
                <Card>
                  <h2 className="mb-3 text-base font-semibold">Search Candidate Profiles</h2>
                  <form onSubmit={handleRagSearch} className="flex gap-2">
                    <Input
                      value={ragQuery}
                      onChange={(e) => setRagQuery(e.target.value)}
                      placeholder="Search skills, projects, or experience..."
                    />
                    <Button type="submit" variant="secondary">
                      <Search className="h-4 w-4" />
                    </Button>
                  </form>
                  <div className="mt-3 space-y-2">
                    {ragHits.map((hit) => (
                      <div key={hit.chunk_id} className="rounded border border-slate-200 bg-slate-50 p-2.5 text-xs">
                        <div className="flex justify-between font-medium text-indigo-700">
                          <span>{hit.source_type} • Page {hit.page_num} ({hit.section_name})</span>
                          <span>Relevance {Math.round(hit.score * 100)}%</span>
                        </div>
                        <p className="mt-1 text-slate-700">{hit.content}</p>
                      </div>
                    ))}
                  </div>
                </Card>
              )}
            </div>

            <div className="lg:col-span-7">
              <Card>
                <h2 className="mb-3 text-base font-semibold">Candidates & PDF Resumes ({candidates.length})</h2>
                <div className="space-y-4">
                  {candidates.map((c) => {
                    const cResumes = resumesByCand[c.id] || [];
                    return (
                      <div key={c.id} className="rounded-lg border border-slate-200 p-4">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <p className="text-sm font-semibold text-slate-900">{c.full_name}</p>
                            <p className="text-xs text-slate-500">{c.email}</p>
                          </div>
                          <div className="flex items-center gap-2">
                            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50">
                              <Upload className="h-3.5 w-3.5" /> Upload PDF
                              <input
                                type="file"
                                accept=".pdf,application/pdf"
                                className="hidden"
                                onChange={(e) =>
                                  void handleUploadResume(c.id, e.target.files?.[0] || null)
                                }
                              />
                            </label>
                            {isStaff && (
                              <Button
                                variant="danger"
                                onClick={() => void handleDeleteCandidate(c.id)}
                                title="Delete Candidate Data"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </Button>
                            )}
                          </div>
                        </div>
                        {cResumes.map((r) => (
                          <div key={r.id} className="mt-3 rounded bg-slate-50 p-3 text-xs">
                            <p className="font-medium text-slate-800">
                              {r.filename} • {r.chunk_count} sections parsed
                            </p>
                            <div className="mt-1.5 flex flex-wrap gap-1">
                              {(r.parsed_profile.skills || []).map((sk) => (
                                <Badge key={sk} tone="emerald">{sk}</Badge>
                              ))}
                            </div>
                          </div>
                        ))}
                      </div>
                    );
                  })}
                </div>
              </Card>
            </div>
          </div>
        )}

        {/* APPLICATIONS & SCREENING TAB */}
        {tab === "applications" && (
          <div className="space-y-6">
            <Card>
              <h2 className="mb-3 text-base font-semibold">Submit Application</h2>
              <form onSubmit={handleApply} className="grid gap-3 sm:grid-cols-3">
                <select
                  className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  value={applyJobId}
                  onChange={(e) => setApplyJobId(e.target.value)}
                  required
                >
                  <option value="">Select Job</option>
                  {jobs.map((j) => (
                    <option key={j.id} value={j.id}>{j.title}</option>
                  ))}
                </select>
                <select
                  className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  value={applyCandId}
                  onChange={(e) => setApplyCandId(e.target.value)}
                  required
                >
                  <option value="">Select Candidate</option>
                  {candidates.map((c) => (
                    <option key={c.id} value={c.id}>{c.full_name}</option>
                  ))}
                </select>
                <Button type="submit">Create Application</Button>
              </form>
            </Card>

            <Card>
              <h2 className="mb-3 text-base font-semibold">Pipeline & Explainable AI Screening</h2>
              <div className="space-y-4">
                {applications.map((a) => (
                  <div key={a.id} className="rounded-lg border border-slate-200 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <p className="text-sm font-semibold text-slate-900">
                          {a.candidate_name} → {a.job_title}
                        </p>
                        <p className="text-xs text-slate-500">{a.candidate_email}</p>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge tone="indigo">{a.stage}</Badge>
                        {isStaff && (
                          <>
                            <Button
                              variant="secondary"
                              onClick={() => void handleScreen(a.id)}
                            >
                              <Sparkles className="h-3.5 w-3.5" /> AI Screen
                            </Button>
                            <Button
                              onClick={() => void handleScheduleInterview(a.id, "TEXT")}
                            >
                              Schedule Text Interview
                            </Button>
                            <Button
                              variant="secondary"
                              onClick={() => void handleScheduleInterview(a.id, "VOICE")}
                            >
                              Schedule Voice Interview
                            </Button>
                          </>
                        )}
                      </div>
                    </div>

                    {a.screening && (
                      <div className="mt-3 rounded-lg border border-indigo-100 bg-indigo-50/50 p-3 text-xs">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-indigo-900">
                            AI Fit Score: {a.screening.overall_score}/100 ({a.screening.recommendation.replace(/_/g, " ")})
                          </span>
                        </div>
                        <p className="mt-1 text-slate-700">{a.screening.summary}</p>
                        {a.screening.citations.map((cit, idx) => (
                          <blockquote
                            key={idx}
                            className="mt-2 border-l-2 border-indigo-400 pl-2.5 italic text-slate-600"
                          >
                            &ldquo;{cit.quote}&rdquo; (Page {cit.page_num})
                          </blockquote>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </Card>
          </div>
        )}

        {/* REPORTS & AUDIT LOGS TAB */}
        {tab === "reports" && isStaff && (
          <div className="grid gap-6 lg:grid-cols-12">
            <div className="space-y-4 lg:col-span-7">
              <Card>
                <h2 className="mb-3 text-base font-semibold">Explainable Interview Reports ({reports.length})</h2>
                <div className="space-y-4">
                  {reports.map((r) => (
                    <div key={r.id} className="rounded-lg border border-slate-200 p-4 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-sm font-semibold text-slate-900">
                          {r.candidate_name} — {r.job_title}
                        </p>
                        <div className="flex gap-2">
                          <Badge tone="indigo">Score {r.overall_score}%</Badge>
                          <Badge tone={r.human_overridden ? "amber" : "emerald"}>
                            {r.human_overridden
                              ? `HR Override: ${r.override_recommendation}`
                              : `AI: ${r.hiring_recommendation}`}
                          </Badge>
                        </div>
                      </div>
                      <p className="mt-2 text-slate-700">{r.executive_summary}</p>
                      <div className="mt-2 grid grid-cols-3 gap-2 text-center">
                        <div className="rounded bg-slate-50 p-1.5">Tech: {r.technical_score}</div>
                        <div className="rounded bg-slate-50 p-1.5">Comm: {r.communication_score}</div>
                        <div className="rounded bg-slate-50 p-1.5">Code: {r.coding_score}</div>
                      </div>
                      {r.hr_notes && (
                        <p className="mt-2 rounded bg-amber-50 p-2 text-amber-900">
                          HR Notes: {r.hr_notes}
                        </p>
                      )}
                      <Button
                        variant="secondary"
                        className="mt-3"
                        onClick={() => setOverrideTargetId(r.id)}
                      >
                        HR Human Override
                      </Button>
                    </div>
                  ))}
                </div>
              </Card>

              {overrideTargetId && (
                <Card>
                  <h3 className="mb-3 text-sm font-semibold">Record HR Override Decision</h3>
                  <form onSubmit={handleOverrideReport} className="space-y-3">
                    <select
                      className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                      value={overrideRec}
                      onChange={(e) => setOverrideRec(e.target.value)}
                    >
                      <option value="STRONG_HIRE">STRONG_HIRE</option>
                      <option value="HIRE">HIRE</option>
                      <option value="LEAN_NO">LEAN_NO</option>
                      <option value="NO_HIRE">NO_HIRE</option>
                    </select>
                    <Textarea
                      rows={3}
                      placeholder="Explain human panel rationale..."
                      value={overrideNotes}
                      onChange={(e) => setOverrideNotes(e.target.value)}
                      required
                    />
                    <div className="flex gap-2">
                      <Button type="submit">Save HR Override</Button>
                      <Button
                        type="button"
                        variant="ghost"
                        onClick={() => setOverrideTargetId("")}
                      >
                        Cancel
                      </Button>
                    </div>
                  </form>
                </Card>
              )}
            </div>

            <div className="lg:col-span-5">
              <Card>
                <h2 className="mb-3 text-base font-semibold">Workspace Activity Log</h2>
                <div className="max-h-[540px] space-y-2 overflow-y-auto pr-1 text-xs">
                  {auditLogs.map((log) => (
                    <div key={log.id} className="rounded border border-slate-100 bg-slate-50 p-2.5">
                      <div className="flex justify-between font-medium text-slate-800">
                        <span>{log.action}</span>
                        <span className="text-slate-400">
                          {new Date(log.created_at).toLocaleTimeString()}
                        </span>
                      </div>
                      <p className="mt-1 text-slate-600">{log.summary}</p>
                    </div>
                  ))}
                </div>
              </Card>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
