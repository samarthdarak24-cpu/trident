import { useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { ArrowLeft, KeyRound, Lock } from 'lucide-react';
import { api } from '../lib/api';
import { Logo, Notice } from '../components/ui';

export default function ForgotPassword() {
  const [step, setStep] = useState('request');
  const [email, setEmail] = useState(''); const [token, setToken] = useState(''); const [password, setPassword] = useState('');
  const [info, setInfo] = useState(''); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);

  const request = async (e) => {
    e.preventDefault(); setBusy(true); setErr('');
    try { const r = await api.forgotPassword({ email }); setInfo(r.reset_token_dev_only || 'If the account exists, a reset token was created.'); setStep('reset'); }
    catch (e) { setErr(e.message); } finally { setBusy(false); }
  };
  const reset = async (e) => {
    e.preventDefault(); setBusy(true); setErr('');
    try { await api.resetPassword({ token, new_password: password }); setStep('done'); }
    catch (e) { setErr(e.message); } finally { setBusy(false); }
  };

  return <div className="min-h-screen flex items-center justify-center px-5 py-12">
    <motion.div initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} className="w-full max-w-md flex flex-col gap-6">
      <Link to="/login"><Logo /></Link>
      <div><h2 className="font-display text-[30px] font-semibold tracking-[-.8px]">{step === 'done' ? 'Password reset' : 'Reset your password'}</h2>
        <p className="text-body-md text-light-on-surface-variant mt-2">{step === 'request' ? 'Enter your account email to request a reset token.' : step === 'reset' ? 'Enter the token and choose a new password.' : 'You can now sign in with your new password.'}</p></div>

      {step === 'request' && <form className="flex flex-col gap-4" onSubmit={request}>
        <label className="flex flex-col gap-1.5"><span className="font-label text-label-md">Email</span><input className="input !py-3" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
        {err && <Notice toneName="error">{err}</Notice>}
        <button disabled={busy} className="inline-flex justify-center items-center gap-2 px-5 py-3.5 rounded-full bg-charcoal dark:bg-dark-secondary text-white font-label disabled:opacity-60 w-full"><KeyRound size={16} />{busy ? 'Sending…' : 'Request reset token'}</button>
      </form>}

      {step === 'reset' && <form className="flex flex-col gap-4" onSubmit={reset}>
        <Notice toneName="info">Email delivery is disabled in this environment. Development token: <span className="font-mono break-all">{info}</span></Notice>
        <label className="flex flex-col gap-1.5"><span className="font-label text-label-md">Reset token</span><input className="input !py-3 font-mono text-[12px]" value={token} onChange={(e) => setToken(e.target.value)} required /></label>
        <label className="flex flex-col gap-1.5"><span className="font-label text-label-md">New password</span><input className="input !py-3" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} /></label>
        {err && <Notice toneName="error">{err}</Notice>}
        <button disabled={busy} className="inline-flex justify-center items-center gap-2 px-5 py-3.5 rounded-full bg-charcoal dark:bg-dark-secondary text-white font-label disabled:opacity-60 w-full"><Lock size={16} />{busy ? 'Resetting…' : 'Reset password'}</button>
      </form>}

      {step === 'done' && <Notice toneName="success">Password reset. Active sessions were revoked.</Notice>}
      <Link to="/login" className="text-center text-body-sm text-light-on-surface-variant hover:text-light-primary font-label inline-flex items-center justify-center gap-1"><ArrowLeft size={14} /> Back to sign in</Link>
    </motion.div>
  </div>;
}
