import React, { useEffect, useRef } from 'react';

/**
 * Flowing kinetic ribbon waves on canvas (inspired by sound turning into movement).
 * Transitions smoothly from magenta (#E0398B) -> violet (#8B3DFF) -> royal blue (#2F5BFF) -> teal (#19C6D1).
 * Respects prefers-reduced-motion.
 */
export const AuroraWaves: React.FC<{ className?: string }> = ({ className = '' }) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let animationFrame = 0;
    let width = 0;
    let height = 0;

    const resize = () => {
      const parent = canvas.parentElement;
      if (!parent) return;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = parent.clientWidth;
      height = parent.clientHeight;
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    resize();
    window.addEventListener('resize', resize);

    const drawFrame = (time: number) => {
      ctx.clearRect(0, 0, width, height);
      const t = time * 0.00028;

      const grad = ctx.createLinearGradient(0, 0, width, 0);
      grad.addColorStop(0.0, 'rgba(224, 57, 139, 0.55)');
      grad.addColorStop(0.32, 'rgba(139, 61, 255, 0.52)');
      grad.addColorStop(0.68, 'rgba(47, 91, 255, 0.55)');
      grad.addColorStop(1.0, 'rgba(25, 198, 209, 0.45)');

      const ribbonCount = 26;
      const baseMidY = height * 0.46;

      for (let r = 0; r < ribbonCount; r++) {
        const progress = r / ribbonCount;
        const opacity = 0.07 + 0.24 * Math.sin(progress * Math.PI);
        ctx.beginPath();
        ctx.strokeStyle = grad;
        ctx.globalAlpha = opacity;
        ctx.lineWidth = r % 4 === 0 ? 1.45 : 0.85;

        const amp1 = 36 + progress * 92;
        const amp2 = 22 + Math.cos(progress * Math.PI) * 58;
        const phase = progress * 2.15;

        for (let x = 0; x <= width; x += 14) {
          const nx = x / Math.max(width, 1);
          const envelope = Math.sin(nx * Math.PI) * 0.85 + 0.22;
          const y =
            baseMidY +
            Math.sin(nx * 5.2 + t * 2.2 + phase) * amp1 * envelope +
            Math.cos(nx * 9.0 - t * 1.4 + phase * 1.3) * amp2 * envelope +
            (progress - 0.5) * 140;

          if (x === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();
      }

      ctx.globalAlpha = 1;
      if (!prefersReduced) {
        animationFrame = requestAnimationFrame(drawFrame);
      }
    };

    if (prefersReduced) {
      drawFrame(1800);
    } else {
      animationFrame = requestAnimationFrame(drawFrame);
    }

    return () => {
      cancelAnimationFrame(animationFrame);
      window.removeEventListener('resize', resize);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className={`pointer-events-none absolute inset-0 h-full w-full ${className}`}
    />
  );
};
