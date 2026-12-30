import { AskAnswer, DubJob, LanguageCode, TranscriptSegment } from '../types';
import { answerFromTranscript } from './askVideo';

const AUTH_TOKEN_KEY = 'bolsign_auth_token';

export function getAuthToken(): string | null {
  try {
    return window.localStorage.getItem(AUTH_TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setAuthToken(token: string | null): void {
  try {
    if (token) window.localStorage.setItem(AUTH_TOKEN_KEY, token);
    else window.localStorage.removeItem(AUTH_TOKEN_KEY);
  } catch {
    // ignore storage errors
  }
}

function authHeaders(extra: Record<string, string> = {}): Record<string, string> {
  const token = getAuthToken();
  return token ? { ...extra, Authorization: `Bearer ${token}` } : extra;
}

export interface AuthUser {
  id: string;
  email: string;
  createdAt: string;
}

export interface AuthResponse {
  token: string;
  user: AuthUser;
  credits: number;
}

export interface PricingInfo {
  creditsPerMinute: number;
  freeCredits: number;
  packCredits: number;
  packPricePaise: number;
  currency: string;
  maxVideoSeconds: number;
  dailySpendCapCredits: number;
  razorpayConfigured: boolean;
  razorpayKeyId: string | null;
  mockMode: boolean;
}

export interface BackendHealth {
  status: string;
  mockMode: boolean;
  ffmpegAvailable: boolean;
  ffprobeAvailable?: boolean;
  sarvamConfigured: boolean;
  razorpayConfigured?: boolean;
  dailyApiRemaining: number;
  dailyApiCap?: number;
  maxRedubsPerJob?: number;
  dailySpendCredits?: number;
  dailySpendCapCredits?: number;
  creditsPerMinute?: number;
  newUserFreeCredits?: number;
  authRequired?: boolean;
  maxUploadMb: number;
  maxVideoSeconds: number;
  online: boolean;
}

export async function registerUser(email: string, password: string): Promise<AuthResponse> {
  const res = await fetch('/api/auth/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Sign up failed' }));
    throw new Error(err.detail || 'Sign up failed');
  }
  const data: AuthResponse = await res.json();
  setAuthToken(data.token);
  return data;
}

export async function loginUser(email: string, password: string): Promise<AuthResponse> {
  const res = await fetch('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Sign in failed' }));
    throw new Error(err.detail || 'Sign in failed');
  }
  const data: AuthResponse = await res.json();
  setAuthToken(data.token);
  return data;
}

export async function logoutUser(): Promise<void> {
  await fetch('/api/auth/logout', { method: 'POST', headers: authHeaders() }).catch(() => {});
  setAuthToken(null);
}

export async function fetchMe(): Promise<{
  user: AuthUser;
  credits: number;
  ledger: Array<{ id: number; delta: number; reason: string; refId?: string; createdAt: string }>;
} | null> {
  const token = getAuthToken();
  if (!token) return null;
  const res = await fetch('/api/auth/me', { headers: authHeaders() });
  if (res.status === 401) {
    setAuthToken(null);
    return null;
  }
  if (!res.ok) return null;
  return res.json();
}

export async function deleteMyAccount(): Promise<void> {
  const res = await fetch('/api/auth/me', { method: 'DELETE', headers: authHeaders() });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Delete failed' }));
    throw new Error(err.detail || 'Delete failed');
  }
  setAuthToken(null);
}

export async function fetchPricing(): Promise<PricingInfo | null> {
  try {
    const res = await fetch('/api/pricing');
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export async function createCreditOrder(): Promise<{
  orderId: string;
  amountPaise: number;
  currency: string;
  credits: number;
  keyId: string | null;
  mock: boolean;
}> {
  const res = await fetch('/api/payments/razorpay/order', {
    method: 'POST',
    headers: authHeaders(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Order creation failed' }));
    throw new Error(err.detail || 'Order creation failed');
  }
  return res.json();
}

export async function verifyCreditPayment(params: {
  razorpay_order_id: string;
  razorpay_payment_id: string;
  razorpay_signature: string;
}): Promise<{ ok: boolean; credited: boolean; balance: number }> {
  const res = await fetch('/api/payments/razorpay/verify', {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Payment verification failed' }));
    throw new Error(err.detail || 'Payment verification failed');
  }
  return res.json();
}

/** Fetch a protected audio/video endpoint with Authorization header and return a Blob URL. */
export async function fetchAuthedBlobUrl(url: string): Promise<string> {
  const res = await fetch(url, { headers: authHeaders() });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to load media' }));
    throw new Error(err.detail || 'Failed to load media');
  }
  const blob = await res.blob();
  return URL.createObjectURL(blob);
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

  const res = await fetch('/api/jobs', { method: 'POST', headers: authHeaders(), body: form });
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
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ segments, targetLang, lockedTerms }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Voicing failed' }));
    throw new Error(err.detail || 'Voicing failed');
  }
  return res.json();
}

export async function fetchBackendJob(jobId: string): Promise<DubJob | null> {
  const res = await fetch(`/api/jobs/${encodeURIComponent(jobId)}`, { headers: authHeaders() });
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
    headers: authHeaders({ 'Content-Type': 'application/json' }),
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
      headers: authHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify({ question }),
    });
    if (!res.ok) throw new Error('Backend QA unavailable');
    return res.json();
  } catch {
    return answerFromTranscript(question, segments);
  }
}
