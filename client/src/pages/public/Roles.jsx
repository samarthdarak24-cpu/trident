import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ArrowRight, ShieldCheck, Check, X, Lock, Play, Users, Crown, Eye, UserCheck,
  Ban, Scale, KeyRound, Server, CheckCircle2, ArrowUpRight,
} from 'lucide-react';
import { PublicHero } from '../../components/PublicLayout';

const M = { initial: { opacity: 0, y: 22 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true, margin: '-40px' }, transition: { duration: 0.55, ease: [0.22, 1, 0.36, 1] } };
const ROLES = [
  {
    name: 'Security Admin', tag: 'Configure the boundary', icon: Crown,
    cls: 'bg-charcoal text-white', tagCls: 'bg-white/10 text-white/80',
    can: ['Register and disable agents', 'Register tools & assign grants', 'Create, toggle, test & roll back policies', 'Execute gateway requests', 'Run the security test lab', 'Manage users and roles'],
    cant: ['Bypass the deterministic evaluator', 'Demote or deactivate their own account'],
    email: 'admin@aiguard.demo',
  },
  {
    name: 'GRC Analyst', tag: 'Investigate & prove', icon: Eye,
    cls: 'border border-light-outline-variant bg-light-surface-container-lowest dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest', tagCls: 'bg-[#DDF4FB] text-[#006385] dark:bg-[#0B2F3B] dark:text-[#77D1FF]',
    can: ['Search and filter every decision', 'Dry-run requests against the evaluator', 'Run the security test lab', 'Verify the audit chain', 'Export scoped evidence & reports'],
    cant: ['Execute a new gateway action', 'Approve or reject pending actions', 'Change policies, agents or users'],
    email: 'analyst@aiguard.demo',
  },
  {
    name: 'Human Approver', tag: 'Decide the sensitive ones', icon: UserCheck,
    cls: 'border border-light-outline-variant bg-light-surface-container-lowest dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest', tagCls: 'bg-[#F1EBFF] text-[#6D28D9] dark:bg-[#24183D] dark:text-[#C4B5FD]',
    can: ['Review exact requested arguments', 'See argument hash, risk and expiry', 'Approve once or reject with a reason', 'See the execution outcome', 'Read audit evidence & reports'],
    cant: ['Change the requested action', 'Replay a consumed approval', 'Configure the gateway'],
    email: 'approver@aiguard.demo',
  },
];
const MATRIX = [
  ['Inspect decisions & audit', true, true, true],
  ['Dry-run evaluation', true, true, false],
  ['Execute through gateway', true, false, false],
  ['Approve / reject', true, false, true],
  ['Run security test lab', true, true, false],
  ['Verify & export evidence', true, true, false],
  ['Edit policies / agents / tools', true, false, false],
  ['Manage users & roles', true, false, false],
];

