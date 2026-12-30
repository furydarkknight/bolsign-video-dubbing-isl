import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  UploadCloud,
  CheckCircle2,
  Circle,
  Loader2,
  AlertCircle,
  Play,
  Pause,
  Volume2,
  Download,
  RefreshCw,
  Lock,
  Plus,
  X,
  MessageSquareText,
  Send,
  Clock,
  FileVideo,
  Info,
  Hand,
} from 'lucide-react';
import {
  AskAnswer,
  DubJob,
  LanguageCode,
  PipelineStepState,
  TranscriptSegment,
  WordToken,
} from '../types';
import { SUPPORTED_LANGUAGES, getLanguageByCode } from '../data/languages';
import {
  buildMockSegments,
  computeCoverage,
  createInitialDemoJob,
  tokenizeSegmentWords,
} from '../data/mockDemo';
import { ISLAvatarPanel } from './ISLAvatarPanel';
import { AuthCreditsBar } from './AuthCreditsBar';
import { downloadSRT, formatTimeShort } from '../lib/srt';
import {
  askVideoBackend,
  AuthUser,
  BackendHealth,
  createBackendJob,
  fetchAuthedBlobUrl,
  fetchBackendJob,
  fetchLexicon,
  fetchMe,
  fetchPricing,
  PricingInfo,
  redubBackendJob,
  voiceReviewedJob,
} from '../lib/api';
import { setBackendLexicon } from '../data/islLexicon';

const ACCEPTED_EXTS = ['.mp4', '.mov', '.webm'];
const SAMPLE_JOB_ID = 'demo-arrays-pointers';
const LAST_JOB_KEY = 'bolsign_last_job_id';

interface WorkspaceProps {
  health: BackendHealth;
  initialDemo?: boolean;
}

