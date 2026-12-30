import React from 'react';
import { motion } from 'framer-motion';
import { ArrowRight, Play, Sparkles } from 'lucide-react';
import { AuroraWaves } from './AuroraWaves';

interface HeroProps {
  onStartDubbing: () => void;
  onWatchDemo: () => void;
  children?: React.ReactNode;
}

export const Hero: React.FC<HeroProps> = ({ onStartDubbing, onWatchDemo, children }) => {
  return (
    <section className="relative overflow-hidden pt-16 pb-20 sm:pt-24 sm:pb-28">
      {/* Soft aurora radial backdrop */}
      <div className="aurora-glow pointer-events-none absolute inset-0" aria-hidden="true" />
      {/* Flowing sound-to-sign wave canvas */}
      <AuroraWaves className="opacity-85" />
      {/* Subtle bottom vignette into navy background */}
      <div
        className="pointer-events-none absolute inset-x-0 bottom-0 h-44 bg-gradient-to-t from-[#05060F] via-[#05060F]/80 to-transparent"
        aria-hidden="true"
      />

      <div className="relative z-10 mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-3xl text-center">
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45 }}
            className="mb-6 inline-flex items-center gap-2 rounded-full border border-[#2F5BFF]/35 bg-[#2F5BFF]/10 px-4 py-1.5 text-xs font-medium text-[#A9BCFF] backdrop-blur-md"
          >
            <Sparkles className="h-3.5 w-3.5 text-[#19C6D1]" aria-hidden="true" />
            <span>Indian Language Dubbing + Word-Level ISL Companion (Beta)</span>
          </motion.div>

          <motion.h1
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.08 }}
            className="font-display text-4xl font-bold tracking-tight text-white sm:text-6xl lg:text-[64px] lg:leading-[1.08]"
          >
            Every Video. Every Language.{' '}
            <span className="bg-gradient-to-r from-[#6E8EFF] via-[#A970FF] to-[#19C6D1] bg-clip-text text-transparent">
              Every Viewer.
            </span>
          </motion.h1>

          <motion.p
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.16 }}
            className="mx-auto mt-6 max-w-2xl text-base leading-relaxed text-slate-300 sm:text-lg"
          >
            Any lecture, in your language, whether you listen to it or watch it signed.
          </motion.p>

          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.24 }}
            className="mt-9 flex flex-col items-center justify-center gap-3.5 sm:flex-row"
          >
            <button
              type="button"
              onClick={onStartDubbing}
              className="primary-btn inline-flex w-full items-center justify-center gap-2 rounded-xl px-7 py-3.5 text-sm font-semibold text-white sm:w-auto"
            >
              Start Dubbing
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={onWatchDemo}
              className="glass-btn inline-flex w-full items-center justify-center gap-2 rounded-xl px-7 py-3.5 text-sm font-semibold text-white sm:w-auto"
            >
              <Play className="h-4 w-4 text-[#19C6D1]" aria-hidden="true" />
              Watch Demo
            </button>
          </motion.div>
        </div>

        {/* Product preview embedded cleanly below the hero CTA */}
        {children && <div className="mt-14 sm:mt-16">{children}</div>}
      </div>
    </section>
  );
};
