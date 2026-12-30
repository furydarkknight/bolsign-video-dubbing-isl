import React, { useEffect, useState } from 'react';
import { Hand, Maximize2, Minimize2, RotateCcw, Gauge, ArrowLeftRight, Info } from 'lucide-react';
import { CoverageStats, WordToken } from '../types';
import { PROGRAMMING_ISL_GLOSS_MAP } from '../data/islLexicon';

interface ISLAvatarPanelProps {
  currentWord: WordToken | null;
  replayWord: WordToken | null;
  onClearReplay: () => void;
  isPlaying: boolean;
  coverage: CoverageStats;
  size: 'compact' | 'expanded';
  onToggleSize: () => void;
  position: 'left' | 'right';
  onTogglePosition: () => void;
  speed: number;
  onChangeSpeed: (speed: number) => void;
}

export const ISLAvatarPanel: React.FC<ISLAvatarPanelProps> = ({
  currentWord,
  replayWord,
  onClearReplay,
  isPlaying,
  coverage,
  size,
  onToggleSize,
  position,
  onTogglePosition,
  speed,
  onChangeSpeed,
}) => {
  const activeWord = replayWord ?? currentWord;
  const isFingerspelling = activeWord?.status === 'fingerspelled';
  const letters = isFingerspelling ? activeWord.normalized.toUpperCase().split('') : [];

  const [letterIndex, setLetterIndex] = useState(0);
  const [pulsePhase, setPulsePhase] = useState(0);

  // Advance fingerspelling letters or gentle pose interpolation
  useEffect(() => {
    setLetterIndex(0);
    if (!activeWord) return;
    if (!isPlaying && !replayWord) return;

    const effectiveSpeed = replayWord ? Math.min(speed, 0.5) : speed;
    const intervalMs = isFingerspelling ? Math.max(240, 560 / effectiveSpeed) : Math.max(260, 480 / effectiveSpeed);

    const id = window.setInterval(() => {
      setPulsePhase((p) => (p + 1) % 4);
      if (letters.length > 0) {
        setLetterIndex((idx) => (idx + 1) % letters.length);
      }
    }, intervalMs);

    return () => window.clearInterval(id);
  }, [activeWord?.word, activeWord?.start, isPlaying, replayWord, speed, isFingerspelling, letters.length]);

  // Deterministic placeholder pose coordinates from vocabulary slot seed (NOT invented real ISL signs)
  const seed = activeWord?.normalized
    ? PROGRAMMING_ISL_GLOSS_MAP[activeWord.normalized]?.poseSeed ?? activeWord.normalized.charCodeAt(0)
    : 0;
  const animOffset = (isPlaying || replayWord) ? Math.sin(pulsePhase * 1.4) * 6 : 0;

  const leftHandX = activeWord?.status === 'skipped' ? 30 : 22 + ((seed * 7) % 24) + animOffset * 0.6;
  const leftHandY = activeWord?.status === 'skipped' ? 76 : 42 + ((seed * 11) % 28) - animOffset;
  const rightHandX = activeWord?.status === 'skipped' ? 90 : 72 + ((seed * 5) % 24) - animOffset * 0.6;
  const rightHandY = activeWord?.status === 'skipped' ? 76 : 38 + ((seed * 13) % 30) + animOffset;

  const avatarHeight = size === 'expanded' ? 'h-64' : 'h-48';

  return (
    <section
      aria-label="Indian Sign Language avatar panel"
      className="glass-card flex h-full flex-col justify-between p-4 sm:p-5"
    >
      {/* Header & Beta label */}
      <div className="space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#2F5BFF]/20 text-[#7EE8F0]">
              <Hand className="h-4 w-4" aria-hidden="true" />
            </span>
            <div>
              <h2 className="font-display text-sm font-semibold text-white">ISL Avatar Companion</h2>
              <p className="text-[11px] text-slate-400">
                {replayWord ? 'Slow word replay' : isPlaying ? 'Synced to video' : 'Paused'}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={onTogglePosition}
              className="rounded-lg border border-white/10 bg-white/5 p-1.5 text-slate-300 transition hover:bg-white/10 hover:text-white"
              title="Swap avatar left/right position"
              aria-label={`Move avatar to ${position === 'right' ? 'left' : 'right'} side`}
            >
              <ArrowLeftRight className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={onToggleSize}
              className="rounded-lg border border-white/10 bg-white/5 p-1.5 text-slate-300 transition hover:bg-white/10 hover:text-white"
              title={size === 'expanded' ? 'Compact avatar' : 'Expand avatar'}
              aria-label={size === 'expanded' ? 'Shrink avatar panel' : 'Expand avatar panel'}
            >
              {size === 'expanded' ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
            </button>
          </div>
        </div>

        <div className="rounded-lg border border-amber-400/30 bg-amber-400/10 px-2.5 py-1.5 text-[11px] leading-snug text-amber-200">
          Beta: word-level signing, not a replacement for an interpreter.
        </div>
      </div>

      {/* Avatar viewport */}
      <div className={`relative my-4 flex ${avatarHeight} flex-col items-center justify-center overflow-hidden rounded-xl border border-[#2F5BFF]/25 bg-gradient-to-b from-[#10163B] via-[#090D24] to-[#060816]`}>
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_50%_30%,rgba(47,91,255,0.22),transparent_65%)]"
        />

        {/* Placeholder SVG Articulated Upper-Body Figure */}
        <svg viewBox="0 0 120 112" className="relative z-10 h-full max-h-[168px] w-auto" role="img" aria-label={activeWord ? `Placeholder signing pose for ${activeWord.word}` : 'Avatar idle pose'}>
          <defs>
            <linearGradient id="avatarBodyGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#263474" />
              <stop offset="100%" stopColor="#12183A" />
            </linearGradient>
            <linearGradient id="avatarHeadGrad" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#7C98FF" />
              <stop offset="100%" stopColor="#19C6D1" />
            </linearGradient>
          </defs>
          {/* Head & shoulders */}
          <circle cx="60" cy="24" r="13.5" fill="url(#avatarHeadGrad)" />
          <path d="M54 27 Q60 31 66 27" fill="none" stroke="#080B1C" strokeWidth="1.8" strokeLinecap="round" />
          <path
            d="M34 52 C34 40 86 40 86 52 L90 100 L30 100 Z"
            fill="url(#avatarBodyGrad)"
            stroke="rgba(110,142,255,0.5)"
            strokeWidth="1.5"
          />
          {/* Left arm */}
          <path
            d={`M36 52 Q${(36 + leftHandX) / 2 - 8} ${(52 + leftHandY) / 2 + 12} ${leftHandX} ${leftHandY}`}
            fill="none"
            stroke="#19C6D1"
            strokeWidth="4.2"
            strokeLinecap="round"
            style={{ transition: 'd 0.25s ease' }}
          />
          {/* Right arm */}
          <path
            d={`M84 52 Q${(84 + rightHandX) / 2 + 8} ${(52 + rightHandY) / 2 + 12} ${rightHandX} ${rightHandY}`}
            fill="none"
            stroke="#B488FF"
            strokeWidth="4.2"
            strokeLinecap="round"
            style={{ transition: 'd 0.25s ease' }}
          />
          {/* Hands */}
          <circle cx={leftHandX} cy={leftHandY} r="4.8" fill="#19C6D1" />
          <circle cx={rightHandX} cy={rightHandY} r="4.8" fill="#B488FF" />
        </svg>

        {/* Status badge inside viewport */}
        <div className="relative z-10 mb-3 flex flex-wrap items-center justify-center gap-2 px-3">
          {activeWord ? (
            <>
              <span
                className={`rounded-md border px-2.5 py-0.5 font-mono text-xs font-semibold tracking-wider ${
                  activeWord.status === 'signed'
                    ? 'border-[#19C6D1]/45 bg-[#19C6D1]/15 text-[#8CF0F6]'
                    : activeWord.status === 'fingerspelled'
                    ? 'border-[#E0398B]/45 bg-[#E0398B]/15 text-[#FFA3CE]'
                    : 'border-white/20 bg-white/10 text-slate-300'
                }`}
              >
                {activeWord.status === 'signed'
                  ? `VOCAB: ${activeWord.gloss ?? activeWord.normalized.toUpperCase()}`
                  : activeWord.status === 'fingerspelled'
                  ? `SPELL: ${letters[letterIndex] ?? activeWord.normalized[0]?.toUpperCase() ?? ''}`
                  : activeWord.status === 'unsupported'
                  ? `UNSUPPORTED: ${activeWord.word}`
                  : `SKIP: ${activeWord.word}`}
              </span>
              {activeWord.locked && (
                <span className="rounded-md border border-[#8B3DFF]/45 bg-[#8B3DFF]/20 px-2 py-0.5 text-[10px] font-semibold text-[#D6BDFF]">
                  LOCKED
                </span>
              )}
            </>
          ) : (
            <span className="text-xs text-slate-400">Press play or tap any word to preview</span>
          )}
        </div>

        {/* Fingerspelling letter strip */}
        {isFingerspelling && letters.length > 0 && (
          <div className="relative z-10 mb-2 flex flex-wrap justify-center gap-1 px-2" aria-label="Fingerspelling letters">
            {letters.map((ch, idx) => (
              <span
                key={`${ch}-${idx}`}
                className={`flex h-5 w-5 items-center justify-center rounded text-[10px] font-bold transition ${
                  idx === letterIndex
                    ? 'bg-[#E0398B] text-white shadow-[0_0_10px_rgba(224,57,139,0.65)]'
                    : 'bg-white/10 text-slate-400'
                }`}
              >
                {ch}
              </span>
            ))}
          </div>
        )}

        {replayWord && (
          <button
            type="button"
            onClick={onClearReplay}
            className="absolute top-2.5 right-2.5 z-20 inline-flex items-center gap-1 rounded-md border border-white/15 bg-black/50 px-2 py-1 text-[10px] font-medium text-slate-200 hover:bg-white/10"
          >
            <RotateCcw className="h-3 w-3" aria-hidden="true" />
            Exit replay
          </button>
        )}
      </div>

      {/* Controls & Coverage Meter */}
      <div className="space-y-3.5">
        <div className="flex items-center justify-between gap-2 text-xs">
          <span className="inline-flex items-center gap-1.5 text-slate-300">
            <Gauge className="h-3.5 w-3.5 text-[#6E8EFF]" aria-hidden="true" />
            Sign speed
          </span>
          <div className="flex items-center gap-1" role="group" aria-label="Avatar signing speed">
            {[0.5, 0.75, 1, 1.25].map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => onChangeSpeed(s)}
                className={`rounded-md px-2 py-1 text-[11px] font-medium transition ${
                  speed === s
                    ? 'bg-[#2F5BFF] text-white'
                    : 'border border-white/10 bg-white/5 text-slate-300 hover:text-white'
                }`}
              >
                {s}x
              </button>
            ))}
          </div>
        </div>

        {/* Coverage meter */}
        <div className="rounded-xl border border-white/10 bg-black/25 p-3">
          <div className="mb-1.5 flex items-center justify-between text-[11px]">
            <span className="font-semibold text-slate-200">Vocabulary coverage (placeholder rig)</span>
            <span className="text-slate-400">{coverage.total} words</span>
          </div>
          <div
            className="flex h-2 w-full overflow-hidden rounded-full bg-white/10"
            role="img"
            aria-label={`${coverage.signedPct}% in vocabulary, ${coverage.fingerspelledPct}% fingerspelled, ${coverage.skippedPct}% skipped${coverage.unsupportedPct ? `, ${coverage.unsupportedPct}% unsupported script` : ''}`}
          >
            <div style={{ width: `${coverage.signedPct}%` }} className="h-full bg-[#19C6D1]" />
            <div style={{ width: `${coverage.fingerspelledPct}%` }} className="h-full bg-[#E0398B]" />
            <div style={{ width: `${coverage.skippedPct}%` }} className="h-full bg-slate-500" />
            {(coverage.unsupportedPct ?? 0) > 0 && (
              <div style={{ width: `${coverage.unsupportedPct}%` }} className="h-full bg-amber-400" />
            )}
          </div>
          <div className="mt-2 grid grid-cols-3 gap-1 text-[10px] text-slate-300">
            <span className="flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-[#19C6D1]" />
              {coverage.signedPct}% in vocab
            </span>
            <span className="flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-[#E0398B]" />
              {coverage.fingerspelledPct}% spelled
            </span>
            <span className="flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-slate-500" />
              {coverage.skippedPct}% skipped
            </span>
          </div>
          {coverage.islSupported === false && coverage.islNotice && (
            <p className="mt-2 rounded-md border border-amber-400/30 bg-amber-400/10 px-2 py-1 text-[10px] leading-snug text-amber-200">
              {coverage.islNotice}
            </p>
          )}
        </div>

        <p className="flex items-start gap-1.5 text-[10px] leading-snug text-slate-400">
          <Info className="mt-0.5 h-3 w-3 shrink-0 text-[#6E8EFF]" aria-hidden="true" />
          <span>
            Placeholder rig bound to ~100 programming gloss slots. No signs are invented; unknown words are fingerspelled until licensed SiGML assets are added.
          </span>
        </p>
      </div>
    </section>
  );
};
