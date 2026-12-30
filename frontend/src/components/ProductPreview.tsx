import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { Play, Pause, Volume2, Subtitles, Hand, Globe2 } from 'lucide-react';
import { getLanguageByCode } from '../data/languages';
import { LanguageCode } from '../types';
import { SAMPLE_LECTURE_SEGMENTS } from '../data/mockDemo';

const PREVIEW_LANGS: LanguageCode[] = ['hi-IN', 'ta-IN', 'bn-IN', 'te-IN', 'mr-IN'];

export const ProductPreview: React.FC<{ onOpenWorkspace: () => void }> = ({ onOpenWorkspace }) => {
  const [selectedLang, setSelectedLang] = useState<LanguageCode>('hi-IN');
  const [isPlaying, setIsPlaying] = useState(true);
  const seg = SAMPLE_LECTURE_SEGMENTS[0];
  const caption = seg.translations[selectedLang] ?? seg.sourceText;

  return (
    <motion.div
      initial={{ opacity: 0, y: 28 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.65, delay: 0.3 }}
      className="relative mx-auto max-w-5xl"
    >
      {/* Large soft royal-blue glow behind product preview */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -inset-x-6 -top-8 -bottom-10 rounded-[36px] bg-gradient-to-b from-[#2F5BFF]/30 via-[#8B3DFF]/12 to-transparent blur-3xl"
      />

      <div className="relative overflow-hidden rounded-2xl border border-[#2F5BFF]/35 bg-[#070A1A]/90 shadow-[0_32px_90px_-20px_rgba(47,91,255,0.45)] backdrop-blur-xl">
        {/* Browser chrome bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 bg-[#0A0E24]/90 px-4 py-3">
          <div className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full bg-rose-400/80" />
            <span className="h-2.5 w-2.5 rounded-full bg-amber-300/80" />
            <span className="h-2.5 w-2.5 rounded-full bg-emerald-400/80" />
            <span className="ml-3 rounded-md bg-white/5 px-3 py-0.5 text-[11px] font-medium text-slate-400">
              bolsign.local / workspace / cs101-arrays-pointers
            </span>
          </div>
          <div className="flex items-center gap-2">
            <Globe2 className="h-3.5 w-3.5 text-[#19C6D1]" aria-hidden="true" />
            <label htmlFor="preview-lang" className="sr-only">
              Preview target language
            </label>
            <select
              id="preview-lang"
              value={selectedLang}
              onChange={(e) => setSelectedLang(e.target.value as LanguageCode)}
              className="rounded-lg border border-white/15 bg-[#0E132F] px-2.5 py-1 text-xs font-medium text-slate-100 focus:border-[#2F5BFF]"
            >
              {PREVIEW_LANGS.map((code) => {
                const l = getLanguageByCode(code);
                return (
                  <option key={code} value={code}>
                    {l.nativeName} · {l.name}
                  </option>
                );
              })}
            </select>
          </div>
        </div>

        {/* Workspace preview body */}
        <div className="grid gap-4 p-4 sm:p-5 lg:grid-cols-12">
          {/* Simulated video player */}
          <div className="relative flex min-h-[260px] flex-col justify-between overflow-hidden rounded-xl border border-white/10 bg-gradient-to-br from-[#0E153A] via-[#090D24] to-[#120A2A] p-5 lg:col-span-8">
            <div className="flex items-center justify-between text-xs">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#2F5BFF]/20 px-2.5 py-1 font-medium text-[#A9BCFF]">
                <Volume2 className="h-3.5 w-3.5" aria-hidden="true" />
                Dubbed: {getLanguageByCode(selectedLang).name}
              </span>
              <span className="rounded-full bg-white/10 px-2.5 py-1 text-[11px] text-slate-300">
                00:04 / 00:31
              </span>
            </div>

            {/* Minimal lecture slide visual */}
            <div className="my-6 rounded-xl border border-white/10 bg-black/30 p-4 font-mono text-xs text-slate-200 sm:text-sm">
              <div className="mb-2 flex items-center justify-between text-[11px] text-slate-400">
                <span>Lecture Slide · Memory Layout</span>
                <span className="text-[#19C6D1]">Locked terms: array, pointer</span>
              </div>
              <div className="grid grid-cols-4 gap-2 text-center">
                {[12, 24, 36, 48].map((val, idx) => (
                  <div
                    key={val}
                    className={`rounded-lg border px-2 py-2.5 ${
                      idx === 0
                        ? 'border-[#19C6D1]/70 bg-[#19C6D1]/15 text-white'
                        : 'border-[#2F5BFF]/30 bg-[#2F5BFF]/10 text-slate-200'
                    }`}
                  >
                    <div className="text-[10px] text-slate-400">[{idx}]</div>
                    <div className="text-base font-bold">{val}</div>
                  </div>
                ))}
              </div>
            </div>

            {/* Caption overlay */}
            <div className="space-y-3">
              <div className="rounded-lg bg-black/65 px-3.5 py-2 text-center text-sm font-medium text-white backdrop-blur-sm">
                {caption}
              </div>
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={() => setIsPlaying((v) => !v)}
                  aria-label={isPlaying ? 'Pause preview indicator' : 'Play preview indicator'}
                  className="flex h-8 w-8 items-center justify-center rounded-full bg-[#2F5BFF] text-white transition hover:brightness-110"
                >
                  {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                </button>
                <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-white/10">
                  <div className="h-full w-1/3 rounded-full bg-gradient-to-r from-[#2F5BFF] via-[#8B3DFF] to-[#19C6D1]" />
                </div>
                <Subtitles className="h-4 w-4 text-slate-400" aria-hidden="true" />
              </div>
            </div>
          </div>

          {/* ISL Avatar side panel preview */}
          <div className="flex flex-col justify-between rounded-xl border border-[#8B3DFF]/30 bg-[#0B0E26]/90 p-4 lg:col-span-4">
            <div className="flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-white">
                <Hand className="h-3.5 w-3.5 text-[#19C6D1]" aria-hidden="true" />
                ISL Avatar
              </span>
              <span className="rounded-full border border-amber-400/35 bg-amber-400/10 px-2 py-0.5 text-[10px] font-medium text-amber-200">
                Beta · Placeholder
              </span>
            </div>

            <div className="my-4 flex flex-col items-center justify-center rounded-xl border border-white/10 bg-gradient-to-b from-[#13193E] to-[#080B1C] py-6">
              <svg viewBox="0 0 120 110" className="h-28 w-28" aria-hidden="true">
                <defs>
                  <linearGradient id="previewAvGrad" x1="0" y1="0" x2="1" y2="1">
                    <stop offset="0%" stopColor="#6E8EFF" />
                    <stop offset="100%" stopColor="#19C6D1" />
                  </linearGradient>
                </defs>
                <circle cx="60" cy="24" r="13" fill="url(#previewAvGrad)" opacity="0.9" />
                <path
                  d="M36 52 C36 41 84 41 84 52 L88 94 L32 94 Z"
                  fill="#1C2657"
                  stroke="#5B7CFF"
                  strokeWidth="1.5"
                />
                <path d="M38 52 L22 68 L36 58" fill="none" stroke="#19C6D1" strokeWidth="4" strokeLinecap="round" />
                <path d="M82 52 L98 42 L84 62" fill="none" stroke="#B488FF" strokeWidth="4" strokeLinecap="round" />
                <circle cx="36" cy="58" r="4" fill="#19C6D1" />
                <circle cx="98" cy="42" r="4" fill="#B488FF" />
              </svg>
              <span className="mt-2 rounded-md border border-[#19C6D1]/35 bg-[#19C6D1]/10 px-2.5 py-0.5 font-mono text-xs font-semibold tracking-wider text-[#7EE8F0]">
                ARRAY
              </span>
            </div>

            <div className="space-y-2.5">
              <div>
                <div className="mb-1 flex justify-between text-[11px] text-slate-400">
                  <span>Sign coverage</span>
                  <span className="text-slate-200">68% signed</span>
                </div>
                <div className="flex h-1.5 overflow-hidden rounded-full bg-white/10">
                  <div className="h-full w-[68%] bg-[#19C6D1]" />
                  <div className="h-full w-[14%] bg-[#E0398B]" />
                  <div className="h-full w-[18%] bg-slate-500" />
                </div>
              </div>
              <button
                type="button"
                onClick={onOpenWorkspace}
                className="glass-btn w-full rounded-lg py-2 text-xs font-semibold text-white"
              >
                Open Interactive Workspace
              </button>
            </div>
          </div>
        </div>
      </div>
    </motion.div>
  );
};
