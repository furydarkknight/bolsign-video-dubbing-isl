import React from 'react';
import { motion } from 'framer-motion';
import { AlertTriangle, CheckCircle2, ShieldCheck, Ear, Languages, BookOpen } from 'lucide-react';

export const AccessibilitySection: React.FC = () => {
  return (
    <section id="accessibility" className="relative py-20 sm:py-28">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#19C6D1]">
            Accessibility & Honesty
          </p>
          <h2 className="font-display mt-3 text-3xl font-bold tracking-tight text-white sm:text-4xl">
            Who BolSign helps—and its current limits
          </h2>
          <p className="mt-4 text-sm leading-relaxed text-slate-400 sm:text-base">
            We are transparent about what automated signing can and cannot do today.
          </p>
        </div>

        <div className="mt-14 grid gap-6 lg:grid-cols-2">
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.45 }}
            className="glass-card p-7"
          >
            <h3 className="font-display flex items-center gap-2.5 text-xl font-semibold text-white">
              <CheckCircle2 className="h-5 w-5 text-[#19C6D1]" aria-hidden="true" />
              Who it is built for
            </h3>
            <ul className="mt-5 space-y-4 text-sm text-slate-300">
              <li className="flex gap-3">
                <Ear className="mt-0.5 h-4 w-4 shrink-0 text-[#6E8EFF]" aria-hidden="true" />
                <span>
                  <strong className="text-white">Deaf & hard-of-hearing learners:</strong> synced captions, editable transcripts, and a word-level ISL companion beside the video.
                </span>
              </li>
              <li className="flex gap-3">
                <Languages className="mt-0.5 h-4 w-4 shrink-0 text-[#B488FF]" aria-hidden="true" />
                <span>
                  <strong className="text-white">Regional-language students:</strong> hear technical lectures in Hindi, Tamil, Bengali, Telugu, Marathi, and 6 more Indian languages while keeping key coding terms in English.
                </span>
              </li>
              <li className="flex gap-3">
                <BookOpen className="mt-0.5 h-4 w-4 shrink-0 text-[#FF78B7]" aria-hidden="true" />
                <span>
                  <strong className="text-white">Educators & content creators:</strong> upload short clips you own, fix transcript errors, download SRT captions, and verify technical accuracy.
                </span>
              </li>
            </ul>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 18 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.45, delay: 0.08 }}
            className="glass-card border-amber-400/25 p-7"
          >
            <h3 className="font-display flex items-center gap-2.5 text-xl font-semibold text-white">
              <AlertTriangle className="h-5 w-5 text-amber-300" aria-hidden="true" />
              Current limits of automated signing
            </h3>
            <ul className="mt-5 space-y-3.5 text-sm leading-relaxed text-slate-300">
              <li>
                <strong className="text-amber-200">Beta word-level signing:</strong> ISL grammar differs significantly from English. This avatar is not a replacement for a certified human ISL interpreter.
              </li>
              <li>
                <strong className="text-white">Placeholder sign assets:</strong> BolSign never invents signs. Right now it maps ~100 basic programming vocabulary slots to placeholder gestures and fingerspells unknown words. Licensed SiGML files are required for production signing.
              </li>
              <li>
                <strong className="text-white">Licensing note (CWASA / SiGML):</strong> UEA’s CWASA release is CC BY-SA for academic/unmodified hosted use; commercial standalone deployment requires permission from <span className="font-mono text-xs text-slate-200">cmp_virtualsigning@uea.ac.uk</span>.
              </li>
              <li className="flex items-start gap-2 pt-1 text-slate-400">
                <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#19C6D1]" aria-hidden="true" />
                <span>
                  Upload only videos you own or have permission to dub. Temporary demo files are deleted automatically on restart.
                </span>
              </li>
            </ul>
          </motion.div>
        </div>
      </div>
    </section>
  );
};
