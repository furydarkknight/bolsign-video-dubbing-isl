export type LanguageCode =
  | 'en-IN'
  | 'hi-IN'
  | 'bn-IN'
  | 'ta-IN'
  | 'te-IN'
  | 'mr-IN'
  | 'gu-IN'
  | 'kn-IN'
  | 'ml-IN'
  | 'pa-IN'
  | 'od-IN';

export interface LanguageOption {
  code: LanguageCode;
  name: string;
  nativeName: string;
  region: string;
}

export interface WordToken {
  word: string;
  normalized: string;
  start: number;
  end: number;
  status: 'signed' | 'fingerspelled' | 'skipped' | 'unsupported';
  locked?: boolean;
  gloss?: string;
}

export interface TranscriptSegment {
  id: string;
  start: number;
  end: number;
  sourceText: string;
  translatedText: string;
  words: WordToken[];
  confidence?: number;
}

export interface CoverageStats {
  total: number;
  signed: number;
  fingerspelled: number;
  skipped: number;
  unsupported?: number;
  signedPct: number;
  fingerspelledPct: number;
  skippedPct: number;
  unsupportedPct?: number;
  islSupported?: boolean;
  islNotice?: string;
}

export type PipelineStepKey =
  | 'extract'
  | 'transcribe'
  | 'translate'
  | 'voice'
  | 'merge'
  | 'signs';

export interface PipelineStepState {
  key: PipelineStepKey;
  label: string;
  status: 'pending' | 'running' | 'done' | 'skipped' | 'error';
  detail?: string;
}

export interface DubJob {
  id: string;
  title: string;
  filename: string;
  duration: number;
  sourceLang: LanguageCode;
  targetLang: LanguageCode;
  mockMode: boolean;
  status: 'uploading' | 'processing' | 'awaiting_review' | 'ready' | 'error' | 'expired';
  steps: PipelineStepState[];
  segments: TranscriptSegment[];
  lockedTerms: string[];
  coverage: CoverageStats;
  videoUrl?: string;
  dubbedAudioUrl?: string;
  dubbedVideoUrl?: string;
  createdAt: string;
  expiresAt?: string;
  error?: string;
  notice?: string;
}

export interface AskCitation {
  segmentId: string;
  start: number;
  end: number;
  excerpt: string;
}

export interface AskAnswer {
  question: string;
  answer: string;
  citations: AskCitation[];
  found: boolean;
}