export const Workspace: React.FC<WorkspaceProps> = ({ health, initialDemo = true }) => {
  const [job, setJob] = useState<DubJob>(() => createInitialDemoJob('hi-IN'));
  const [sourceLang, setSourceLang] = useState<LanguageCode>('en-IN');
  const [targetLang, setTargetLang] = useState<LanguageCode>('hi-IN');
  const [lockedTerms, setLockedTerms] = useState<string[]>(['array', 'pointer', 'loop', 'function']);
  const [newTerm, setNewTerm] = useState('');

  // Upload state
  const [dragActive, setDragActive] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [rightsConfirmed, setRightsConfirmed] = useState(false);
  const [reviewBeforeVoice, setReviewBeforeVoice] = useState(true);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const maxVideoSeconds = health.maxVideoSeconds || 120;
  const maxVideoLabel =
    maxVideoSeconds % 60 === 0
      ? `${maxVideoSeconds / 60} min`
      : `${maxVideoSeconds}s`;

  // Playback state
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const dubbedAudioRef = useRef<HTMLAudioElement | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [audioTrack, setAudioTrack] = useState<'dubbed' | 'original'>('dubbed');
  const [captionsOn, setCaptionsOn] = useState(true);

  // Avatar controls (optional and off by default)
  const [showAvatar, setShowAvatar] = useState(false);
  const [avatarSize, setAvatarSize] = useState<'compact' | 'expanded'>('compact');
  const [avatarPosition, setAvatarPosition] = useState<'left' | 'right'>('right');
  const [avatarSpeed, setAvatarSpeed] = useState(1);
  const [replayWord, setReplayWord] = useState<WordToken | null>(null);

  // Ask the Video state
  const [question, setQuestion] = useState('');
  const [askHistory, setAskHistory] = useState<AskAnswer[]>([]);
  const [asking, setAsking] = useState(false);

  // Track if user edited transcript
  const [dirtyTranscript, setDirtyTranscript] = useState(false);
  const [redubbing, setRedubbing] = useState(false);
  const [redubError, setRedubError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const objectUrlRef = useRef<string | null>(null);
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [credits, setCredits] = useState(0);
  const [pricing, setPricing] = useState<PricingInfo | null>(null);
  const [dubbedAudioBlobUrl, setDubbedAudioBlobUrl] = useState<string | null>(null);
  const [dubbedVideoBlobUrl, setDubbedVideoBlobUrl] = useState<string | null>(null);

  const isSampleJob = job.id === SAMPLE_JOB_ID;
  const authRequired = Boolean(health.authRequired || !health.mockMode);

  // Load current user, credit balance, and pricing on mount
  useEffect(() => {
    if (!health.online) return;
    fetchPricing().then((p) => p && setPricing(p));
    fetchMe().then((me) => {
      if (me) {
        setAuthUser(me.user);
        setCredits(me.credits);
      }
    });
  }, [health.online]);

  // Fetch protected dubbed audio & MP4 with Authorization header -> Blob URLs
  useEffect(() => {
    let cancelled = false;
    let createdAudio: string | null = null;
    if (job.dubbedAudioUrl) {
      fetchAuthedBlobUrl(job.dubbedAudioUrl)
        .then((u) => {
          if (cancelled) {
            URL.revokeObjectURL(u);
          } else {
            createdAudio = u;
            setDubbedAudioBlobUrl(u);
          }
        })
        .catch(() => {
          if (!cancelled) setDubbedAudioBlobUrl(null);
        });
    } else {
      setDubbedAudioBlobUrl(null);
    }
    return () => {
      cancelled = true;
      if (createdAudio) URL.revokeObjectURL(createdAudio);
    };
  }, [job.dubbedAudioUrl]);

  useEffect(() => {
    let cancelled = false;
    let createdVideo: string | null = null;
    if (job.dubbedVideoUrl) {
      fetchAuthedBlobUrl(job.dubbedVideoUrl)
        .then((u) => {
          if (cancelled) {
            URL.revokeObjectURL(u);
          } else {
            createdVideo = u;
            setDubbedVideoBlobUrl(u);
          }
        })
        .catch(() => {
          if (!cancelled) setDubbedVideoBlobUrl(null);
        });
    } else {
      setDubbedVideoBlobUrl(null);
    }
    return () => {
      cancelled = true;
      if (createdVideo) URL.revokeObjectURL(createdVideo);
    };
  }, [job.dubbedVideoUrl]);

  // Clean up any created object URL on unmount
  useEffect(() => {
    return () => {
      if (objectUrlRef.current) {
        URL.revokeObjectURL(objectUrlRef.current);
        objectUrlRef.current = null;
      }
    };
  }, []);

  // Poll backend while a real job is processing
  useEffect(() => {
    if (isSampleJob) return;
    if (job.status !== 'uploading' && job.status !== 'processing') return;

    let cancelled = false;
    const poll = async () => {
      try {
        const updated = await fetchBackendJob(job.id);
        if (cancelled) return;
        if (!updated) {
          setJob((prev) => ({
            ...prev,
            status: 'expired',
            error: 'Job not found or expired on the server.',
          }));
          return;
        }
        setJob((prev) => ({
          ...updated,
          videoUrl: updated.videoUrl ?? prev.videoUrl,
        }));
        if (updated.duration > 0) {
          setSourceLang(updated.sourceLang);
          setTargetLang(updated.targetLang);
        }
      } catch (err) {
        if (cancelled) return;
        setJob((prev) => ({
          ...prev,
          status: 'error',
          error: err instanceof Error ? err.message : 'Failed to poll job status.',
        }));
      }
    };

    const timer = window.setInterval(poll, 800);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [job.id, job.status, isSampleJob]);

  // Simulated clock when playing the built-in demo (no real video file attached)
  useEffect(() => {
    if (!isPlaying || job.videoUrl) return;
    const id = window.setInterval(() => {
      setCurrentTime((t) => {
        const next = t + 0.1;
        if (next >= job.duration) {
          setIsPlaying(false);
          return 0;
        }
        return Number(next.toFixed(2));
      });
    }, 100);
    return () => window.clearInterval(id);
  }, [isPlaying, job.duration, job.videoUrl]);

  // Sync HTML5 video and dubbed audio track when loaded
  useEffect(() => {
    const v = videoRef.current;
    const a = dubbedAudioRef.current;
    if (v && job.videoUrl) {
      if (isPlaying) {
        v.play().catch(() => setIsPlaying(false));
      } else {
        v.pause();
      }
    }
    if (a && job.dubbedAudioUrl) {
      if (isPlaying && audioTrack === 'dubbed') {
        if (v && Math.abs(a.currentTime - v.currentTime) > 0.25) {
          a.currentTime = v.currentTime;
        }
        a.play().catch(() => {});
      } else {
        a.pause();
      }
    }
  }, [isPlaying, audioTrack, job.videoUrl, job.dubbedAudioUrl]);

  // Switch between original video audio and real dubbed audio track
  useEffect(() => {
    if (videoRef.current && job.videoUrl) {
      videoRef.current.muted = audioTrack === 'dubbed';
    }
    if (dubbedAudioRef.current && job.dubbedAudioUrl) {
      dubbedAudioRef.current.muted = audioTrack !== 'dubbed';
    }
  }, [audioTrack, job.videoUrl, job.dubbedAudioUrl]);

  // Hydrate shared tokenizer vocab & stop-words from backend when online
  useEffect(() => {
    if (!health.online) return;
    fetchLexicon().then((lex) => {
      if (lex) {
        setBackendLexicon(lex.vocab, lex.stopWords);
      }
    });
  }, [health.online]);

  // Load persisted job from backend (?job=<id> or sessionStorage) if present;
  // otherwise show the clearly labelled sample lecture.
  useEffect(() => {
    let cancelled = false;
    const params = new URLSearchParams(window.location.search);
    const savedId = params.get('job') || window.sessionStorage.getItem(LAST_JOB_KEY);

    if (savedId && savedId !== SAMPLE_JOB_ID && health.online) {
      fetchBackendJob(savedId)
        .then((loaded) => {
          if (cancelled) return;
          if (loaded) {
            setJob(loaded);
            setSourceLang(loaded.sourceLang);
            setTargetLang(loaded.targetLang);
            setLockedTerms(loaded.lockedTerms ?? []);
          } else {
            window.sessionStorage.removeItem(LAST_JOB_KEY);
            if (initialDemo) {
              setJob({
                ...createInitialDemoJob(targetLang),
                notice: 'Previous job expired or was cleared after restart. Showing sample lecture data.',
              });
            }
          }
        })
        .catch(() => {
          if (!cancelled && initialDemo) {
            setJob(createInitialDemoJob(targetLang));
          }
        });
      return () => {
        cancelled = true;
      };
    }

    if (initialDemo && job.id === SAMPLE_JOB_ID) {
      setJob(createInitialDemoJob(targetLang));
    }
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialDemo, health.online]);

  const activeSegment = useMemo(() => {
    return (
      job.segments.find((s) => currentTime >= s.start && currentTime < s.end) ??
      job.segments[job.segments.length - 1] ??
      null
    );
  }, [job.segments, currentTime]);

  const currentWord = useMemo(() => {
    if (!activeSegment) return null;
    return (
      activeSegment.words.find((w) => currentTime >= w.start && currentTime < w.end) ??
      activeSegment.words[0] ??
      null
    );
  }, [activeSegment, currentTime]);

  const seekTo = (timeSec: number) => {
    const clamped = Math.max(0, Math.min(job.duration, timeSec));
    setCurrentTime(clamped);
    setReplayWord(null);
    if (videoRef.current && job.videoUrl) {
      videoRef.current.currentTime = clamped;
    }
    if (dubbedAudioRef.current && job.dubbedAudioUrl) {
      dubbedAudioRef.current.currentTime = clamped;
    }
  };

  const handleFilePick = (file: File | null) => {
    setUploadError(null);
    if (!file) return;
    const ext = file.name.slice(file.name.lastIndexOf('.')).toLowerCase();
    if (!ACCEPTED_EXTS.includes(ext)) {
      setUploadError('Please upload an MP4, MOV, or WebM file.');
      return;
    }
    if (file.size > (health.maxUploadMb || 60) * 1024 * 1024) {
      setUploadError(`File exceeds the ${health.maxUploadMb || 60} MB upload limit.`);
      return;
    }
    setSelectedFile(file);
  };

  const loadSampleLecture = () => {
    if (objectUrlRef.current) {
      URL.revokeObjectURL(objectUrlRef.current);
      objectUrlRef.current = null;
    }
    window.sessionStorage.removeItem(LAST_JOB_KEY);
    setUploadError(null);
    setRedubError(null);
    setCurrentTime(0);
    setIsPlaying(false);
    setDirtyTranscript(false);
    setAskHistory([]);
    const demo = createInitialDemoJob(targetLang);
    setSourceLang('en-IN');
    setLockedTerms(demo.lockedTerms);
    setJob(demo);
  };

  const handleStartProcessing = async (e: React.FormEvent) => {
    e.preventDefault();
    setUploadError(null);
    setRedubError(null);
    if (!rightsConfirmed) {
      setUploadError('Please confirm that you own or have permission to dub this video.');
      return;
    }
    if (!selectedFile) {
      setUploadError('Choose an MP4, MOV, or WebM file first (or click "Load sample lecture" below).');
      return;
    }
    if (!health.online) {
      setUploadError('Backend is offline. Cannot process uploaded videos without the backend API; use "Load sample lecture" to preview sample data.');
      return;
    }

    setSubmitting(true);
    try {
      const created = await createBackendJob({
        file: selectedFile,
        sourceLang,
        targetLang,
        lockedTerms,
        rightsConfirmed,
        reviewBeforeVoice,
      });

      if (objectUrlRef.current) {
        URL.revokeObjectURL(objectUrlRef.current);
      }
      const objectUrl = URL.createObjectURL(selectedFile);
      objectUrlRef.current = objectUrl;

      window.sessionStorage.setItem(LAST_JOB_KEY, created.id);
      setJob({ ...created, videoUrl: objectUrl });
      setCurrentTime(0);
      setIsPlaying(false);
      setDirtyTranscript(false);
      setAskHistory([]);
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : 'Upload failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleTargetLangChange = (code: LanguageCode) => {
    if (isSampleJob && job.status === 'ready') {
      if (dirtyTranscript) {
        const ok = window.confirm(
          'You have unsaved transcript edits. Changing the target language on the sample lecture will replace your edits with sample translations. Continue?'
        );
        if (!ok) return;
        setDirtyTranscript(false);
      }
      setTargetLang(code);
      const updatedSegments = buildMockSegments(code, lockedTerms);
      setJob((prev) => ({
        ...prev,
        targetLang: code,
        segments: updatedSegments,
        coverage: computeCoverage(updatedSegments),
      }));
    } else if (!isSampleJob) {
      setTargetLang(code);
      setJob((prev) => ({ ...prev, targetLang: code }));
      if (job.segments.length > 0) setDirtyTranscript(true);
    } else {
      setTargetLang(code);
    }
  };

  const handleAddLockedTerm = () => {
    const cleaned = newTerm.trim().toLowerCase();
    if (!cleaned || lockedTerms.includes(cleaned)) return;
    const next = [...lockedTerms, cleaned];
    setLockedTerms(next);
    setNewTerm('');
    setJob((prev) => {
      const segments = prev.segments.map((seg) => ({
        ...seg,
        words: tokenizeSegmentWords(seg.sourceText, seg.start, seg.end, next),
      }));
      return { ...prev, lockedTerms: next, segments, coverage: computeCoverage(segments) };
    });
  };

  const handleRemoveLockedTerm = (term: string) => {
    const next = lockedTerms.filter((t) => t !== term);
    setLockedTerms(next);
    setJob((prev) => {
      const segments = prev.segments.map((seg) => ({
        ...seg,
        words: tokenizeSegmentWords(seg.sourceText, seg.start, seg.end, next),
      }));
      return { ...prev, lockedTerms: next, segments, coverage: computeCoverage(segments) };
    });
  };

  const handleEditSegmentText = (segId: string, field: 'sourceText' | 'translatedText', value: string) => {
    setDirtyTranscript(true);
    setJob((prev) => {
      const segments = prev.segments.map((seg) => {
        if (seg.id !== segId) return seg;
        const updated = { ...seg, [field]: value };
        if (field === 'sourceText') {
          updated.words = tokenizeSegmentWords(value, seg.start, seg.end, lockedTerms);
        }
        return updated;
      });
      return { ...prev, segments, coverage: computeCoverage(segments) };
    });
  };

  const handleRedub = async () => {
    setRedubError(null);
    if (isSampleJob) {
      setRedubbing(true);
      setDirtyTranscript(false);
      setRedubbing(false);
      setJob((prev) => ({
        ...prev,
        notice: `Sample lecture updated locally (${getLanguageByCode(prev.targetLang).name}). No live dubbing ran.`,
      }));
      return;
    }

    setRedubbing(true);
    try {
      const updated =
        job.status === 'awaiting_review'
          ? await voiceReviewedJob(job.id, job.segments, job.targetLang, lockedTerms)
          : await redubBackendJob(job.id, job.segments, job.targetLang, lockedTerms);
      setJob((prev) => ({
        ...updated,
        videoUrl: updated.videoUrl ?? prev.videoUrl,
      }));
      setDirtyTranscript(false);
    } catch (err) {
      setRedubError(err instanceof Error ? err.message : 'Re-dub failed.');
    } finally {
      setRedubbing(false);
    }
  };

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = question.trim();
    if (!q || asking) return;
    setAsking(true);
    const ans = await askVideoBackend(job.id, q, job.segments);
    setAskHistory((prev) => [ans, ...prev]);
    setQuestion('');
    setAsking(false);
  };

  const handleTapWord = (w: WordToken) => {
    setReplayWord(w);
    setIsPlaying(false);
    if (videoRef.current && job.videoUrl) {
      videoRef.current.currentTime = w.start;
    }
    setCurrentTime(w.start);
  };

  const playerColOrder = avatarPosition === 'left' ? 'lg:order-2' : 'lg:order-1';
  const avatarColOrder = avatarPosition === 'left' ? 'lg:order-1' : 'lg:order-2';

  return (
    <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      {/* Top Workspace Header & Status */}
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-white sm:text-3xl">
            Dubbing & ISL Workspace
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Upload a clip up to {maxVideoLabel} (MP4, MOV, WebM), pick languages, edit the transcript, and inspect signs.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${
              health.mockMode
                ? 'border-[#19C6D1]/35 bg-[#19C6D1]/10 text-[#8CF0F6]'
                : 'border-emerald-400/35 bg-emerald-400/10 text-emerald-200'
            }`}
          >
            <span className={`h-2 w-2 rounded-full ${health.mockMode ? 'bg-[#19C6D1]' : 'bg-emerald-400'}`} />
            {health.mockMode ? 'MOCK_MODE · No API charges' : 'Live Sarvam Pipeline'}
          </span>
          <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-slate-300">
            {health.online ? 'Backend connected' : 'Backend offline'}
          </span>
          {isSampleJob && (
            <span className="rounded-full border border-amber-400/35 bg-amber-400/10 px-3 py-1 text-xs font-medium text-amber-200">
              Sample data
            </span>
          )}
        </div>
      </div>

      {/* Accounts, Credits & Razorpay Test Checkout */}
      {health.online && (
        <AuthCreditsBar
          user={authUser}
          credits={credits}
          pricing={pricing}
          authRequired={authRequired}
          onAuthChange={(u, c) => {
            setAuthUser(u);
            setCredits(c);
          }}
          onCreditsChange={setCredits}
        />
      )}

      {/* Error banner */}
      {job.error && (
        <div role="alert" className="mb-4 flex items-start gap-2.5 rounded-xl border border-rose-400/35 bg-rose-400/10 px-4 py-3 text-xs text-rose-100">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-300" aria-hidden="true" />
          <div className="flex-1">{job.error}</div>
        </div>
      )}

      {/* Temporary storage notice */}
      {job.notice && (
        <div className="mb-6 flex items-start gap-2.5 rounded-xl border border-[#2F5BFF]/25 bg-[#2F5BFF]/10 px-4 py-3 text-xs text-slate-200">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#6E8EFF]" aria-hidden="true" />
          <div className="flex-1">
            <span>{job.notice}</span>{' '}
            <span className="text-slate-400">
              Free-tier uploads are temporary and cleared on restart—download your SRT captions when ready.
            </span>
          </div>
        </div>
      )}

      {/* Upload & Language Controls Row */}
      <form onSubmit={handleStartProcessing} className="glass-card mb-6 p-5">
        <div className="grid gap-5 lg:grid-cols-12 lg:items-center">
          {/* Drag and drop zone */}
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragActive(false);
              handleFilePick(e.dataTransfer.files?.[0] ?? null);
            }}
            onClick={() => fileInputRef.current?.click()}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                fileInputRef.current?.click();
              }
            }}
            aria-label="Upload video file (MP4, MOV, or WebM up to 2 minutes)"
            className={`flex cursor-pointer items-center gap-4 rounded-xl border border-dashed p-4 transition lg:col-span-5 ${
              dragActive
                ? 'border-[#19C6D1] bg-[#19C6D1]/10'
                : 'border-[#2F5BFF]/40 bg-[#0A0F28]/60 hover:border-[#6E8EFF]'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".mp4,.mov,.webm,video/mp4,video/quicktime,video/webm"
              className="sr-only"
              onChange={(e) => handleFilePick(e.target.files?.[0] ?? null)}
            />
            <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-[#2F5BFF]/20 text-[#7C98FF]">
              {selectedFile ? <FileVideo className="h-5 w-5" /> : <UploadCloud className="h-5 w-5" />}
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-white">
                {selectedFile ? selectedFile.name : 'Drop MP4, MOV, or WebM here'}
              </p>
              <p className="text-xs text-slate-400">
                {selectedFile
                  ? `${(selectedFile.size / (1024 * 1024)).toFixed(1)} MB selected · Click to change`
                  : `Up to ${maxVideoLabel} · Max ${health.maxUploadMb || 60} MB · File upload only`}
              </p>
            </div>
          </div>

          {/* Language selectors */}
          <div className="grid grid-cols-2 gap-3 lg:col-span-4">
            <div>
              <label htmlFor="source-lang" className="mb-1 block text-[11px] font-medium text-slate-400">
                Source language
              </label>
              <select
                id="source-lang"
                value={sourceLang}
                onChange={(e) => setSourceLang(e.target.value as LanguageCode)}
                className="w-full rounded-xl border border-white/15 bg-[#0C112B] px-3 py-2.5 text-sm text-white focus:border-[#2F5BFF]"
              >
                {SUPPORTED_LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="target-lang" className="mb-1 block text-[11px] font-medium text-slate-400">
                Target dub language
              </label>
              <select
                id="target-lang"
                value={targetLang}
                onChange={(e) => handleTargetLangChange(e.target.value as LanguageCode)}
                className="w-full rounded-xl border border-white/15 bg-[#0C112B] px-3 py-2.5 text-sm text-white focus:border-[#2F5BFF]"
              >
                {SUPPORTED_LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.nativeName} · {l.name.replace(' (India)', '')}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Submit */}
          <div className="flex flex-col gap-2 lg:col-span-3">
            <button
              type="submit"
              disabled={submitting || job.status === 'processing'}
              className="primary-btn inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60"
            >
              {submitting || job.status === 'processing' ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  {submitting ? 'Uploading…' : 'Processing…'}
                </>
              ) : (
                'Process Video'
              )}
            </button>
            <button
              type="button"
              onClick={loadSampleLecture}
              className="glass-btn rounded-xl px-4 py-1.5 text-xs font-medium text-slate-200"
            >
              Load sample lecture
            </button>
          </div>
        </div>

        {/* Rights confirmation checkbox & review toggle */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-white/10 pt-3">
          <div className="flex flex-wrap items-center gap-4">
            <label className="flex cursor-pointer items-center gap-2.5 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={rightsConfirmed}
                onChange={(e) => setRightsConfirmed(e.target.checked)}
                className="h-4 w-4 rounded border-white/25 bg-[#0C112B] accent-[#2F5BFF]"
              />
              <span>I confirm I own or have permission to dub and process this video.</span>
            </label>
            <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={reviewBeforeVoice}
                onChange={(e) => setReviewBeforeVoice(e.target.checked)}
                className="h-4 w-4 rounded border-white/25 bg-[#0C112B] accent-[#19C6D1]"
              />
              <span>Review transcript &amp; translation before voicing</span>
            </label>
          </div>
          {uploadError && (
            <p role="alert" className="inline-flex items-center gap-1.5 text-xs font-medium text-rose-300">
              <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
              {uploadError}
            </p>
          )}
        </div>
      </form>

      {/* Progress steps strip */}
      <div className="mb-6 grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6" aria-label="Pipeline progress steps">
        {job.steps.map((step) => (
          <div
            key={step.key}
            title={step.detail || step.status}
            className={`flex items-center gap-2 rounded-xl border px-3 py-2 text-xs font-medium transition ${
              step.status === 'done'
                ? 'border-[#19C6D1]/35 bg-[#19C6D1]/10 text-[#9CF2F7]'
                : step.status === 'running'
                ? 'border-[#2F5BFF]/60 bg-[#2F5BFF]/20 text-white'
                : step.status === 'skipped'
                ? 'border-amber-400/30 bg-amber-400/10 text-amber-200'
                : step.status === 'error'
                ? 'border-rose-400/40 bg-rose-400/10 text-rose-200'
                : 'border-white/10 bg-white/[0.03] text-slate-400'
            }`}
          >
            {step.status === 'done' ? (
              <CheckCircle2 className="h-4 w-4 shrink-0 text-[#19C6D1]" aria-hidden="true" />
            ) : step.status === 'running' ? (
              <Loader2 className="h-4 w-4 shrink-0 animate-spin text-[#6E8EFF]" aria-hidden="true" />
            ) : step.status === 'error' ? (
              <AlertCircle className="h-4 w-4 shrink-0 text-rose-300" aria-hidden="true" />
            ) : (
              <Circle className={`h-4 w-4 shrink-0 ${step.status === 'skipped' ? 'text-amber-300' : 'text-slate-600'}`} aria-hidden="true" />
            )}
            <div className="min-w-0 flex-1">
              <div className="truncate">{step.label}</div>
              {step.detail && (
                <div className="truncate text-[10px] font-normal opacity-80">{step.detail}</div>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Main Split Layout: Video on Left, Avatar on Right (stacked on mobile) */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Video Player Column */}
        <section
          aria-label="Video player"
          className={`glass-card flex flex-col justify-between p-4 sm:p-5 ${
            showAvatar ? `lg:col-span-8 ${playerColOrder}` : 'lg:col-span-12'
          }`}
        >
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-display text-base font-semibold text-white">{job.title}</h2>
              <p className="text-xs text-slate-400">
                {getLanguageByCode(job.sourceLang).name} → {getLanguageByCode(job.targetLang).name}
              </p>
            </div>
            {/* Audio track toggle */}
            <div className="inline-flex rounded-xl border border-white/10 bg-black/30 p-0.5 text-xs" role="group" aria-label="Audio track selection">
              <button
                type="button"
                onClick={() => setAudioTrack('dubbed')}
                className={`rounded-lg px-3 py-1 font-medium transition ${
                  audioTrack === 'dubbed' ? 'bg-[#2F5BFF] text-white' : 'text-slate-300 hover:text-white'
                }`}
              >
                Dubbed ({getLanguageByCode(job.targetLang).name.replace(' (India)', '')})
              </button>
              <button
                type="button"
                onClick={() => setAudioTrack('original')}
                className={`rounded-lg px-3 py-1 font-medium transition ${
                  audioTrack === 'original' ? 'bg-[#2F5BFF] text-white' : 'text-slate-300 hover:text-white'
                }`}
              >
                Original
              </button>
            </div>
          </div>

          {/* Player Viewport */}
          <div className="relative flex min-h-[290px] flex-col justify-between overflow-hidden rounded-xl border border-white/10 bg-gradient-to-br from-[#0D1438] via-[#080C22] to-[#130A2B] sm:min-h-[340px]">
            {dubbedAudioBlobUrl && (
              <audio
                ref={dubbedAudioRef}
                src={dubbedAudioBlobUrl}
                preload="auto"
                className="sr-only"
              />
            )}
            {job.videoUrl ? (
              <video
                ref={videoRef}
                src={job.videoUrl}
                onTimeUpdate={(e) => setCurrentTime(e.currentTarget.currentTime)}
                onLoadedMetadata={(e) => {
                  const d = e.currentTarget.duration;
                  if (Number.isFinite(d) && d > 0) {
                    setJob((prev) => ({ ...prev, duration: Math.min(d, maxVideoSeconds) }));
                  }
                }}
                onEnded={() => setIsPlaying(false)}
                className="h-full max-h-[360px] w-full bg-black object-contain"
              />
            ) : (
              <div className="flex flex-1 flex-col items-center justify-center p-6 text-center">
                <span className="mb-3 inline-flex items-center gap-1.5 rounded-full border border-[#19C6D1]/35 bg-[#19C6D1]/10 px-3 py-1 text-[11px] font-medium text-[#8CF0F6]">
                  <Volume2 className="h-3.5 w-3.5" aria-hidden="true" />
                  {audioTrack === 'dubbed'
                    ? `Simulated Dubbed Audio · ${getLanguageByCode(job.targetLang).name}`
                    : `Simulated Original Audio · ${getLanguageByCode(job.sourceLang).name}`}
                </span>
                <div className="w-full max-w-lg rounded-xl border border-white/10 bg-black/35 p-5 font-mono text-sm">
                  <p className="mb-3 text-xs text-slate-400">CS101 · Arrays, Pointers & Loops</p>
                  <div className="grid grid-cols-4 gap-2.5">
                    {[12, 24, 36, 48].map((val, idx) => {
                      const activeIdx = Math.floor(currentTime / 7.5) % 4;
                      return (
                        <div
                          key={val}
                          className={`rounded-lg border py-3 transition ${
                            idx === activeIdx
                              ? 'border-[#19C6D1] bg-[#19C6D1]/20 text-white shadow-[0_0_20px_rgba(25,198,209,0.25)]'
                              : 'border-[#2F5BFF]/30 bg-[#2F5BFF]/10 text-slate-300'
                          }`}
                        >
                          <div className="text-[10px] text-slate-400">index [{idx}]</div>
                          <div className="text-lg font-bold">{val}</div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>
            )}

            {/* Live caption bar */}
            {captionsOn && activeSegment && (
              <div className="pointer-events-none absolute inset-x-3 bottom-3 flex justify-center">
                <p className="max-w-2xl rounded-lg bg-black/75 px-4 py-2 text-center text-sm font-medium text-white shadow-lg backdrop-blur-sm">
                  {audioTrack === 'dubbed' ? activeSegment.translatedText : activeSegment.sourceText}
                </p>
              </div>
            )}
          </div>

          {/* Player Controls */}
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() => setIsPlaying((v) => !v)}
              aria-label={isPlaying ? 'Pause video' : 'Play video'}
              className="flex h-10 w-10 items-center justify-center rounded-full bg-[#2F5BFF] text-white shadow-[0_0_18px_rgba(47,91,255,0.5)] transition hover:brightness-110"
            >
              {isPlaying ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
            </button>

            <span className="font-mono text-xs text-slate-300">
              {formatTimeShort(currentTime)} / {formatTimeShort(job.duration)}
            </span>

            <input
              type="range"
              min={0}
              max={job.duration || 1}
              step={0.1}
              value={currentTime}
              onChange={(e) => seekTo(Number(e.target.value))}
              aria-label="Seek video timeline"
              className="h-1.5 flex-1 cursor-pointer accent-[#2F5BFF]"
            />

            <button
              type="button"
              onClick={() => setShowAvatar((v) => !v)}
              aria-pressed={showAvatar}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                showAvatar
                  ? 'border-[#19C6D1]/45 bg-[#19C6D1]/15 text-[#8CF0F6]'
                  : 'border-white/15 bg-white/5 text-slate-300 hover:text-white'
              }`}
            >
              <Hand className="h-3.5 w-3.5" aria-hidden="true" />
              {showAvatar ? 'Hide ISL Avatar' : 'Show ISL Avatar (Beta)'}
            </button>

            <button
              type="button"
              onClick={() => setCaptionsOn((v) => !v)}
              className={`rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                captionsOn
                  ? 'border-[#19C6D1]/45 bg-[#19C6D1]/15 text-[#8CF0F6]'
                  : 'border-white/15 bg-white/5 text-slate-400'
              }`}
            >
              CC
            </button>

            {(dubbedVideoBlobUrl || job.dubbedVideoUrl) && (
              <a
                href={dubbedVideoBlobUrl ?? job.dubbedVideoUrl}
                download={`${job.title}-${job.targetLang}.mp4`}
                className="primary-btn inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium text-white"
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                MP4
              </a>
            )}
            <button
              type="button"
              onClick={() =>
                downloadSRT(
                  job.segments,
                  `${job.title}-${job.targetLang}.srt`,
                  audioTrack === 'dubbed' ? 'translated' : 'source'
                )
              }
              className="glass-btn inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium text-white"
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              SRT
            </button>
          </div>
        </section>

        {/* ISL Avatar Column (optional, off by default) */}
        {showAvatar && (
          <div className={`lg:col-span-4 ${avatarColOrder}`}>
            <ISLAvatarPanel
              currentWord={currentWord}
              replayWord={replayWord}
              onClearReplay={() => setReplayWord(null)}
              isPlaying={isPlaying}
              coverage={job.coverage}
              size={avatarSize}
              onToggleSize={() => setAvatarSize((s) => (s === 'compact' ? 'expanded' : 'compact'))}
              position={avatarPosition}
              onTogglePosition={() => setAvatarPosition((p) => (p === 'right' ? 'left' : 'right'))}
              speed={avatarSpeed}
              onChangeSpeed={setAvatarSpeed}
            />
          </div>
        )}
      </div>

      {/* Bottom Row: Transcript + Tech-Term Lock + Ask the Video */}
      <div className="mt-6 grid gap-6 lg:grid-cols-12">
        {/* Editable Transcript */}
        <section aria-label="Editable transcript" className="glass-card p-5 lg:col-span-8">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-lg font-semibold text-white">Synced Transcript & Word Replay</h2>
              <p className="text-xs text-slate-400">
                Edit text inline and re-dub. Tap any word chip below to replay its sign in slow motion.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleRedub}
                disabled={redubbing}
                className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold transition ${
                  dirtyTranscript
                    ? 'primary-btn text-white'
                    : 'glass-btn text-slate-200'
                }`}
              >
                <RefreshCw className={`h-3.5 w-3.5 ${redubbing ? 'animate-spin' : ''}`} aria-hidden="true" />
                {redubbing
                  ? job.status === 'awaiting_review'
                    ? 'Generating Voice & Video…'
                    : 'Re-dubbing…'
                  : job.status === 'awaiting_review'
                  ? 'Generate Voice & Video'
                  : dirtyTranscript
                  ? 'Re-dub Changes'
                  : 'Re-dub'}
              </button>
            </div>
          </div>

          {redubError && (
            <p role="alert" className="mb-3 inline-flex items-center gap-1.5 text-xs font-medium text-rose-300">
              <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
              {redubError}
            </p>
          )}

          <div className="space-y-4">
            {job.segments.length === 0 ? (
              job.status === 'processing' || job.status === 'uploading' ? (
                <div className="flex items-center justify-center rounded-xl border border-white/10 py-10 text-sm text-slate-400">
                  <Loader2 className="mr-2 h-4 w-4 animate-spin text-[#6E8EFF]" />
                  Processing video on backend…
                </div>
              ) : (
                <div className="rounded-xl border border-dashed border-white/15 py-10 text-center text-sm text-slate-400">
                  <p>No transcript available for this video yet.</p>
                  <p className="mt-1 text-xs text-slate-500">
                    {job.error
                      ? job.error
                      : 'In MOCK_MODE, BolSign does not attach sample transcripts to your uploaded video. Configure SARVAM_API_KEY for live dubbing, or click "Load sample lecture".'}
                  </p>
                </div>
              )
            ) : (
              job.segments.map((seg) => {
                const isActive = activeSegment?.id === seg.id;
                return (
                  <article
                    key={seg.id}
                    className={`rounded-xl border p-4 transition ${
                      isActive
                        ? 'border-[#2F5BFF]/55 bg-[#2F5BFF]/10'
                        : 'border-white/10 bg-black/25 hover:border-white/20'
                    }`}
                  >
                    <div className="mb-2 flex items-center justify-between gap-2">
                      <button
                        type="button"
                        onClick={() => seekTo(seg.start)}
                        className="inline-flex items-center gap-1 rounded-md bg-white/10 px-2 py-0.5 font-mono text-[11px] font-medium text-[#8CF0F6] hover:bg-white/20"
                      >
                        <Clock className="h-3 w-3" aria-hidden="true" />
                        {formatTimeShort(seg.start)} – {formatTimeShort(seg.end)}
                      </button>
                      {seg.confidence && (
                        <span className="text-[11px] text-slate-400">
                          Confidence {Math.round(seg.confidence * 100)}%
                        </span>
                      )}
                    </div>

                    <div className="grid gap-3 md:grid-cols-2">
                      <div>
                        <label className="mb-1 block text-[10px] uppercase tracking-wider text-slate-500">
                          Source ({getLanguageByCode(job.sourceLang).name})
                        </label>
                        <textarea
                          rows={2}
                          value={seg.sourceText}
                          onChange={(e) => handleEditSegmentText(seg.id, 'sourceText', e.target.value)}
                          className="w-full resize-none rounded-lg border border-white/10 bg-[#080C20] px-3 py-2 text-xs leading-relaxed text-slate-100 focus:border-[#2F5BFF]"
                        />
                      </div>
                      <div>
                        <label className="mb-1 block text-[10px] uppercase tracking-wider text-slate-500">
                          Dubbed ({getLanguageByCode(job.targetLang).name})
                        </label>
                        <textarea
                          rows={2}
                          value={seg.translatedText}
                          onChange={(e) => handleEditSegmentText(seg.id, 'translatedText', e.target.value)}
                          className="w-full resize-none rounded-lg border border-white/10 bg-[#080C20] px-3 py-2 text-xs leading-relaxed text-slate-100 focus:border-[#2F5BFF]"
                        />
                      </div>
                    </div>

                    {/* Interactive word chips for tap-to-replay */}
                    <div className="mt-3 flex flex-wrap gap-1.5" aria-label="Tap a word to replay its sign">
                      {seg.words.map((w, idx) => (
                        <button
                          key={`${seg.id}-${idx}-${w.word}`}
                          type="button"
                          onClick={() => handleTapWord(w)}
                          title={`${
                            w.status === 'signed'
                              ? 'IN VOCABULARY'
                              : w.status === 'unsupported'
                              ? 'UNSUPPORTED SCRIPT'
                              : w.status.toUpperCase()
                          }${w.locked ? ' · Locked term' : ''} — tap to replay`}
                          className={`rounded-md border px-1.5 py-0.5 text-[11px] transition hover:scale-[1.03] ${
                            replayWord === w
                              ? 'border-[#19C6D1] bg-[#19C6D1]/25 text-white'
                              : w.status === 'signed'
                              ? 'border-[#19C6D1]/25 bg-[#19C6D1]/10 text-[#9CF2F7]'
                              : w.status === 'fingerspelled'
                              ? 'border-[#E0398B]/30 bg-[#E0398B]/10 text-[#FFB1D4]'
                              : w.status === 'unsupported'
                              ? 'border-amber-400/35 bg-amber-400/10 text-amber-200'
                              : 'border-white/10 bg-white/5 text-slate-400'
                          }`}
                        >
                          {w.word}
                          {w.locked && <span className="ml-1 text-[9px] text-[#B488FF]">●</span>}
                        </button>
                      ))}
                    </div>
                  </article>
                );
              })
            )}
          </div>
        </section>

        {/* Right Utility Stack: Tech-Term Lock + Ask the Video */}
        <div className="space-y-6 lg:col-span-4">
          {/* Tech-Term Lock */}
          <section aria-label="Technical term lock" className="glass-card p-5">
            <h2 className="font-display flex items-center gap-2 text-base font-semibold text-white">
              <Lock className="h-4 w-4 text-[#B488FF]" aria-hidden="true" />
              Tech-Term Lock
            </h2>
            <p className="mt-1 text-xs text-slate-400">
              Chosen words stay in English during translation and are flagged on the timeline.
            </p>

            <div className="mt-3 flex gap-2">
              <input
                type="text"
                value={newTerm}
                onChange={(e) => setNewTerm(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    handleAddLockedTerm();
                  }
                }}
                placeholder="e.g. recursion"
                aria-label="Add technical term to lock in English"
                className="flex-1 rounded-xl border border-white/15 bg-[#0A0F28] px-3 py-2 text-xs text-white placeholder:text-slate-500 focus:border-[#2F5BFF]"
              />
              <button
                type="button"
                onClick={handleAddLockedTerm}
                className="glass-btn inline-flex items-center gap-1 rounded-xl px-3 py-2 text-xs font-medium text-white"
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                Add
              </button>
            </div>

            <div className="mt-3 flex flex-wrap gap-1.5">
              {lockedTerms.map((term) => (
                <span
                  key={term}
                  className="inline-flex items-center gap-1 rounded-full border border-[#8B3DFF]/40 bg-[#8B3DFF]/15 px-2.5 py-1 text-xs font-medium text-[#DEC9FF]"
                >
                  {term}
                  <button
                    type="button"
                    onClick={() => handleRemoveLockedTerm(term)}
                    aria-label={`Remove locked term ${term}`}
                    className="rounded-full p-0.5 hover:bg-white/15"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))}
            </div>
          </section>

          {/* Ask the Video */}
          <section aria-label="Ask the Video" className="glass-card p-5">
            <h2 className="font-display flex items-center gap-2 text-base font-semibold text-white">
              <MessageSquareText className="h-4 w-4 text-[#19C6D1]" aria-hidden="true" />
              Ask the Video
            </h2>
            <p className="mt-1 text-xs text-slate-400">
              Answers strictly from the transcript, with clickable timestamps.
            </p>

            <form onSubmit={handleAsk} className="mt-3 flex gap-2">
              <input
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="What does a pointer hold?"
                aria-label="Ask a question about the video transcript"
                className="flex-1 rounded-xl border border-white/15 bg-[#0A0F28] px-3 py-2 text-xs text-white placeholder:text-slate-500 focus:border-[#2F5BFF]"
              />
              <button
                type="submit"
                disabled={asking}
                aria-label="Send question"
                className="primary-btn inline-flex items-center justify-center rounded-xl px-3 py-2 text-white disabled:opacity-60"
              >
                <Send className="h-3.5 w-3.5" />
              </button>
            </form>

            <div className="mt-3 flex flex-wrap gap-1.5">
              {['What does a pointer hold?', 'Where does index start?', 'What does the loop check?'].map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => setQuestion(q)}
                  className="rounded-lg border border-white/10 bg-white/5 px-2 py-1 text-[10px] text-slate-300 hover:border-[#2F5BFF]/50 hover:text-white"
                >
                  {q}
                </button>
              ))}
            </div>

            <div className="mt-4 max-h-64 space-y-3 overflow-y-auto pr-1">
              {askHistory.length === 0 ? (
                <p className="text-xs italic text-slate-500">
                  Ask a question above to jump right to the matching moment.
                </p>
              ) : (
                askHistory.map((item, idx) => (
                  <div
                    key={`${idx}-${item.question}`}
                    className="rounded-xl border border-white/10 bg-black/30 p-3 text-xs"
                  >
                    <p className="font-semibold text-[#A9BCFF]">{item.question}</p>
                    <p className="mt-1.5 leading-relaxed text-slate-200">{item.answer}</p>
                    {item.citations.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {item.citations.map((c) => (
                          <button
                            key={c.segmentId}
                            type="button"
                            onClick={() => seekTo(c.start)}
                            className="inline-flex items-center gap-1 rounded-md border border-[#19C6D1]/35 bg-[#19C6D1]/10 px-2 py-0.5 font-mono text-[10px] text-[#8CF0F6] hover:bg-[#19C6D1]/20"
                          >
                            <Clock className="h-3 w-3" aria-hidden="true" />
                            Jump to {formatTimeShort(c.start)}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          </section>
        </div>
      </div>
    </main>
  );
};
