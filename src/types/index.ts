export type CefrLevel = 'A1' | 'A2' | 'B1' | 'B2' | 'C1' | 'C2';

export type PageKey =
  | 'landing'
  | 'auth'
  | 'dashboard'
  | 'speaking'
  | 'pronunciation'
  | 'writing'
  | 'cefr'
  | 'progress'
  | 'settings';

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  feedback?: SpeakingFeedback;
  createdAt: number;
  isDemo?: boolean;
}

export interface SpeakingFeedback {
  grammar: string;
  vocabulary: string;
  fluency: string;
  scoreOutOf100: number;
}

export interface ConversationContext {
  topic: string;
  level: CefrLevel;
}

export interface WritingFeedback {
  grammar: {
    score: number;
    notes: string[];
  };
  vocabulary: {
    score: number;
    notes: string[];
  };
  coherence: {
    score: number;
    notes: string[];
  };
  cefrLevel: CefrLevel;
  suggestions: string[];
  overallScore: number;
}

export interface PronunciationResult {
  transcript: string;
  words: PronunciationWord[];
  overallScore: number;
  recommendations: string[];
}

export interface PronunciationWord {
  word: string;
  status: 'good' | 'review' | 'difficult';
  note?: string;
}

export interface CefrQuestion {
  id: string;
  level: CefrLevel;
  prompt: string;
  options: string[];
  correctIndex: number;
  explanation: string;
}

export interface CefrResult {
  score: number;
  total: number;
  estimatedLevel: CefrLevel;
  perLevel: Record<CefrLevel, { correct: number; total: number }>;
}

export interface ActivityItem {
  id: string;
  type: 'speaking' | 'writing' | 'pronunciation' | 'cefr';
  title: string;
  detail: string;
  minutes: number;
  date: string;
}

export interface AppUser {
  name: string;
  username: string;
  email: string;
  isDemo: boolean;
  isStaff: boolean;
  cefrLevel: CefrLevel;
  joinedAt: string;
  dailyGoalMinutes: number;
  todayMinutes: number;
}

export interface UserStats {
  speakingSessions: number;
  writingSubmissions: number;
  avgSpeakingScore: number | null;
  avgWritingScore: number | null;
  activeToday: number;
  weekly: { day: string; count: number }[];
  recent: { id: string; type: 'speaking' | 'writing'; title: string; detail: string; score: number; date: string }[];
}

export interface PlatformStats {
  learners: number;
  speakingSessions: number;
  writingEvaluations: number;
  aiConfigured: boolean;
}

export interface AICapabilityStatus {
  configured: boolean;
  provider: string | null;
}
