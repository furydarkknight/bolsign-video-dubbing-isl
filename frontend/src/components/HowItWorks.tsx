import React from 'react';
import { motion } from 'framer-motion';
import { UploadCloud, Languages, FileEdit, Hand } from 'lucide-react';

const STEPS = [
  {
    number: '01',
    icon: UploadCloud,
    title: 'Upload',
    description: 'Drop an MP4, MOV, or WebM lecture up to 2 minutes long and confirm you have rights to use it.',
    accent: 'text-[#6E8EFF]',
    bg: 'bg-[#2F5BFF]/15 border-[#2F5BFF]/30',
  },
  {
    number: '02',
    icon: Languages,
    title: 'Choose language',
    description: 'Pick your source and target language across 11 Indian languages and lock technical terms in English.',
    accent: 'text-[#B488FF]',
    bg: 'bg-[#8B3DFF]/15 border-[#8B3DFF]/30',
  },
  {
    number: '03',
    icon: FileEdit,
    title: 'Review transcript',
    description: 'Fix any recognition mistakes directly in the synced transcript, export SRT captions, and re-dub.',
    accent: 'text-[#19C6D1]',
    bg: 'bg-[#19C6D1]/15 border-[#19C6D1]/30',
  },
  {
    number: '04',
    icon: Hand,
    title: 'Watch with signs',
    description: 'Toggle between original and dubbed audio beside the synced ISL avatar, coverage meter, and word replay.',
    accent: 'text-[#FF78B7]',
    bg: 'bg-[#E0398B]/15 border-[#E0398B]/30',
  },
];

export const HowItWorks: React.FC = () => {
  return (
    <section id="how-it-works" className="relative py-20 sm:py-28">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#6E8EFF]">
            How It Works
          </p>
          <h2 className="font-display mt-3 text-3xl font-bold tracking-tight text-white sm:text-4xl">
            From lecture clip to accessible dub in four steps
          </h2>
          <p className="mt-4 text-sm leading-relaxed text-slate-400 sm:text-base">
            Every stage is behind a clean, swappable provider interface with built-in caching and a free MOCK_MODE.
          </p>
        </div>

        <div className="mt-14 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((step, i) => {
            const Icon = step.icon;
            return (
              <motion.article
                key={step.number}
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.25 }}
                transition={{ duration: 0.45, delay: i * 0.08 }}
                className="glass-card relative p-6 hover:-translate-y-1"
              >
                <div className="flex items-center justify-between">
                  <span className={`flex h-11 w-11 items-center justify-center rounded-xl border ${step.bg}`}>
                    <Icon className={`h-5 w-5 ${step.accent}`} aria-hidden="true" />
                  </span>
                  <span className="font-display text-sm font-semibold text-slate-500">{step.number}</span>
                </div>
                <h3 className="font-display mt-5 text-lg font-semibold text-white">{step.title}</h3>
                <p className="mt-2.5 text-sm leading-relaxed text-slate-400">{step.description}</p>
              </motion.article>
            );
          })}
        </div>
      </div>
    </section>
  );
};
