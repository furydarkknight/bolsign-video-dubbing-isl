import React from 'react';
import { ArrowRight, Github } from 'lucide-react';

interface FooterProps {
  onStartDubbing: () => void;
}

export const Footer: React.FC<FooterProps> = ({ onStartDubbing }) => {
  return (
    <footer id="about" className="relative overflow-hidden border-t border-white/10 pt-20">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 bottom-0 h-72 bg-gradient-to-t from-[#2F5BFF]/20 via-[#8B3DFF]/10 to-transparent"
      />

      <div className="relative z-10 mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        {/* Final CTA */}
        <div className="mx-auto max-w-2xl pb-16 text-center">
          <h2 className="font-display text-3xl font-bold tracking-tight text-white sm:text-4xl">
            Make your next lecture reachable for everyone.
          </h2>
          <p className="mt-4 text-sm leading-relaxed text-slate-300 sm:text-base">
            Try the complete dubbing, captioning, and ISL workspace immediately with built-in sample data—no API key required.
          </p>
          <div className="mt-7 flex flex-wrap items-center justify-center gap-3">
            <button
              type="button"
              onClick={onStartDubbing}
              className="primary-btn inline-flex items-center gap-2 rounded-xl px-7 py-3.5 text-sm font-semibold text-white"
            >
              Start Dubbing
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </button>
            <a
              href="https://github.com/furydarkknight/bolsign-video-dubbing-isl"
              target="_blank"
              rel="noreferrer"
              className="glass-btn inline-flex items-center gap-2 rounded-xl px-6 py-3.5 text-sm font-medium text-slate-200"
            >
              <Github className="h-4 w-4" aria-hidden="true" />
              View Source on GitHub
            </a>
          </div>
        </div>

        {/* Footer links */}
        <div className="flex flex-col items-center justify-between gap-4 border-t border-white/10 py-6 text-xs text-slate-400 sm:flex-row">
          <p>
            BolSign — Open-source accessibility project. Beta word-level ISL companion, not a replacement for an interpreter.
          </p>
          <div className="flex items-center gap-5">
            <a href="#features" className="hover:text-white">Features</a>
            <a href="#how-it-works" className="hover:text-white">How It Works</a>
            <a href="#accessibility" className="hover:text-white">Accessibility</a>
          </div>
        </div>

        {/* Large faded wordmark */}
        <div aria-hidden="true" className="pointer-events-none select-none overflow-hidden pt-4 text-center">
          <span className="font-display block bg-gradient-to-b from-white/18 to-white/0 bg-clip-text text-[18vw] font-extrabold leading-[0.82] tracking-[-0.04em] text-transparent sm:text-[150px] lg:text-[210px]">
            BOLSIGN
          </span>
        </div>
      </div>
    </footer>
  );
};
