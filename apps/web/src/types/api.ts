export type Role = "PLATFORM_ADMIN" | "COMPANY_ADMIN" | "RECRUITER" | "CANDIDATE";

export interface User {
  id: string;
  company_id: string;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
  company_name: string;
}

export interface CompanySettings {
  id: string;
  name: string;
  slug: string;
  plan_tier: string;
  monthly_ai_quota: number;
  ai_calls_used: number;
  default_rubric: {
    technical_weight: number;
    communication_weight: number;
    coding_weight: number;
  };
  created_at: string;
}

export interface Job {
  id: string;
  company_id: string;
  title: string;
  department: string;
  location: string;
  employment_type: string;
  description: string;
  required_skills: string[];
  min_years_experience: number;
  status: "OPEN" | "PAUSED" | "CLOSED";
  created_at: string;
}

export interface QuestionBankItem {
  id: string;
  category: string;
  skill: string;
  difficulty: string;
  question_text: string;
  expected_signals: string[];
}

export interface Candidate {
  id: string;
  company_id: string;
  full_name: string;
  email: string;
  phone: string;
  linkedin_url: string;
  consent_given: boolean;
  created_at: string;
}

export interface Resume {
  id: string;
  candidate_id: string;
  filename: string;
  parse_status: string;
  chunk_count: number;
  parsed_profile: {
    full_name?: string;
    skills?: string[];
    years_experience?: number;
    summary?: string;
  };
  created_at: string;
}

export interface RAGSearchHit {
  chunk_id: string;
  source_type: string;
  source_id: string;
  page_num: number;
  section_name: string;
  content: string;
  score: number;
}

export interface EvidenceCitation {
  chunk_id: string;
  quote: string;
  page_num: number;
  relevance_note: string;
}

export interface ScreeningResult {
  id: string;
  application_id: string;
  overall_score: number;
  recommendation: string;
  matched_skills: string[];
  missing_skills: string[];
  strengths: string[];
  gaps: string[];
  citations: EvidenceCitation[];
  summary: string;
  prompt_version: string;
}

export interface Application {
  id: string;
  job_id: string;
  candidate_id: string;
  resume_id: string | null;
  stage: string;
  job_title: string;
  candidate_name: string;
  candidate_email: string;
  screening: ScreeningResult | null;
  created_at: string;
}

export interface InterviewTurn {
  id: string;
  interview_id: string;
  turn_index: number;
  speaker: "AI" | "CANDIDATE" | "SYSTEM";
  content: string;
  question_type: string;
  created_at: string;
}

export interface Interview {
  id: string;
  application_id: string;
  status: string;
  mode: "TEXT" | "VOICE" | "VIDEO";
  scheduled_at: string | null;
  timezone: string;
  current_stage: string;
  asked_questions: string[];
  turns: InterviewTurn[];
  candidate_name: string;
  job_title: string;
  interview_plan: {
    focus_areas?: string[];
    questions?: { question: string; category: string; target_skill: string }[];
  };
}

export interface InterviewTurnReplyResponse {
  interview: Interview;
  candidate_turn: InterviewTurn;
  ai_turn: InterviewTurn;
}

export interface CodingChallenge {
  id: string;
  title: string;
  description: string;
  difficulty: string;
  starter_code: Record<string, string>;
  sample_test_cases: { stdin: string; expected_stdout: string }[];
  total_test_cases: number;
}

export interface CodingSubmission {
  id: string;
  challenge_id: string;
  language: string;
  passed_tests: number;
  total_tests: number;
  judge0_result: {
    engine?: string;
    cases?: { case: number; hidden: boolean; status: string; passed: boolean; stderr?: string }[];
  };
  ai_review: {
    code_quality_score?: number;
    time_complexity?: string;
    space_complexity?: string;
    edge_case_handling?: string;
    strengths?: string[];
    improvements?: string[];
  };
}

export interface InterviewReport {
  id: string;
  interview_id: string;
  overall_score: number;
  hiring_recommendation: string;
  technical_score: number;
  communication_score: number;
  coding_score: number;
  executive_summary: string;
  evidence_highlights: string[];
  risks_and_gaps: string[];
  human_overridden: boolean;
  override_recommendation: string | null;
  hr_notes: string;
  candidate_name: string;
  job_title: string;
}

export interface AnalyticsSummary {
  total_jobs: number;
  open_jobs: number;
  total_candidates: number;
  total_applications: number;
  shortlisted_applications: number;
  total_interviews: number;
  completed_interviews: number;
  total_reports: number;
  avg_overall_score: number;
  stage_breakdown: Record<string, number>;
}

export interface AuditLog {
  id: string;
  actor_user_id: string;
  action: string;
  resource_type: string;
  resource_id: string;
  summary: string;
  created_at: string;
}
