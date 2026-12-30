import React from 'react';
import { motion } from 'framer-motion';
import {
  AudioLines,
  Captions,
  FilePenLine,
  Hand,
  Gauge,
  Repeat,
  Lock,
  MessageSquareText,
} from 'lucide-react';

export const FeaturesBento: React.FC = () => {
  const cards = [
    {
      title: 'Original & Dubbed Audio Toggle',
      description:
        'Switch instantly between the speaker’s original audio and the localized Indian-language dub while keeping playback position.',
      icon: AudioLines,
      span: 'md:col-span-2',
      accent: 'from-[#2F5BFF]/20 to-transparent',
      iconColor: 'text-[#6E8EFF]',
    },
    {
      title: 'Synced Captions & SRT Export',
      description:
        'Time-aligned captions update live as the video plays. Download clean .srt files in either source or target language.',
      icon: Captions,
      span: 'md:col-span-1',
      accent: 'from-[#19C6D1]/20 to-transparent',
      iconColor: 'text-[#19C6D1]',
    },
    {
      title: 'Editable Transcript + Re-dub',
      description:
        'Correct names, formulas, or mistranscribed words inline and re-run dubbing without re-uploading your file.',
      icon: FilePenLine,
      span: 'md:col-span-1',
      accent: 'from-[#8B3DFF]/20 to-transparent',
      iconColor: 'text-[#B488FF]',
    },
    {
      title: 'ISL Avatar Synced to Video Time',
      description:
        'Play, pause, seek, resize, reposition, or slow down the signing panel. Designed to connect to licensed SiGML assets.',
      icon: Hand,
      span: 'md:col-span-2',
      accent: 'from-[#E0398B]/18 to-transparent',
      iconColor: 'text-[#FF78B7]',
    },
    {
      title: 'Sign Coverage Meter',
      description:
        'See transparently how many words are signed from the vocabulary, fingerspelled letter by letter, or skipped as stop-words.',
      icon: Gauge,
      span: 'md:col-span-1',
      accent: 'from-[#19C6D1]/18 to-transparent',
      iconColor: 'text-[#19C6D1]',
    },
    {
      title: 'Tap-to-Replay Any Word',
      description:
        'Click any word in the transcript to replay its sign (or fingerspelling) in slow motion inside the avatar panel.',
      icon: Repeat,
      span: 'md:col-span-1',
      accent: 'from-[#2F5BFF]/18 to-transparent',
      iconColor: 'text-[#6E8EFF]',
    },
    {
      title: 'Tech-Term Lock',
      description:
        'Keep essential English terms like array, pointer, loop, and function untouched during translation so lessons stay accurate.',
      icon: Lock,
      span: 'md:col-span-1',
      accent: 'from-[#8B3DFF]/18 to-transparent',
      iconColor: 'text-[#B488FF]',
    },
    {
      title: 'Ask the Video',
      description:
        'Ask questions answered strictly from the transcript—with clickable timestamps that jump straight to the matching moment.',
      icon: MessageSquareText,
      span: 'md:col-span-3',
      accent: 'from-[#2F5BFF]/16 via-[#8B3DFF]/10 to-[#19C6D1]/12',
      iconColor: 'text-[#7EE8F0]',
    },
  ];

  return (
    <section id="features" className="relative py-20 sm:py-28">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#6E8EFF]">
            The Platform
          </p>
          <h2 className="font-display mt-3 text-3xl font-bold tracking-tight text-white sm:text-4xl">
            Built for clarity, control, and accessibility
          </h2>
          <p className="mt-4 text-sm leading-relaxed text-slate-400 sm:text-base">
            File upload only—no external video scraping. Every feature works end to end in MOCK_MODE so you can test freely.
          </p>
        </div>

        <div className="mt-14 grid gap-4 md:grid-cols-3">
          {cards.map((card, i) => {
            const Icon = card.icon;
            return (
              <motion.article
                key={card.title}
                initial={{ opacity: 0, y: 18 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.2 }}
                transition={{ duration: 0.45, delay: i * 0.04 }}
                className={`glass-card relative overflow-hidden p-6 hover:-translate-y-0.5 ${card.span}`}
              >
                <div
                  aria-hidden="true"
                  className={`pointer-events-none absolute inset-x-0 top-0 h-28 bg-gradient-to-b ${card.accent}`}
                />
                <div className="relative">
                  <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-white/10 bg-white/5">
                    <Icon className={`h-5 w-5 ${card.iconColor}`} aria-hidden="true" />
                  </span>
                  <h3 className="font-display mt-4 text-lg font-semibold text-white">{card.title}</h3>
                  <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-400">{card.description}</p>
                </div>
              </motion.article>
            );
          })}
        </div>
      </div>
    </section>
  );
};
