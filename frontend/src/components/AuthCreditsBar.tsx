import React, { useState } from 'react';
import { CreditCard, LogIn, LogOut, UserPlus, Coins, X } from 'lucide-react';
import {
  AuthUser,
  createCreditOrder,
  loginUser,
  logoutUser,
  PricingInfo,
  registerUser,
  verifyCreditPayment,
} from '../lib/api';

declare global {
  interface Window {
    Razorpay?: new (options: Record<string, unknown>) => { open: () => void };
  }
}

interface AuthCreditsBarProps {
  user: AuthUser | null;
  credits: number;
  pricing: PricingInfo | null;
  authRequired: boolean;
  onAuthChange: (user: AuthUser | null, credits: number) => void;
  onCreditsChange: (credits: number) => void;
}

function loadRazorpayScript(): Promise<boolean> {
  return new Promise((resolve) => {
    if (window.Razorpay) {
      resolve(true);
      return;
    }
    const script = document.createElement('script');
    script.src = 'https://checkout.razorpay.com/v1/checkout.js';
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

export const AuthCreditsBar: React.FC<AuthCreditsBarProps> = ({
  user,
  credits,
  pricing,
  authRequired,
  onAuthChange,
  onCreditsChange,
}) => {
  const [modalMode, setModalMode] = useState<'login' | 'register' | null>(null);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const creditsPerMin = pricing?.creditsPerMinute ?? 1;
  const freeCredits = pricing?.freeCredits ?? 3;
  const packCredits = pricing?.packCredits ?? 10;
  const packRupees = ((pricing?.packPricePaise ?? 4900) / 100).toFixed(0);

  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    setMsg(null);
    setBusy(true);
    try {
      const res =
        modalMode === 'register'
          ? await registerUser(email, password)
          : await loginUser(email, password);
      onAuthChange(res.user, res.credits);
      setModalMode(null);
      setEmail('');
      setPassword('');
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Authentication failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleLogout = async () => {
    await logoutUser();
    onAuthChange(null, 0);
  };

  const handleBuyCredits = async () => {
    setErr(null);
    setMsg(null);
    setBusy(true);
    try {
      const order = await createCreditOrder();
      if (order.mock || !order.keyId) {
        setMsg(
          `MOCK_MODE order created (${order.orderId}) for ${order.credits} credits (₹${packRupees}). Configure Razorpay test keys to open Checkout.`
        );
        return;
      }
      const loaded = await loadRazorpayScript();
      if (!loaded || !window.Razorpay) {
        throw new Error('Could not load Razorpay Checkout script.');
      }
      const rzp = new window.Razorpay({
        key: order.keyId,
        amount: order.amountPaise,
        currency: order.currency,
        name: 'BolSign',
        description: `${order.credits} dubbing credits (Test Mode)`,
        order_id: order.orderId,
        prefill: { email: user?.email ?? '' },
        handler: async (response: {
          razorpay_order_id: string;
          razorpay_payment_id: string;
          razorpay_signature: string;
        }) => {
          try {
            const verified = await verifyCreditPayment(response);
            onCreditsChange(verified.balance);
            setMsg(`Added ${order.credits} credits. Balance: ${verified.balance}.`);
          } catch (vErr) {
            setErr(vErr instanceof Error ? vErr.message : 'Payment verification failed.');
          }
        },
        theme: { color: '#2F5BFF' },
      });
      rzp.open();
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Could not start checkout.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mb-4 rounded-xl border border-white/10 bg-[#0B1026]/80 px-4 py-3 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-3">
        {user ? (
          <>
            <div className="flex flex-wrap items-center gap-3">
              <span className="font-medium text-white">{user.email}</span>
              <span className="inline-flex items-center gap-1 rounded-full border border-[#19C6D1]/35 bg-[#19C6D1]/10 px-2.5 py-0.5 font-medium text-[#8CF0F6]">
                <Coins className="h-3.5 w-3.5" aria-hidden="true" />
                {credits} credit{credits === 1 ? '' : 's'}
              </span>
              <span className="text-slate-400">
                {creditsPerMin} credit/min · rounded up
              </span>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={handleBuyCredits}
                className="primary-btn inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium text-white disabled:opacity-60"
              >
                <CreditCard className="h-3.5 w-3.5" aria-hidden="true" />
                Buy {packCredits} credits (₹{packRupees})
              </button>
              <button
                type="button"
                onClick={handleLogout}
                className="glass-btn inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-slate-200"
              >
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                Sign out
              </button>
            </div>
          </>
        ) : (
          <>
            <div className="text-slate-300">
              {authRequired
                ? `Sign in required for live dubbing. New accounts get ${freeCredits} free credits (${creditsPerMin} credit/min).`
                : `Optional account: sign up for ${freeCredits} free credits (${creditsPerMin} credit/min) and private jobs.`}
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  setErr(null);
                  setModalMode('login');
                }}
                className="glass-btn inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium text-white"
              >
                <LogIn className="h-3.5 w-3.5" aria-hidden="true" />
                Sign in
              </button>
              <button
                type="button"
                onClick={() => {
                  setErr(null);
                  setModalMode('register');
                }}
                className="primary-btn inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium text-white"
              >
                <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
                Sign up ({freeCredits} free)
              </button>
            </div>
          </>
        )}
      </div>

      {msg && <p className="mt-2 text-[#8CF0F6]">{msg}</p>}
      {err && !modalMode && <p role="alert" className="mt-2 text-rose-300">{err}</p>}

      {modalMode && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={modalMode === 'register' ? 'Create account' : 'Sign in'}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4"
        >
          <form
            onSubmit={handleAuthSubmit}
            className="glass-card w-full max-w-sm space-y-4 p-6"
          >
            <div className="flex items-center justify-between">
              <h2 className="font-display text-lg font-semibold text-white">
                {modalMode === 'register' ? 'Create BolSign account' : 'Sign in to BolSign'}
              </h2>
              <button
                type="button"
                onClick={() => setModalMode(null)}
                aria-label="Close"
                className="rounded-lg p-1 text-slate-400 hover:bg-white/10 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            {modalMode === 'register' && (
              <p className="text-xs text-[#8CF0F6]">
                New accounts receive {freeCredits} free starter credits ({creditsPerMin} credit/min).
              </p>
            )}
            <div>
              <label htmlFor="auth-email" className="mb-1 block text-xs text-slate-300">
                Email
              </label>
              <input
                id="auth-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-xl border border-white/15 bg-[#080C20] px-3 py-2 text-sm text-white"
              />
            </div>
            <div>
              <label htmlFor="auth-password" className="mb-1 block text-xs text-slate-300">
                Password {modalMode === 'register' ? '(min 8 chars)' : ''}
              </label>
              <input
                id="auth-password"
                type="password"
                required
                minLength={modalMode === 'register' ? 8 : 1}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-xl border border-white/15 bg-[#080C20] px-3 py-2 text-sm text-white"
              />
            </div>
            {err && <p role="alert" className="text-xs text-rose-300">{err}</p>}
            <button
              type="submit"
              disabled={busy}
              className="primary-btn w-full rounded-xl py-2.5 text-sm font-semibold text-white disabled:opacity-60"
            >
              {busy ? 'Please wait…' : modalMode === 'register' ? 'Create account' : 'Sign in'}
            </button>
            <button
              type="button"
              onClick={() => {
                setErr(null);
                setModalMode(modalMode === 'register' ? 'login' : 'register');
              }}
              className="w-full text-center text-xs text-slate-400 hover:text-white"
            >
              {modalMode === 'register' ? 'Already have an account? Sign in' : 'Need an account? Sign up'}
            </button>
          </form>
        </div>
      )}
    </div>
  );
};
