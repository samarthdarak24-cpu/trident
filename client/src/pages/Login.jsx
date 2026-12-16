import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { ShieldCheck, Lock, ArrowRight, Ban, Check, Hourglass, Eye, EyeOff, FlaskConical, UserPlus } from 'lucide-react';
import { api } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { Logo, ShieldMark, Ambient } from '../components/ui';

const ROLES = [
  ['admin', 'Security Admin', 'admin@aiguard.demo', 'Configure agents, policies & tools'],
  ['analyst', 'GRC Analyst', 'analyst@aiguard.demo', 'Read-only evidence & verification'],
  ['approver', 'Human Approver', 'approver@aiguard.demo', 'Decide pending sensitive actions'],
];

export default function Login() {
  const [email, setEmail] = useState('admin@aiguard.demo'); const [pw, setPw] = useState('demo1234');
  const [err, setErr] = useState(''); const [busy, setBusy] = useState(false); const [show, setShow] = useState(false);
  const nav = useNavigate(); const { login } = useAuth();
  const go = async (fn) => { setBusy(true); setErr(''); try { await login(fn); nav('/app'); } catch (e) { setErr(e.message); } finally { setBusy(false); } };
  return (
  <div className="min-h-screen grid lg:grid-cols-2">
    {/* Brand panel */}
    <aside className="relative hidden lg:flex flex-col justify-between overflow-hidden bg-[#12100e] text-white p-10">
      <Ambient />
      <div aria-hidden className="absolute inset-0" style={{ background: 'radial-gradient(640px 420px at 85% -5%, rgba(229,90,49,.42), transparent 62%), radial-gradient(560px 460px at 4% 18%, rgba(45,212,191,.2), transparent 60%)' }} />
      <div aria-hidden className="absolute right-10 top-10 opacity-70"><ShieldMark size={92} glow /></div>
      <div aria-hidden className="drift-a absolute top-[18%] right-[8%] w-64 h-64 rounded-full bg-brand-coral/20 blur-3xl" />
      <div aria-hidden className="drift-b absolute bottom-[10%] left-[4%] w-56 h-56 rounded-full bg-[#D97706]/20 blur-3xl" />
      <div className="relative flex flex-col gap-14">
        <Link to="/" className="[&_span]:text-white"><Logo /></Link>
        <div>
          <h1 className="font-display text-[44px] leading-[48px] tracking-[-1.4px] font-semibold text-balance">Every AI action,<br />checked <span className="text-transparent bg-clip-text bg-gradient-to-r from-brand-coral to-[#FF9A76]">before it runs.</span></h1>
          <p className="text-white/60 text-lg mt-4 max-w-md">Deterministic policy at execution time. Blocked tools never execute. Sensitive actions wait for a human.</p>
        </div>
        <motion.div initial="hidden" animate="show" variants={{ show: { transition: { staggerChildren: .14, delayChildren: .25 } } }} className="flex flex-col gap-3 max-w-md">
          <motion.div variants={{ hidden: { opacity: 0, x: -18 }, show: { opacity: 1, x: 0 } }} whileHover={{ x: 5 }} className="flex items-center gap-3 rounded-xl bg-white/[.06] border border-white/10 px-4 py-3"><span className="w-8 h-8 rounded-full bg-emerald-500/20 text-emerald-400 flex items-center justify-center shrink-0"><Check size={16} /></span><p className="text-body-md text-white/80"><b className="text-white">ALLOW</b> — executes exactly once through the gateway</p></motion.div>
          <motion.div variants={{ hidden: { opacity: 0, x: -18 }, show: { opacity: 1, x: 0 } }} whileHover={{ x: 5 }} className="flex items-center gap-3 rounded-xl bg-white/[.06] border border-white/10 px-4 py-3"><span className="w-8 h-8 rounded-full bg-red-500/20 text-red-400 flex items-center justify-center shrink-0"><Ban size={16} /></span><p className="text-body-md text-white/80"><b className="text-white">DENY</b> — the protected tool is never called</p></motion.div>
          <motion.div variants={{ hidden: { opacity: 0, x: -18 }, show: { opacity: 1, x: 0 } }} whileHover={{ x: 5 }} className="flex items-center gap-3 rounded-xl bg-white/[.06] border border-white/10 px-4 py-3"><span className="w-8 h-8 rounded-full bg-amber-500/20 text-amber-300 flex items-center justify-center shrink-0"><Hourglass size={16} /></span><p className="text-body-md text-white/80"><b className="text-white">REQUIRE_APPROVAL</b> — pauses for a named human</p></motion.div>
        </motion.div>
      </div>
      <p className="relative text-body-sm text-white/40">Role is assigned by the server — never by the URL. Every API re-checks permissions.</p>
    </aside>

    {/* Form panel */}
    <main className="relative flex flex-col items-center justify-center overflow-hidden px-5 py-12">
      <div aria-hidden className="drift-a absolute -right-24 top-10 h-64 w-64 rounded-full bg-coral/10 blur-3xl" />
      <motion.div initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .5 }} className="glass relative w-full max-w-md flex flex-col gap-6 rounded-3xl p-6 shadow-2xl shadow-black/30 sm:p-8">
        <div className="lg:hidden self-start"><Link to="/"><Logo /></Link></div>
        <div>
          <h2 className="font-display text-[30px] leading-[36px] tracking-[-0.8px] font-semibold">Welcome back</h2>
          <p className="text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant mt-2">Sign in to the demo workspace. Seeded accounts use synthetic data only.</p>
        </div>
        <form className="flex flex-col gap-4" onSubmit={(e) => { e.preventDefault(); go(() => api.login(email, pw)); }}>
          <label className="flex flex-col gap-1.5"><span className="font-label text-label-md">Email</span>
            <input className="input !py-3" value={email} onChange={(e) => setEmail(e.target.value)} type="email" required autoComplete="username" /></label>
          <label className="flex flex-col gap-1.5"><span className="font-label text-label-md">Password</span>
            <span className="relative flex items-center">
              <input className="input !py-3 pr-11" value={pw} onChange={(e) => setPw(e.target.value)} type={show ? 'text' : 'password'} required autoComplete="current-password" />
              <button type="button" aria-label={show ? 'Hide password' : 'Show password'} onClick={() => setShow(!show)} className="absolute right-3 text-light-on-surface-variant hover:text-light-on-surface">{show ? <EyeOff size={18} /> : <Eye size={18} />}</button>
            </span></label>
          {err && <motion.p initial={{opacity:0}} animate={{opacity:1}} className="chip bg-light-error-container text-light-on-error-container self-start !py-2 !px-3 max-w-full whitespace-normal">{err}</motion.p>}
          <button disabled={busy} className="btn-coral w-full !py-3.5 disabled:opacity-60"><Lock size={16} />{busy ? 'Signing in…' : 'Sign in'}<ArrowRight size={16} /></button>
        </form>

        <div className="flex flex-wrap items-center justify-center gap-3 text-body-sm">
          <button disabled={busy} onClick={() => go(() => api.evaluatorLogin())} className="chip inline-flex items-center gap-1.5 hover:border-light-primary"><FlaskConical size={13} /> Enter evaluator workspace</button>
          <Link to="/register" className="chip inline-flex items-center gap-1.5 hover:border-light-primary"><UserPlus size={13} /> Register a company</Link>
          <Link to="/forgot-password" className="text-light-on-surface-variant hover:text-light-primary hover:underline">Forgot password?</Link>
        </div>

        <div className="flex items-center gap-3 text-body-sm text-light-on-surface-variant"><span className="flex-1 h-px bg-light-outline-variant" />one-click demo roles<span className="flex-1 h-px bg-light-outline-variant" /></div>
        <div className="flex flex-col gap-2.5">
          {ROLES.map(([role, label, em, desc]) => (
            <button key={role} disabled={busy} onClick={() => go(() => api.demoLogin(role))} className="group flex items-center gap-3.5 rounded-2xl border border-light-outline-variant bg-light-surface-container-lowest px-4 py-3.5 text-left transition duration-300 hover:-translate-y-0.5 hover:border-coral/60 hover:shadow-[0_18px_36px_-24px_rgba(229,87,47,.85)] disabled:opacity-60 dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest">
              <span className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#F1754C] to-[#A9541C] text-white flex items-center justify-center font-title shrink-0 shadow-lg shadow-coral/20">{label[0]}</span>
              <span className="flex-1 min-w-0"><span className="block font-label text-label-lg">{label}</span><span className="block text-body-sm text-light-on-surface-variant truncate">{desc} · <span className="font-mono text-[11px]">{em}</span></span></span>
              <ArrowRight size={17} className="text-light-on-surface-variant group-hover:text-light-primary group-hover:translate-x-0.5 transition shrink-0" />
            </button>))}
        </div>
        <p className="text-body-sm text-light-on-surface-variant flex gap-1.5 items-center justify-center text-center"><ShieldCheck size={15} className="text-success shrink-0" /> Persistent server-side session · Argon2id-hashed demo password: <span className="font-mono">demo1234</span></p>
        <Link to="/" className="text-center text-body-sm text-light-on-surface-variant hover:text-light-primary font-label">← Back to product site</Link>
      </motion.div>
    </main>
  </div>);
}
