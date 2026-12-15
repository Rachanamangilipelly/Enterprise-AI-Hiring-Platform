"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  Bot,
  CheckCircle2,
  Code2,
  Mic,
  MicOff,
  Play,
  Send,
  Volume2,
  VolumeX,
} from "lucide-react";

import { Badge, Button, Card, Input, Textarea } from "@/components/ui";
import { apiFetch, buildInterviewWsUrl } from "@/lib/api";
import type {
  CodingChallenge,
  CodingSubmission,
  Interview,
  InterviewTurnReplyResponse,
} from "@/types/api";

const LANGUAGES = [
  "python",
  "typescript",
  "javascript",
  "java",
  "cpp",
  "csharp",
  "go",
  "rust",
] as const;

export default function InterviewRoomPage() {
  const params = useParams<{ id: string }>();
  const interviewId = params.id;

  const [interview, setInterview] = useState<Interview | null>(null);
  const [message, setMessage] = useState("");
  const [wsConnected, setWsConnected] = useState(false);
  const [voiceActive, setVoiceActive] = useState(false);
  const [ttsPlaying, setTtsPlaying] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  // Coding Assessment State
  const [challenges, setChallenges] = useState<CodingChallenge[]>([]);
  const [selectedChallengeId, setSelectedChallengeId] = useState("");
  const [language, setLanguage] = useState<string>("python");
  const [sourceCode, setSourceCode] = useState("");
  const [submission, setSubmission] = useState<CodingSubmission | null>(null);
  const [submittingCode, setSubmittingCode] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);

  const loadRoom = useCallback(async () => {
    try {
      const iv = await apiFetch<Interview>(`/api/v1/interviews/${interviewId}`);
      setInterview(iv);
      const chList = await apiFetch<CodingChallenge[]>(
        "/api/v1/assessments/challenges"
      );
      setChallenges(chList);
      if (chList.length > 0) {
        setSelectedChallengeId(chList[0].id);
        setSourceCode(chList[0].starter_code["python"] || "");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load interview");
    }
  }, [interviewId]);

  useEffect(() => {
    void loadRoom();
    return () => {
      wsRef.current?.close();
    };
  }, [loadRoom]);

  function connectWebSocket() {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) return;
    const ws = new WebSocket(buildInterviewWsUrl(interviewId));
    ws.onopen = () => setWsConnected(true);
    ws.onclose = () => setWsConnected(false);
    ws.onmessage = (ev) => {
      const data = JSON.parse(ev.data) as {
        type: string;
        interview?: Interview;
      };
      if (data.type === "session_ready" && data.interview) {
        setInterview(data.interview);
      } else if (data.type === "tts_sentence") {
        setTtsPlaying(true);
      } else if (data.type === "tts_cancelled") {
        setTtsPlaying(false);
      } else if (data.type === "ai_done") {
        setTtsPlaying(false);
        void loadRoom();
      }
    };
    wsRef.current = ws;
  }

  async function handleStartRest() {
    setError("");
    try {
      const started = await apiFetch<Interview>(
        `/api/v1/interviews/${interviewId}/start`,
        { method: "POST" }
      );
      setInterview(started);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start interview");
    }
  }

  async function handleSendTurn(e: React.FormEvent) {
    e.preventDefault();
    if (!message.trim()) return;
    setError("");
    setSending(true);
    const content = message.trim();
    setMessage("");

    try {
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        wsRef.current.send(
          JSON.stringify({
            type: voiceActive ? "audio_chunk" : "candidate_message",
            content,
            transcript_hint: content,
          })
        );
      } else {
        const res = await apiFetch<InterviewTurnReplyResponse>(
          `/api/v1/interviews/${interviewId}/turns`,
          { method: "POST", body: JSON.stringify({ content }) }
        );
        setInterview(res.interview);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send response");
    } finally {
      setSending(false);
    }
  }

  function handleBargeIn() {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "barge_in" }));
    }
    setTtsPlaying(false);
  }

  async function handleSubmitCode() {
    if (!selectedChallengeId) return;
    setSubmittingCode(true);
    setError("");
    try {
      const res = await apiFetch<CodingSubmission>("/api/v1/assessments/submit", {
        method: "POST",
        body: JSON.stringify({
          challenge_id: selectedChallengeId,
          interview_id: interviewId,
          application_id: interview?.application_id,
          language,
          source_code: sourceCode,
        }),
      });
      setSubmission(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Code submission failed");
    } finally {
      setSubmittingCode(false);
    }
  }

  const activeChallenge = challenges.find((c) => c.id === selectedChallengeId);

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white px-6 py-4">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Link
              href="/dashboard"
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Dashboard
            </Link>
            <div>
              <h1 className="text-base font-bold text-slate-900">
                AI Interview & Coding Room
              </h1>
              <p className="text-xs text-slate-500">
                {interview?.candidate_name || "Candidate"} •{" "}
                {interview?.job_title || "Role"} • Stage:{" "}
                {interview?.current_stage || "INTRO"}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={wsConnected ? "emerald" : "slate"}>
              {wsConnected ? "Live Session Connected" : "Standard Mode"}
            </Badge>
            <Button variant="secondary" onClick={connectWebSocket}>
              Connect Live Audio
            </Button>
            <Button
              variant={voiceActive ? "primary" : "secondary"}
              onClick={() => setVoiceActive((v) => !v)}
            >
              {voiceActive ? (
                <>
                  <Mic className="h-4 w-4" /> Voice Mode On
                </>
              ) : (
                <>
                  <MicOff className="h-4 w-4" /> Text Mode
                </>
              )}
            </Button>
            {ttsPlaying && (
              <Button variant="danger" onClick={handleBargeIn}>
                <VolumeX className="h-4 w-4" /> Interrupt AI (Barge-In)
              </Button>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto grid max-w-7xl gap-6 px-6 py-6 lg:grid-cols-12">
        {error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2 text-sm text-rose-700 lg:col-span-12">
            {error}
          </div>
        )}

        {/* Left: Adaptive AI Interview */}
        <section className="space-y-4 lg:col-span-6">
          <Card className="flex h-[620px] flex-col">
            <div className="mb-3 flex items-center justify-between border-b border-slate-100 pb-3">
              <div className="flex items-center gap-2">
                <Bot className="h-5 w-5 text-indigo-600" />
                <h2 className="text-sm font-semibold text-slate-900">
                  AI Technical Interviewer
                </h2>
                {ttsPlaying && (
                  <Badge tone="indigo">
                    <Volume2 className="mr-1 h-3 w-3" /> Speaking
                  </Badge>
                )}
              </div>
              {(!interview || interview.turns.length === 0) && (
                <Button onClick={handleStartRest}>
                  <Play className="h-3.5 w-3.5" /> Start Interview
                </Button>
              )}
            </div>

            <div className="flex-1 space-y-3 overflow-y-auto pr-1">
              {(interview?.turns || []).map((t) => (
                <div
                  key={t.id}
                  className={`rounded-xl p-3 text-sm ${
                    t.speaker === "AI"
                      ? "mr-8 border border-indigo-100 bg-indigo-50/70 text-slate-800"
                      : "ml-8 bg-slate-900 text-white"
                  }`}
                >
                  <div className="mb-1 flex items-center justify-between text-[11px] opacity-75">
                    <span>{t.speaker === "AI" ? "AI Interviewer" : "You"}</span>
                    <span>{t.question_type}</span>
                  </div>
                  <p className="leading-relaxed">{t.content}</p>
                </div>
              ))}
            </div>

            <form onSubmit={handleSendTurn} className="mt-3 flex gap-2 border-t border-slate-100 pt-3">
              <Input
                placeholder={
                  interview?.status === "COMPLETED"
                    ? "Interview completed"
                    : "Type your answer (or voice transcript)..."
                }
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                disabled={sending || interview?.status === "COMPLETED"}
              />
              <Button
                type="submit"
                disabled={sending || interview?.status === "COMPLETED"}
              >
                <Send className="h-4 w-4" />
              </Button>
            </form>
          </Card>
        </section>

        {/* Right: Coding Assessment */}
        <section className="space-y-4 lg:col-span-6">
          <Card className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Code2 className="h-5 w-5 text-indigo-600" />
                <h2 className="text-sm font-semibold text-slate-900">
                  Live Coding Assessment
                </h2>
              </div>

              <select
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium"
                value={language}
                onChange={(e) => {
                  const nextLang = e.target.value;
                  setLanguage(nextLang);
                  if (activeChallenge?.starter_code[nextLang]) {
                    setSourceCode(activeChallenge.starter_code[nextLang]);
                  }
                }}
              >
                {LANGUAGES.map((lang) => (
                  <option key={lang} value={lang}>
                    {lang.toUpperCase()}
                  </option>
                ))}
              </select>
            </div>

            {activeChallenge && (
              <div className="rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
                <p className="font-semibold text-slate-900">
                  {activeChallenge.title} ({activeChallenge.difficulty})
                </p>
                <p className="mt-1">{activeChallenge.description}</p>
              </div>
            )}

            <Textarea
              rows={12}
              className="font-mono text-xs"
              value={sourceCode}
              onChange={(e) => setSourceCode(e.target.value)}
            />

            <div className="flex items-center justify-between">
              <span className="text-xs text-slate-500">
                Executes safely in an isolated cloud sandbox
              </span>
              <Button onClick={handleSubmitCode} disabled={submittingCode}>
                {submittingCode ? "Evaluating..." : "Run & Evaluate Code"}
              </Button>
            </div>

            {submission && (
              <div className="rounded-lg border border-emerald-200 bg-emerald-50/70 p-3 text-xs">
                <div className="flex items-center justify-between font-semibold text-emerald-900">
                  <span className="inline-flex items-center gap-1">
                    <CheckCircle2 className="h-4 w-4" />
                    Passed {submission.passed_tests}/{submission.total_tests} test cases
                  </span>
                  <span>
                    Time: {submission.ai_review.time_complexity} • Space:{" "}
                    {submission.ai_review.space_complexity}
                  </span>
                </div>
                <p className="mt-1.5 text-slate-700">
                  Quality Score: {submission.ai_review.code_quality_score}/100 —{" "}
                  {submission.ai_review.edge_case_handling}
                </p>
              </div>
            )}
          </Card>
        </section>
      </main>
    </div>
  );
}