export default function Roles() {
  return (<>
    <PublicHero eyebrow="Roles & access" icon={Lock}
      title={<>Three roles. <span className="text-light-primary dark:text-dark-primary">Enforced on the server.</span></>}
      lead="The interface adapts to your role, but the UI is never the boundary. Every protected API route re-reads your identity and role from a signed session and rejects anything outside it.">
      <Link to="/login" className="btn-dark"><Play size={16} />Try each role<ArrowRight size={16} /></Link>
      <Link to="/how-it-works" className="btn-ghost">See the decision path</Link>
    </PublicHero>

    <section className="mx-auto w-full max-w-[1280px] px-5 py-16 lg:px-8">
      <div className="grid gap-5 md:grid-cols-3">
        {ROLES.map((r, i) => (
          <motion.article key={r.name} {...M} transition={{ ...M.transition, delay: i * 0.08 }} className={`flex flex-col gap-4 rounded-2xl p-6 ${r.cls} ${i === 0 ? 'shadow-xl' : ''}`}>
            <div className="flex items-start justify-between gap-2">
              <span className={`flex h-11 w-11 items-center justify-center rounded-2xl ${i === 0 ? 'bg-light-primary text-white' : 'bg-light-surface-container text-light-primary dark:bg-dark-surface-container dark:text-dark-primary'}`}><r.icon size={20} /></span>
              <span className={`chip ${r.tagCls}`}>{r.tag}</span>
            </div>
            <div><h2 className="font-title text-title-lg">{r.name}</h2><p className={`mt-0.5 font-mono text-[11px] ${i === 0 ? 'text-white/40' : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'}`}>{r.email}</p></div>
            <ul className="flex flex-col gap-2">
              {r.can.map((c) => <li key={c} className="flex items-start gap-2 text-body-sm"><Check size={15} className={`mt-0.5 shrink-0 ${i === 0 ? 'text-brand-coral' : 'text-[#15803D] dark:text-[#86EFAC]'}`} />{c}</li>)}
            </ul>
            <ul className={`mt-auto flex flex-col gap-2 border-t pt-3 ${i === 0 ? 'border-white/10' : 'border-light-outline-variant dark:border-dark-outline-variant'}`}>
              {r.cant.map((c) => <li key={c} className={`flex items-start gap-2 text-body-sm ${i === 0 ? 'text-white/50' : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'}`}><X size={14} className="mt-0.5 shrink-0 text-light-error dark:text-dark-error" />{c}</li>)}
            </ul>
            <Link to="/login" className={`inline-flex items-center justify-center gap-1.5 rounded-full px-4 py-2.5 font-label text-label-md transition ${i === 0 ? 'bg-light-primary text-white hover:bg-brand-coral' : 'bg-light-secondary-container text-light-on-secondary-container hover:bg-light-surface-container-high dark:bg-dark-secondary-container dark:text-dark-on-secondary-container'}`}>Open as {r.name.split(' ').pop()} <ArrowRight size={14} /></Link>
          </motion.article>
        ))}
      </div>
    </section>

    <section className="border-y border-light-outline-variant bg-light-surface-container-lowest dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest">
      <div className="mx-auto grid w-full max-w-[1280px] gap-8 px-5 py-16 lg:grid-cols-12 lg:px-8">
        <motion.div {...M} className="lg:col-span-4">
          <span className="chip bg-[#DDF4FB] text-[#006385] dark:bg-[#0B2F3B] dark:text-[#77D1FF]"><Scale size={13} />Capability matrix</span>
          <h2 className="mt-4 font-display text-[30px] font-semibold leading-[36px] tracking-[-.8px]">What the API accepts.</h2>
          <p className="mt-3 text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">This is not a visual preference table. Each row corresponds to middleware on the server; a denied call returns 403 even if the browser is manipulated.</p>
          <div className="mt-5 flex items-start gap-2 rounded-xl border border-light-outline-variant bg-light-surface p-3 dark:border-dark-outline-variant dark:bg-dark-surface">
            <KeyRound size={16} className="mt-0.5 shrink-0 text-light-primary" />
            <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Sessions are signed JWTs in an HttpOnly cookie. The role is read from the user record on every authenticated request.</p>
          </div>
        </motion.div>
        <motion.div {...M} transition={{ ...M.transition, delay: 0.08 }} className="overflow-x-auto rounded-2xl border border-light-outline-variant bg-light-surface lg:col-span-8 dark:border-dark-outline-variant dark:bg-dark-surface">
          <table className="w-full min-w-[560px] text-left">
            <thead className="bg-light-surface-container-low dark:bg-dark-surface-container-low">
              <tr><th className="lbl">Capability</th><th className="lbl text-center">Admin</th><th className="lbl text-center">Analyst</th><th className="lbl text-center">Approver</th></tr>
            </thead>
            <tbody className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
              {MATRIX.map(([cap, a, an, ap]) => (
                <tr key={cap} className="hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low">
                  <td className="cell text-body-sm">{cap}</td>
                  {[a, an, ap].map((ok, i) => <td key={i} className="cell text-center">{ok ? <CheckCircle2 size={17} className="mx-auto text-[#15803D] dark:text-[#86EFAC]" /> : <Ban size={16} className="mx-auto text-light-on-surface-variant/40 dark:text-dark-on-surface-variant/40" />}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="border-t border-light-outline-variant px-4 py-3 text-label-sm text-light-on-surface-variant dark:border-dark-outline-variant dark:text-dark-on-surface-variant">Demo login is disabled in production unless ALLOW_DEMO_LOGIN=true. Seeded passwords are for the demo only.</p>
        </motion.div>
      </div>
    </section>

    <section className="mx-auto w-full max-w-[1280px] px-5 py-16 lg:px-8">
      <div className="grid gap-4 md:grid-cols-3">
        {[
          ['URL is not a role', 'Typing /app/users as an Analyst renders an access-denied screen — and the API still returns 403. Both boundaries are intentional.', Lock, 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]'],
          ['Sessions are server-read', 'The browser never supplies its own role. A signed HttpOnly cookie identifies the user; the server loads the current role from the store.', KeyRound, 'bg-[#DDF4FB] text-[#006385] dark:bg-[#0B2F3B] dark:text-[#77D1FF]'],
          ['Every decision is audited', 'Role changes, disabled accounts, exports and approvals append events to the same hash chain as gateway decisions.', ShieldCheck, 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]'],
        ].map(([title, desc, Icon, tone], i) => (
          <motion.article key={title} {...M} transition={{ ...M.transition, delay: i * 0.06 }} className="rounded-2xl border border-light-outline-variant p-5 dark:border-dark-outline-variant">
            <span className={`flex h-10 w-10 items-center justify-center rounded-xl ${tone}`}><Icon size={18} /></span>
            <h3 className="mt-3 font-title text-title-md">{title}</h3>
            <p className="mt-1.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{desc}</p>
          </motion.article>
        ))}
      </div>
    </section>

    <section className="mx-auto w-full max-w-[1280px] px-5 pb-20 lg:px-8">
      <motion.div {...M} className="flex flex-col items-center gap-4 rounded-[2rem] bg-charcoal px-6 py-12 text-center text-white">
        <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-white/10"><Users size={26} className="text-brand-coral" /></span>
        <h2 className="max-w-xl text-balance font-display text-[30px] font-semibold leading-[36px] tracking-[-.8px]">Sign in as any role. Watch the boundary hold.</h2>
        <p className="max-w-lg text-white/60">One-click demo accounts for each role. The server checks the role, not the click.</p>
        <div className="flex flex-wrap justify-center gap-2.5">
          <Link to="/login" className="inline-flex items-center gap-2 rounded-full bg-light-primary px-6 py-3 font-label text-label-md text-white transition hover:bg-brand-coral"><Play size={16} />Open demo login<ArrowRight size={16} /></Link>
          <Link to="/pricing" className="inline-flex items-center gap-2 rounded-full border border-white/25 px-6 py-3 font-label text-label-md text-white transition hover:bg-white/10">Deployment options</Link>
        </div>
        <span className="text-label-sm text-white/35">Password for each seeded account: demo1234</span>
      </motion.div>
    </section>
  </>);
}
