import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Settings as SettingsIcon, Sun, Moon, ShieldCheck, Users, Server, Database, Activity,
  Lock, LogOut, CheckCircle2, XCircle, KeyRound, Mail, Building2, Clock3, UserCog,
  Palette, Bell, ArrowRight, AlertTriangle, Fingerprint, RefreshCw, Smartphone,
} from 'lucide-react';
import { api, fmtDate } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import {
  Page, Loading, ErrorBox, PageHeader, Panel, Notice, Switch, DetailRow, CopyButton,
  Modal, Field, ROLE_LABEL, ROLE_CHIP, useLoad, fadeUp,
} from '../components/ui';

const CAP_LABELS = [
  ['admin', 'Administration', 'Configure agents, tools, policies and users.'],
  ['approve', 'Approvals', 'Approve or reject sensitive pending actions.'],
  ['analyst', 'Investigation', 'Read-only investigation and evidence access.'],
  ['runTests', 'Security test lab', 'Execute deterministic test scenarios.'],
  ['exportEvidence', 'Evidence export', 'Download audit and report bundles.'],
  ['manageUsers', 'User management', 'Create users and change roles.'],
];
const ROLE_CAPS = { admin: ['admin', 'approve', 'runTests', 'exportEvidence', 'manageUsers'], analyst: ['analyst', 'runTests', 'exportEvidence'], approver: ['approve'] };
const ROLE_BLURB = {
  admin: 'You are the workspace owner in this demo. Changes are immediate and audited.',
  analyst: 'You investigate and prove. Configuration and execution stay outside your role.',
  approver: 'You are the human control point. You see exact arguments and decide once.',
};
const THEMES = [
  ['light', 'Light', 'Off-white surfaces, coral accents', Sun],
  ['dark', 'Dark', 'Charcoal surfaces, warm highlights', Moon],
];

