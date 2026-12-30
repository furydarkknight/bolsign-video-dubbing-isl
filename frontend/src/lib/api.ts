import { AskAnswer, DubJob, LanguageCode, TranscriptSegment } from '../types';
import { answerFromTranscript } from './askVideo';

export interface BackendHealth {
  status: string;
  mockMode: boolean;
  ffmpegAvailable: boolean;
  sarvamConfigured: boolean;
  dailyApiRemaining: number;
  maxUploadMb: number;
  maxVideoSeconds: number;
  online: boolean;
}

export async function fetchHealth(): Promise<BackendHealth> {
  try {
    const res = await fetch('/health', { method: 'GET' });
    if (!res.ok) throw new Error('Health check failed');
    const data = await res.json();
    return { ...data, online: true };
  } catch {
    return {
      status: 'offline-demo',
      mockMode: true,
      ffmpegAvailable: false,
      sarvamConfigured: false,
      dailyApiRemaining: 0,
      maxUploadMb: 60,
      maxVideoSeconds: 120,
      online: false,
    };
  }
}

export interface LexiconPayload {
  vocab: string[];
  stopWords: string[];
  supportedScript: string;
  note: string;
}

export async function fetchLexicon(): Promise<LexiconPayload | null> {
  try {
    const res = await fetch('/api/lexicon', { method: 'GET' });
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export async function createBackendJob(params: {
  file: File;
  sourceLang: LanguageCode;
  targetLang: LanguageCode;
  lockedTerms: string[];
  rightsConfirmed: boolean;
  reviewBeforeVoice?: boolean;
}): Promise<DubJob> {
  const form = new FormData();
  form.append('file', params.file);
  form.append('source_lang', params.sourceLang);
  form.append('target_lang', params.targetLang);
  form.append('locked_terms', JSON.stringify(params.lockedTerms));
  form.append('rights_confirmed', String(params.rightsConfirmed));
  form.append('review_before_voice', String(params.reviewBeforeVoice ?? true));

  const res = await fetch('/api/jobs', { method: 'POST', body: form });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Upload failed' }));
    throw new Error(err.detail || 'Upload failed');
  }
  return res.json();
}

export async function voiceReviewedJob(
  jobId: string,
  segments: TranscriptSegment[],
  targetLang: LanguageCode,
  lockedTerms: string[]
): Promise<DubJob> {
  const res = await fetch(`/api/jobs/${encodeURIComponent(jobId)}/voice`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ segments, targetLang, lockedTerms }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Voicing failed' }));
    throw new Error(err.detail || 'Voicing failed');
  }
  return res.json();
}

export async function fetchBackendJob(jobId: string): Promise<DubJob | null> {
  const res = await fetch(`/api/jobs/${encodeURIComponent(jobId)}`);
  if (res.status === 404) return null;
  if (!res.ok) throw new Error('Failed to fetch job');
  return res.json();
}

export async function redubBackendJob(
  jobId: string,
  segments: TranscriptSegment[],
  targetLang: LanguageCode,
  lockedTerms: string[]
): Promise<DubJob> {
  const res = await fetch(`/api/jobs/${encodeURIComponent(jobId)}/redub`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ segments, targetLang, lockedTerms }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Re-dub failed' }));
    throw new Error(err.detail || 'Re-dub failed');
  }
  return res.json();
}

export async function askVideoBackend(
  jobId: string,
  question: string,
  segments: TranscriptSegment[]
): Promise<AskAnswer> {
  try {
    const res = await fetch(`/api/jobs/${encodeURIComponent(jobId)}/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
    });
    if (!res.ok) throw new Error('Backend QA unavailable');
    return res.json();
  } catch {
    return answerFromTranscript(question, segments);
  }
}
