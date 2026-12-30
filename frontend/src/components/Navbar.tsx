import React, { useState } from 'react';
import { ArrowRight, Menu, X, Waves } from 'lucide-react';

interface NavbarProps {
  onStartDubbing: () => void;
  onGoHome: () => void;
  inWorkspace: boolean;
}

export const Navbar: React.FC<NavbarProps> = ({ onStartDubbing, onGoHome, inWorkspace }) => {
  const [mobileOpen, setMobileOpen] = useState(false);

  const navLinks = [
    { label: 'Features', href: '#features' },
    { label: 'How It Works', href: '#how-it-works' },
    { label: 'Accessibility', href: '#accessibility' },
    { label: 'About', href: '#about' },
  ];

  const handleNavClick = (href: string) => {
    setMobileOpen(false);
    if (inWorkspace) {
      onGoHome();
      setTimeout(() => {
        document.querySelector(href)?.scrollIntoView({ behavior: 'smooth' });
      }, 120);
    }
  };

  return (
    <header className="sticky top-0 z-50 border-b border-white/10 bg-[#05060F]/75 backdrop-blur-xl">
      <nav
        aria-label="Primary navigation"
        className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8"
      >
        <button
          type="button"
          onClick={onGoHome}
          className="group flex items-center gap-2.5 text-left focus-visible:outline-none"
          aria-label="BolSign home"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#2F5BFF] via-[#8B3DFF] to-[#19C6D1] shadow-[0_0_20px_rgba(47,91,255,0.45)] transition-transform group-hover:scale-105">
            <Waves className="h-5 w-5 text-white" aria-hidden="true" />
          </span>
          <span className="font-display text-lg font-bold tracking-tight text-white">
            Bol<span className="text-[#6E8EFF]">Sign</span>
          </span>
        </button>

        <div className="hidden items-center gap-8 md:flex">
          {navLinks.map((link) => (
            <a
              key={link.href}
              href={link.href}
              onClick={(e) => {
                if (inWorkspace) {
                  e.preventDefault();
                  handleNavClick(link.href);
                }
              }}
              className="text-sm font-medium text-slate-300 transition-colors hover:text-white"
            >
              {link.label}
            </a>
          ))}
        </div>

        <div className="hidden items-center gap-3 md:flex">
          {inWorkspace ? (
            <button
              type="button"
              onClick={onGoHome}
              className="glass-btn rounded-xl px-4 py-2 text-sm font-medium text-slate-200"
            >
              Back to Home
            </button>
          ) : (
            <button
              type="button"
              onClick={onStartDubbing}
              className="primary-btn inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold text-white"
            >
              Start Dubbing
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </button>
          )}
        </div>

        <button
          type="button"
          className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-white/10 text-slate-200 md:hidden"
          onClick={() => setMobileOpen((v) => !v)}
          aria-expanded={mobileOpen}
          aria-label="Toggle navigation menu"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </nav>

      {mobileOpen && (
        <div className="border-t border-white/10 bg-[#070918]/95 px-4 py-4 md:hidden">
          <div className="flex flex-col gap-3">
            {navLinks.map((link) => (
              <a
                key={link.href}
                href={link.href}
                onClick={(e) => {
                  if (inWorkspace) e.preventDefault();
                  handleNavClick(link.href);
                }}
                className="rounded-lg px-3 py-2 text-sm font-medium text-slate-200 hover:bg-white/5"
              >
                {link.label}
              </a>
            ))}
            <button
              type="button"
              onClick={() => {
                setMobileOpen(false);
                if (inWorkspace) onGoHome();
                else onStartDubbing();
              }}
              className="primary-btn mt-1 inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold text-white"
            >
              {inWorkspace ? 'Back to Home' : 'Start Dubbing'}
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      )}
    </header>
  );
};