export default function Settings() {
  const { user, caps, dark, setDark, logout, refresh } = useAuth();
  const nav = useNavigate();
  const isAdmin = ['admin', 'company_admin', 'platform_admin'].includes(user?.role);
  const { data, err, loading, reload } = useLoad(() => Promise.all([
    api.health(),
    isAdmin ? api.users() : Promise.resolve(null),
  ]).then(([health, users]) => ({ health, users })), [isAdmin]);
  const [msg, setMsg] = useState(null);
  const [editOpen, setEditOpen] = useState(false);
  const [pForm, setPForm] = useState({ display_name: '', current_password: '', new_password: '', confirm: '' });
  const [pBusy, setPBusy] = useState(false);
  const [pErr, setPErr] = useState('');

  const openEdit = () => {
    setPForm({ display_name: user?.display_name || '', current_password: '', new_password: '', confirm: '' });
    setPErr('');
    setEditOpen(true);
  };

  const saveProfile = async () => {
    setPErr('');
    const wantsPassword = !!(pForm.current_password || pForm.new_password || pForm.confirm);
    if (!pForm.display_name.trim()) { setPErr('Display name is required.'); return; }
    if (wantsPassword) {
      if (!pForm.current_password || !pForm.new_password) { setPErr('Enter both the current and the new password.'); return; }
      if (pForm.new_password.length < 8) { setPErr('The new password must be at least 8 characters.'); return; }
      if (pForm.new_password !== pForm.confirm) { setPErr('The new password and its confirmation do not match.'); return; }
    }
    setPBusy(true);
    try {
      if (pForm.display_name.trim() !== user?.display_name) await api.updateProfile({ display_name: pForm.display_name.trim() });
      if (wantsPassword) await api.changePassword({ current_password: pForm.current_password, new_password: pForm.new_password });
      await refresh();
      setEditOpen(false);
      setMsg({ type: 'success', text: wantsPassword ? 'Profile and password updated. Both changes are in the audit chain.' : 'Profile updated. The change is in the audit chain.' });
    } catch (e) { setPErr(e.message); } finally { setPBusy(false); }
  };

  const signOut = async () => {
    setMsg(null);
    await logout();
    nav('/login');
  };

  return (<Page>
    <PageHeader icon={SettingsIcon} title="Settings" toneName="amber"
      subtitle="Your session, the scope of your role, appearance and the live state of the demo backend. Nothing here is cosmetic: role changes and session state are enforced by the server."
      chips={[
        <span key="role" className={`chip ${ROLE_CHIP[user?.role] || ''}`}><ShieldCheck size={12} />{ROLE_LABEL[user?.role] || user?.role}</span>,
        <span key="org" className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Building2 size={12} />org-1 · demo</span>,
        <span key="session" className="chip bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]"><Lock size={12} />HttpOnly session</span>,
      ]} />

    {msg && <Notice toneName={msg.type} onClose={() => setMsg(null)}>{msg.text}</Notice>}

    <div className="grid items-start gap-4 lg:grid-cols-12">
      <motion.section {...fadeUp} transition={{ delay: 0.04 }} className="card flex flex-col gap-4 p-5 lg:col-span-7">
        <div className="flex flex-wrap items-start gap-4">
          <span className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-[#F1754C] to-[#B93713] font-display text-2xl font-semibold text-white shadow-lg shadow-[#C4421B]/25">{(user?.display_name || '?')[0]}</span>
          <div className="min-w-0">
            <h2 className="font-display text-[22px] font-semibold tracking-[-.3px]">{user?.display_name}</h2>
            <p className="flex items-center gap-1.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Mail size={13} />{user?.email}</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              <span className={`chip ${ROLE_CHIP[user?.role] || ''}`}>{ROLE_LABEL[user?.role] || user?.role}</span>
              <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Building2 size={11} />org-1</span>
              <span className="chip bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]"><CheckCircle2 size={11} />active</span>
            </div>
          </div>
          <span className="ml-auto chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">demo workspace</span>
        </div>

        <p className="rounded-xl bg-light-surface-container-low px-3.5 py-3 text-body-sm text-light-on-surface-variant dark:bg-dark-surface-container-low dark:text-dark-on-surface-variant"><ShieldCheck size={14} className="mr-1.5 inline text-light-primary" />{ROLE_BLURB[user?.role]}</p>

        <div>
          <DetailRow label="User ID" mono>{user?.id}</DetailRow>
          <DetailRow label="Email" >{user?.email}</DetailRow>
          <DetailRow label="Created">{fmtDate(user?.created_at)}</DetailRow>
          <DetailRow label="Last sign-in">{user?.last_login_at ? fmtDate(user.last_login_at) : 'this session'}</DetailRow>
          <DetailRow label="Session cookie">HttpOnly · SameSite=Lax · 8-hour JWT</DetailRow>
        </div>

        <div className="flex flex-wrap gap-2 border-t border-light-outline-variant pt-4 dark:border-dark-outline-variant">
          <button onClick={signOut} className="btn-ghost"><LogOut size={15} />Sign out</button>
          <button onClick={openEdit} className="btn-ghost ml-auto"><UserCog size={15} />Edit profile & password</button>
        </div>
      </motion.section>

      <motion.section {...fadeUp} transition={{ delay: 0.07 }} className="card flex flex-col gap-3 p-5 lg:col-span-5">
        <h2 className="flex items-center gap-2 font-title text-title-md"><UserCog size={16} className="text-light-primary" />Capabilities from the server</h2>
        <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Returned by <span className="font-mono text-[11px]">GET /auth/me</span>. These booleans drive the UI, but every route re-checks the role independently.</p>
        <div className="flex flex-col gap-1.5">
          {CAP_LABELS.map(([key, label, desc]) => {
            const on = !!caps?.[key];
            return <div key={key} className={`flex items-start gap-2.5 rounded-xl border p-2.5 ${on ? 'border-[#BBF7D0] bg-[#F0FDF4] dark:border-[#14532D] dark:bg-[#0B2214]' : 'border-light-outline-variant bg-light-surface-container-low dark:border-dark-outline-variant dark:bg-dark-surface-container-low'}`}>
              {on ? <CheckCircle2 size={15} className="mt-0.5 shrink-0 text-[#15803D] dark:text-[#86EFAC]" /> : <XCircle size={15} className="mt-0.5 shrink-0 text-light-on-surface-variant/60 dark:text-dark-on-surface-variant/60" />}
              <div className="min-w-0"><p className={`font-label text-label-md ${on ? '' : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'}`}>{label}</p><p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{desc}</p></div>
              <span className={`ml-auto chip !px-2 !py-0.5 ${on ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant'}`}>{on ? 'granted' : 'denied'}</span>
            </div>;
          })}
        </div>
      </motion.section>
    </div>

    <div className="grid items-start gap-4 lg:grid-cols-12">
      <motion.section {...fadeUp} transition={{ delay: 0.1 }} className="card flex flex-col gap-4 p-5 lg:col-span-5">
        <div>
          <h2 className="flex items-center gap-2 font-title text-title-md"><Palette size={16} className="text-[#9A5B10] dark:text-[#FCD34D]" />Appearance</h2>
          <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">The choice is stored in this browser only. It never affects permissions or server state.</p>
        </div>
        <div className="grid gap-2 sm:grid-cols-2">
          {THEMES.map(([key, label, desc, Icon]) => {
            const active = key === 'dark' ? dark : !dark;
            return <button key={key} onClick={() => setDark(key === 'dark')} aria-pressed={active}
              className={`rounded-xl border-2 p-3 text-left transition hover:-translate-y-0.5 ${active ? 'border-light-primary bg-[#FFF6F2] dark:bg-[#241410]' : 'border-light-outline-variant hover:border-light-primary/40 dark:border-dark-outline-variant'}`}>
              <span className={`flex h-9 w-9 items-center justify-center rounded-xl ${key === 'dark' ? 'bg-charcoal text-white dark:bg-dark-secondary' : 'bg-[#FEF3C7] text-[#B45309]'}`}><Icon size={17} /></span>
              <p className="mt-2 font-label text-label-lg">{label}{active && <span className="ml-1.5 chip bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]">active</span>}</p>
              <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{desc}</p>
            </button>;
          })}
        </div>
        <div className="flex items-center justify-between gap-3 rounded-xl bg-light-surface-container-low p-3 dark:bg-dark-surface-container-low">
          <div className="flex items-center gap-2"><Moon size={16} className="text-light-on-surface-variant dark:text-dark-on-surface-variant" /><div><p className="font-label text-label-md">Dark mode</p><p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Toggle instantly with the switch.</p></div></div>
          <Switch checked={dark} onChange={setDark} label="Dark mode" />
        </div>
        <div className="flex flex-wrap gap-2">
          <span className="chip bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]">#C4421B coral</span>
          <span className="chip bg-charcoal text-white">#18181B charcoal</span>
          <span className="chip bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]">#0F766E tertiary</span>
          <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">off-white surface</span>
        </div>
        <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Bell size={12} className="mr-1 inline" />In-app notifications are live for pending approvals. Email/SMS delivery is not implemented.</p>
      </motion.section>

      <motion.section {...fadeUp} transition={{ delay: 0.13 }} className="card flex flex-col gap-4 p-5 lg:col-span-7">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div><h2 className="flex items-center gap-2 font-title text-title-md"><Server size={16} className="text-[#0F766E] dark:text-[#77D1FF]" />Live system health</h2><p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Actual checks from the running backend — no invented uptime.</p></div>
          <button onClick={reload} className="inline-flex items-center gap-1 rounded-full border border-light-outline-variant px-3 py-1.5 text-label-sm font-label transition hover:border-light-primary hover:text-light-primary dark:border-dark-outline-variant"><RefreshCw size={13} />Re-check</button>
        </div>
        {loading && !data && <Loading text="Checking the backend…" />}
        {err && <ErrorBox e={err} title="We couldn't check the system health" onRetry={reload} />}
        {data?.health && <div className="flex flex-col gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className={`chip ${data.health.status === 'ok' ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]'}`}><span className={`h-1.5 w-1.5 rounded-full ${data.health.status === 'ok' ? 'animate-pulse bg-emerald-500' : 'bg-amber-500'}`} />{data.health.status === 'ok' ? 'Operational' : 'Degraded'}</span>
            <span className="chip bg-light-surface-container font-mono text-[10px] text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{data.health.service}</span>
            <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{data.health.mode}</span>
            <span className="ml-auto text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">checked {fmtDate(data.health.time)}</span>
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            {Object.entries(data.health.checks || {}).map(([k, v]) => (
              <div key={k} className="flex items-center gap-2 rounded-lg border border-light-outline-variant px-3 py-2 dark:border-dark-outline-variant">
                <span className={`h-2 w-2 rounded-full ${v === 'healthy' || v === 'ready' ? 'bg-emerald-500' : v === 'synthetic' ? 'bg-gold' : 'bg-amber-500'}`} />
                <span className="font-label text-label-md capitalize">{k.replaceAll('_', ' ')}</span>
                <span className="ml-auto font-mono text-[10px] uppercase text-light-on-surface-variant dark:text-dark-on-surface-variant">{v}</span>
              </div>
            ))}
          </div>
          <div className="grid grid-cols-3 gap-2 sm:grid-cols-6">
            {Object.entries(data.health.counts || {}).map(([k, v]) => <div key={k} className="rounded-lg bg-light-surface-container-low px-2 py-2 text-center dark:bg-dark-surface-container-low"><p className="font-display text-lg font-semibold tabular-nums">{v}</p><p className="text-[9px] uppercase tracking-wide text-light-on-surface-variant dark:text-dark-on-surface-variant">{k.replace(/[A-Z]/g, (m) => ' ' + m.toLowerCase())}</p></div>)}
          </div>
          <div className="flex flex-wrap gap-2">
            {Object.entries(data.health.tools || {}).map(([tool, n]) => <span key={tool} className="chip bg-light-surface-container font-mono text-[10px] text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{tool} · {n}</span>)}
          </div>
          <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Database size={12} className="mr-1 inline" />Persistence: <span className="font-mono">{data.health.mode || 'database'}</span>. The policy probe deliberately sends an unknown tool and expects a fail-closed DENY.</p>
        </div>}
      </motion.section>
    </div>

    <div className="grid items-start gap-4 lg:grid-cols-12">
      <motion.section {...fadeUp} transition={{ delay: 0.16 }} className="card flex flex-col gap-3 p-5 lg:col-span-7">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div><h2 className="flex items-center gap-2 font-title text-title-md"><Users size={16} className="text-light-primary" />Workspace users</h2><p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{isAdmin ? 'Admin view of the directory. Manage roles on the Users page.' : 'Only an Admin can list the directory. Your own scope is shown above.'}</p></div>
          {isAdmin && <Link to="/app/users" className="inline-flex items-center gap-1 text-label-sm font-label text-light-primary hover:underline">Manage users <ArrowRight size={13} /></Link>}
        </div>
        {isAdmin ? (
          <div className="flex flex-col gap-1.5">
            {(data?.users || []).map((u) => (
              <div key={u.id} className="flex items-center gap-2.5 rounded-xl bg-light-surface-container-low px-3 py-2.5 dark:bg-dark-surface-container-low">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-charcoal font-title text-[12px] text-white dark:bg-dark-secondary dark:text-dark-on-secondary">{(u.display_name || '?')[0]}</span>
                <div className="min-w-0 flex-1"><p className="truncate font-label text-label-md">{u.display_name}{u.id === user.id && <span className="ml-1 chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">you</span>}</p><p className="truncate font-mono text-[10.5px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{u.email}</p></div>
                <span className={`chip ${ROLE_CHIP[u.role] || ''}`}>{ROLE_LABEL[u.role] || u.role}</span>
                <span className={`chip ${u.is_active !== false ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant'}`}>{u.is_active !== false ? 'active' : 'disabled'}</span>
              </div>
            ))}
            {!data?.users?.length && <p className="py-3 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Directory unavailable right now.</p>}
          </div>
        ) : (
          <div className="flex items-center gap-3 rounded-xl bg-light-surface-container-low p-3.5 dark:bg-dark-surface-container-low">
            <Lock size={17} className="shrink-0 text-light-on-surface-variant dark:text-dark-on-surface-variant" />
            <div><p className="font-label text-label-md">{ROLE_LABEL[user?.role]} scope</p><p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Capabilities granted for this role: {(ROLE_CAPS[user?.role] || []).map((k) => CAP_LABELS.find(([id]) => id === k)?.[1]).filter(Boolean).join(' · ') || 'read-only'}.</p></div>
          </div>
        )}
        <div className="flex flex-wrap gap-1.5">
          {(ROLE_CAPS[user?.role] || []).map((key) => <span key={key} className="chip bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]"><CheckCircle2 size={11} />{CAP_LABELS.find(([id]) => id === key)?.[1] || key}</span>)}
        </div>
      </motion.section>

      <motion.section {...fadeUp} transition={{ delay: 0.19 }} className="card flex flex-col gap-3 p-5 lg:col-span-5">
        <h2 className="flex items-center gap-2 font-title text-title-md"><KeyRound size={16} className="text-[#A16207] dark:text-[#FCD34D]" />Demo accounts</h2>
        <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Seeded users for this workspace. The password is bcrypt-hashed at rest and never returned by the API.</p>
        <div className="flex flex-col gap-1.5">
          {[['admin@aiguard.demo', 'Security Admin'], ['analyst@aiguard.demo', 'GRC Analyst'], ['approver@aiguard.demo', 'Human Approver']].map(([email, role]) => (
            <div key={email} className="flex items-center gap-2 rounded-xl border border-light-outline-variant px-3 py-2 dark:border-dark-outline-variant">
              <Mail size={13} className="shrink-0 text-light-on-surface-variant dark:text-dark-on-surface-variant" />
              <span className="min-w-0 flex-1 truncate font-mono text-[11px]">{email}</span>
              <span className="chip bg-light-surface-container text-label-sm text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{role}</span>
            </div>
          ))}
        </div>
        <div className="flex items-center gap-2 rounded-xl bg-[#FFFBEB] px-3 py-2.5 text-body-sm text-[#92400E] dark:bg-[#2A2008] dark:text-[#FDE047]"><span className="font-mono text-[11.5px]">demo1234</span><span className="ml-auto text-label-sm opacity-80">shared demo password</span></div>
        <Notice toneName="warning"><AlertTriangle size={13} className="mr-1 inline" />Demo login is disabled in production unless ALLOW_DEMO_LOGIN=true. Treat these accounts as public knowledge.</Notice>
        <div className="border-t border-light-outline-variant pt-3 dark:border-dark-outline-variant">
          <p className="flex items-center gap-1.5 text-label-md font-label"><Smartphone size={13} />Device & session</p>
          <p className="mt-1 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">One HttpOnly JWT session, valid for 8 hours. Signing out clears it and writes an audit event. Multi-device management is not implemented.</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <button onClick={signOut} className="btn-ghost !py-2 !text-label-sm"><LogOut size={13} />Sign out now</button>
            <Link to="/login" className="btn-ghost !py-2 !text-label-sm"><UserCog size={13} />Switch demo role</Link>
          </div>
        </div>
      </motion.section>
    </div>

    <motion.div {...fadeUp} transition={{ delay: 0.22 }} className="card flex flex-col items-start justify-between gap-3 p-4 sm:flex-row sm:items-center">
      <p className="flex items-center gap-2 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Fingerprint size={15} className="shrink-0 text-light-primary" />Every setting change that matters (role, policy, tool, agent) is a server action with an audit event. Theme is the only local preference on this page.</p>
      <Link to="/app/audit" className="inline-flex shrink-0 items-center gap-1 text-label-md font-label text-light-primary hover:underline">See the audit trail <ArrowRight size={14} /></Link>
    </motion.div>

    <Modal open={editOpen} onClose={() => { if (!pBusy) setEditOpen(false); }} title="Profile & password"
      subtitle="Both changes are written to the audit chain. Passwords are bcrypt-hashed and never returned by the API."
      footer={<>
        <button onClick={() => setEditOpen(false)} disabled={pBusy} className="btn-ghost">Cancel</button>
        <button onClick={saveProfile} disabled={pBusy} className="btn-dark">{pBusy ? <><RefreshCw size={15} className="animate-spin" />Saving…</> : 'Save changes'}</button>
      </>}>
      <div className="flex flex-col gap-4">
        {pErr && <Notice toneName="error" onClose={() => setPErr('')}>{pErr}</Notice>}
        <Field label="Display name" hint="Shown in the console and in approval reviews.">
          <input className="input" value={pForm.display_name} maxLength={80} onChange={(e) => setPForm({ ...pForm, display_name: e.target.value })} />
        </Field>
        <div className="rounded-xl border border-light-outline-variant p-3.5 dark:border-dark-outline-variant">
          <p className="font-label text-label-md">Change password <span className="font-normal text-light-on-surface-variant dark:text-dark-on-surface-variant">(optional)</span></p>
          <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Leave all three fields blank to keep the current password. Minimum 8 characters.</p>
          <div className="mt-3 flex flex-col gap-3">
            <Field label="Current password">
              <input type="password" autoComplete="current-password" className="input" value={pForm.current_password} onChange={(e) => setPForm({ ...pForm, current_password: e.target.value })} />
            </Field>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="New password">
                <input type="password" autoComplete="new-password" className="input" value={pForm.new_password} onChange={(e) => setPForm({ ...pForm, new_password: e.target.value })} />
              </Field>
              <Field label="Confirm new password">
                <input type="password" autoComplete="new-password" className="input" value={pForm.confirm} onChange={(e) => setPForm({ ...pForm, confirm: e.target.value })} />
              </Field>
            </div>
          </div>
        </div>
        <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><AlertTriangle size={12} className="mr-1 inline" />The seeded accounts share the public password demo1234. Changing it here only affects this local demo workspace.</p>
      </div>
    </Modal>
  </Page>);
}
