import React from 'react';
import { SUPPORTED_LANGUAGES } from '../data/languages';

export const LanguageStrip: React.FC = () => {
  return (
    <section
      aria-label="Supported languages"
      className="border-y border-white/10 bg-[#070917]/60 py-8"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <p className="mb-5 text-center text-xs font-semibold uppercase tracking-[0.2em] text-slate-400">
          Designed for 11 Indian languages + Indian Sign Language (Beta)
        </p>
        <div className="flex flex-wrap items-center justify-center gap-2.5 sm:gap-3">
          {SUPPORTED_LANGUAGES.map((lang) => (
            <div
              key={lang.code}
              className="inline-flex items-center gap-2 rounded-full border border-[#2F5BFF]/20 bg-[#0E132B]/70 px-3.5 py-1.5 text-xs text-slate-200 transition-colors hover:border-[#2F5BFF]/50"
            >
              <span className="font-medium text-white">{lang.nativeName}</span>
              <span className="text-slate-400">{lang.name.replace(' (India)', '')}</span>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
};
