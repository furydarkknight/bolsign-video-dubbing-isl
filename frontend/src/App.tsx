import React, { useEffect, useState } from 'react';
import { Navbar } from './components/Navbar';
import { Hero } from './components/Hero';
import { ProductPreview } from './components/ProductPreview';
import { LanguageStrip } from './components/LanguageStrip';
import { HowItWorks } from './components/HowItWorks';
import { FeaturesBento } from './components/FeaturesBento';
import { AccessibilitySection } from './components/AccessibilitySection';
import { Footer } from './components/Footer';
import { Workspace } from './components/Workspace';
import { BackendHealth, fetchHealth } from './lib/api';

const DEFAULT_HEALTH: BackendHealth = {
  status: 'loading',
  mockMode: true,
  ffmpegAvailable: false,
  sarvamConfigured: false,
  dailyApiRemaining: 0,
  maxUploadMb: 60,
  maxVideoSeconds: 120,
  online: false,
};

export function App() {
  const [view, setView] = useState<'landing' | 'workspace'>('landing');
  const [health, setHealth] = useState<BackendHealth>(DEFAULT_HEALTH);

  useEffect(() => {
    fetchHealth().then(setHealth);
  }, []);

  const openWorkspace = () => {
    setView('workspace');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const goHome = () => {
    setView('landing');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <div className="min-h-screen bg-[#05060F] text-[#F2F4FF]">
      <Navbar
        onStartDubbing={openWorkspace}
        onGoHome={goHome}
        inWorkspace={view === 'workspace'}
      />

      {view === 'landing' ? (
        <>
          <Hero onStartDubbing={openWorkspace} onWatchDemo={openWorkspace}>
            <ProductPreview onOpenWorkspace={openWorkspace} />
          </Hero>
          <LanguageStrip />
          <HowItWorks />
          <FeaturesBento />
          <AccessibilitySection />
          <Footer onStartDubbing={openWorkspace} />
        </>
      ) : (
        <Workspace health={health} initialDemo />
      )}
    </div>
  );
}

export default App;
