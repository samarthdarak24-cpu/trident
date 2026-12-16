import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { ArrowRight, Building2, Check, Lock, ShieldCheck } from 'lucide-react';
import { api } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { Logo, Notice } from '../components/ui';

export default function Register() {
  const [form, setForm] = useState({ company: '', email: '', password: '', display_name: '' });
  const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  const [devToken, setDevToken] = useState('');
  const nav = useNavigate(); const { login } = useAuth();
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr('');
    try {
      const r = await api.register(form);
      if (r.verification_token_dev_only) setDevToken(r.verification_token_dev_only);
      await login(() => api.login(form.email, form.password));
      nav('/app');
    } catch (e) { setErr(e.message); } finally { setBusy(false); }
  };

  const verify = async () => { try { await api.verifyEmail({ token: devToken }); setDevToken(''); } catch (e) { setErr(e.message); } };

  return <div className="min-h-screen grid lg:grid-cols-2">
    <aside className="relative hidden lg:flex flex-col justify-between overflow-hidden bg-charcoal text-white p-10">
      <div aria-hidden className="absolute inset-0" style={{ background: 'radial-gradient(640px 420px at 85% -5%, rgba(229,90,49,.5), transparent 62%), radial-gradient(480px 360px at 0% 105%, rgba(45,212,191,.2), transparent 60%)' }} />
      <div className="relative flex flex-col gap-14">
        <Link to="/" className="[&_span]:text-white"><Logo /></Link>
        <div><h1 className="font-display text-[44px] leading-[48px] tracking-[-1.4px] font-semibold">Your workspace.<br /><span className="text-transparent bg-clip-text bg-gradient-to-r from-brand-coral to-[#FF9A76]">Your agents.</span> Your rules.</h1>
          <p className="text-white/60 text-lg mt-4 max-w-md">Create an isolated company workspace, connect approved services and let the agent execute governed tasks with evidence.</p></div>
        <div className="flex flex-col gap-3 max-w-md">
          {['Isolated tenant — your data never leaves your workspace', 'Role-based control: admin, employee and evaluator', 'Every sensitive action paused for a human decision'].map((t) => <p key={t} className="flex items-center gap-3 rounded-xl bg-white/[.06] border border-white/10 px-4 py-3 text-body-md text-white/80"><Check size={16} className="text-emerald-400 shrink-0" />{t}</p>)}
        </div>
      </div>
      <p className="relative text-body-sm text-white/40">The first account becomes the company administrator.</p>
    </aside>

    <main className="flex flex-col items-center justify-center px-5 py-12">
      <motion.div initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} className="w-full max-w-md flex flex-col gap-5">
        <div className="lg:hidden self-start"><Link to="/"><Logo /></Link></div>
        <div><h2 className="font-display text-[30px] font-semibold tracking-[-.8px]">Create your workspace</h2>
          <p className="text-body-md text-light-on-surface-variant mt-2">No credentials required to start. Connect integrations later.</p></div>
        <form className="flex flex-col gap-3.5" onSubmit={submit}>
          <label className="flex flex-col gap-1.5"><span className="font-label text-label-md">Company / workspace name</span><input className="input !py-3" value={form.company} onChange={set('company')} required minLength={2} placeholder="Acme Corp" /></label>
          <label className="flex flex-col gap-1.5"><span className="font-label text-label-md">Your name</span><input className="input !py-3" value={form.display_name} onChange={set('display_name')} placeholder="Alex Morgan" /></label>
          <label className="flex flex-col gap-1.5"><span className="font-label text-label-md">Work email</span><input className="input !py-3" type="email" value={form.email} onChange={set('email')} required placeholder="you@company.com" /></label>
          <label className="flex flex-col gap-1.5"><span className="font-label text-label-md">Password</span><input className="input !py-3" type="password" value={form.password} onChange={set('password')} required minLength={8} placeholder="At least 8 characters" /></label>
          {err && <Notice toneName="error">{err}</Notice>}
          <button disabled={busy} className="inline-flex justify-center items-center gap-2 px-5 py-3.5 rounded-full bg-charcoal dark:bg-dark-secondary text-white font-label hover:opacity-90 transition disabled:opacity-60 w-full"><Building2 size={16} />{busy ? 'Creating…' : 'Create workspace'}<ArrowRight size={16} /></button>
        </form>
        {devToken && <Notice toneName="info">Email delivery is disabled in this environment. <button onClick={verify} className="font-bold underline">Verify this development token</button> (or verify later via the API).</Notice>}
        <p className="text-body-sm text-light-on-surface-variant text-center flex items-center justify-center gap-1.5"><ShieldCheck size={15} className="text-success" /> Passwords are Argon2id-hashed; sessions are HttpOnly cookies.</p>
        <Link to="/login" className="text-center text-body-sm text-light-on-surface-variant hover:text-light-primary font-label">← Back to sign in</Link>
      </motion.div>
    </main>
  </div>;
}
