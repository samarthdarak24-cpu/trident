import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ArrowRight, ShieldCheck, Check, X, Minus, Play, Server, Building2, DollarSign,
  Lock, AlertTriangle, Database, KeyRound, Fingerprint, Users, FlaskConical,
  ScrollText, HardDrive, Landmark, CircleHelp, Scale, Terminal,
} from 'lucide-react';
import { PublicHero } from '../../components/PublicLayout';

const M = { initial: { opacity: 0, y: 22 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true, margin: '-40px' }, transition: { duration: 0.55, ease: [0.22, 1, 0.36, 1] } };

const PLANS = [
  {
    name: 'Demo Workspace',
    kicker: 'This hackathon build',
    price: '$0',
    cadence: 'local demo · no card',
    icon: DollarSign,
    tone: 'bg-gradient-to-br from-[#F1754C] to-[#B93713] text-white',
    border: 'border-light-primary/30 dark:border-dark-primary/40',
    badge: 'Available now',
    badgeCls: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
    blurb: 'The complete console you can run on your machine, with synthetic agents, tools and audit history. This is the only option that exists today.',
    features: [
      ['All three roles with server-enforced RBAC', true],
      ['Gateway execute + deterministic dry-run', true],
      ['Approval centre with expiry and single use', true],
      ['Security test lab with persisted runs', true],
      ['Hash-chained audit, verify and JSON/CSV export', true],
      ['JSON file store — single process only', true],
      ['Hosted service, SLA or support', false],
    ],
    cta: { label: 'Open the demo', to: '/login', style: 'btn-dark' },
    note: 'No payment system exists in this build. “$0” describes the demo, not a commercial plan.',
  },
  {
    name: 'Self-hosted',
    kicker: 'Bring your own infrastructure',
    price: 'Contact',
    cadence: 'scoped per deployment',
    icon: Server,
    tone: 'bg-gradient-to-br from-[#38BDF8] to-[#075985] text-white',
    border: 'border-light-outline-variant dark:border-dark-outline-variant',
    badge: 'Not for sale yet',
    badgeCls: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
    blurb: 'Run AIGuard inside your own network with your secrets, database and review process. Requires the production hardening listed on the Platform page first.',
    features: [
      ['Source-based deployment on your infrastructure', true],
      ['Bring your own PostgreSQL and secret manager', true],
      ['Custom tool adapters behind the gateway', true],
      ['External anchoring of the audit chain head', false],
      ['Full JSON Schema argument validation', false],
      ['SSO, SCIM and multi-organisation isolation', false],
      ['Independent security review completed', false],
    ],
    cta: { label: 'See the production gap', to: '/platform', style: 'btn-ghost' },
    note: 'There is no purchase flow, contract or support agreement in this demo.',
  },
  {
    name: 'Enterprise & regulated',
    kicker: 'Design-partner scope',
    price: 'Contact',
    cadence: 'roadmap · not implemented',
    icon: Building2,
    tone: 'bg-gradient-to-br from-[#A78BFA] to-[#5B21B6] text-white',
    border: 'border-light-outline-variant dark:border-dark-outline-variant',
    badge: 'Roadmap',
    badgeCls: 'bg-[#F1EBFF] text-[#6D28D9] dark:bg-[#24183D] dark:text-[#C4B5FD]',
    blurb: 'The controls a regulated buyer would expect — identity federation, tenant isolation, retention policy and externally verifiable evidence. None of it is built yet.',
    features: [
      ['SAML / OIDC single sign-on', false],
      ['SCIM provisioning and group mapping', false],
      ['Multi-tenant isolation and custom roles', false],
      ['Retention, legal hold and data residency', false],
      ['Externally anchored, third-party-verifiable chain', false],
      ['High availability and load-tested throughput', false],
      ['Independent penetration test and report', false],
    ],
    cta: { label: 'Read the honest scope', to: '/how-it-works', style: 'btn-ghost' },
    note: 'Listed to make the gap explicit. Nothing in this column is claimable today.',
  },
];

const MATRIX = [
  ['Gateway enforcement (ALLOW / DENY / REQUIRE_APPROVAL)', 'yes', 'needs work', 'needs work'],
  ['Server-enforced roles (Admin / Analyst / Approver)', 'yes', 'yes', 'roadmap'],
  ['Argument-bound, expiring, single-use approvals', 'yes', 'yes', 'roadmap'],
  ['Hash-chained audit + verify endpoint', 'yes', 'needs anchoring', 'needs anchoring'],
  ['JSON / CSV evidence export', 'yes', 'yes', 'roadmap'],
  ['Persisted security test runs', 'yes', 'yes', 'roadmap'],
  ['PostgreSQL with migrations', 'no', 'planned', 'planned'],
  ['SSO / SCIM / multi-tenant', 'no', 'no', 'roadmap'],
  ['Independent security review', 'no', 'no', 'roadmap'],
];

const cell = (v) => {
  if (v === 'yes') return <span className="inline-flex items-center gap-1 text-label-sm font-label text-[#15803D] dark:text-[#86EFAC]"><Check size={14} />Included</span>;
  if (v === 'no') return <span className="inline-flex items-center gap-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><X size={13} className="text-light-error dark:text-dark-error" />Not built</span>;
  if (v === 'roadmap') return <span className="inline-flex items-center gap-1 text-label-sm text-[#6D28D9] dark:text-[#C4B5FD]"><Minus size={13} />Roadmap</span>;
  return <span className="inline-flex items-center gap-1 text-label-sm text-[#A16207] dark:text-[#FDE047]"><Minus size={13} />{v}</span>;
};

export default function Pricing() {
  return (<>
    <PublicHero eyebrow="Pricing" icon={DollarSign}
      title={<>Run the demo free. <span className="text-light-primary dark:text-dark-primary">No invented numbers.</span></>}
      lead="AIGuard is a working hackathon MVP, not a hosted product with a price list. The demo costs nothing and runs locally. Commercial deployment depends on scope, infrastructure and an independent security review — so those columns say “contact”, not a made-up figure.">
      <Link to="/login" className="btn-dark"><Play size={16} />Open the demo console<ArrowRight size={16} /></Link>
      <Link to="/faq" className="btn-ghost">Read the FAQ</Link>
    </PublicHero>

    <section className="mx-auto w-full max-w-[1280px] px-5 py-14 lg:px-8">
      <div className="grid gap-5 lg:grid-cols-3">
        {PLANS.map((p, i) => (
          <motion.article key={p.name} {...M} transition={{ ...M.transition, delay: i * 0.07 }}
            className={`relative flex flex-col gap-4 rounded-2xl border-2 bg-light-surface-container-lowest p-6 dark:bg-dark-surface-container-lowest ${p.border}`}>
            <div className="flex items-start justify-between gap-2">
              <span className={`flex h-11 w-11 items-center justify-center rounded-2xl shadow-sm ${p.tone}`}><p.icon size={20} /></span>
              <span className={`chip ${p.badgeCls}`}>{p.badge}</span>
            </div>
            <div>
              <p className="text-label-sm font-label uppercase tracking-[.1em] text-light-on-surface-variant dark:text-dark-on-surface-variant">{p.kicker}</p>
              <h2 className="mt-1 font-title text-title-lg">{p.name}</h2>
              <div className="mt-2 flex items-end gap-2">
                <span className="font-display text-[34px] font-semibold leading-none tracking-[-1px]">{p.price}</span>
                <span className="pb-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{p.cadence}</span>
              </div>
            </div>
            <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{p.blurb}</p>
            <ul className="flex flex-col gap-2 border-t border-light-outline-variant pt-4 dark:border-dark-outline-variant">
              {p.features.map(([f, on]) => (
                <li key={f} className={`flex items-start gap-2 text-body-sm ${on ? '' : 'text-light-on-surface-variant/70 dark:text-dark-on-surface-variant/70'}`}>
                  {on ? <Check size={15} className="mt-0.5 shrink-0 text-[#15803D] dark:text-[#86EFAC]" /> : <X size={14} className="mt-0.5 shrink-0 text-light-error/70 dark:text-dark-error/70" />}
                  <span className={on ? '' : 'line-through decoration-light-outline dark:decoration-dark-outline'}>{f}</span>
                </li>
              ))}
            </ul>
            <div className="mt-auto flex flex-col gap-2">
              <Link to={p.cta.to} className={`${p.cta.style} w-full`}>{p.cta.label}<ArrowRight size={15} /></Link>
              <p className="text-[10.5px] leading-relaxed text-light-on-surface-variant dark:text-dark-on-surface-variant">{p.note}</p>
            </div>
          </motion.article>
        ))}
      </div>
    </section>

    <section className="border-y border-light-outline-variant bg-light-surface-container-lowest dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest">
      <div className="mx-auto grid w-full max-w-[1280px] gap-8 px-5 py-16 lg:grid-cols-12 lg:px-8">
        <motion.div {...M} className="lg:col-span-4">
          <span className="chip bg-[#DDF4FB] text-[#006385] dark:bg-[#0B2F3B] dark:text-[#77D1FF]"><Scale size={13} />No hidden claims</span>
          <h2 className="mt-4 font-display text-[30px] font-semibold leading-[36px] tracking-[-.8px]">Why there is no price tag.</h2>
          <p className="mt-3 text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">A credible figure would need a defined hosting scope, support commitment, data-residency answer and security review. None of those exist yet, so inventing a number would be the dishonest option.</p>
          <div className="mt-5 flex items-start gap-2 rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-3.5 dark:border-[#713F12] dark:bg-[#2A2008]">
            <AlertTriangle size={16} className="mt-0.5 shrink-0 text-[#92400E] dark:text-[#FDE047]" />
            <p className="text-body-sm text-[#92400E]/90 dark:text-[#FDE047]/80">The demo is labelled synthetic throughout. There are no customer logos, certifications, uptime percentages or benchmarks on this site because there are no audited facts behind them.</p>
          </div>
        </motion.div>
        <motion.div {...M} transition={{ ...M.transition, delay: 0.08 }} className="overflow-x-auto rounded-2xl border border-light-outline-variant bg-light-surface lg:col-span-8 dark:border-dark-outline-variant dark:bg-dark-surface">
          <table className="w-full min-w-[620px] text-left">
            <thead className="bg-light-surface-container-low dark:bg-dark-surface-container-low">
              <tr><th className="lbl">Capability</th><th className="lbl">Demo</th><th className="lbl">Self-hosted</th><th className="lbl">Enterprise</th></tr>
            </thead>
            <tbody className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
              {MATRIX.map(([cap, a, b, c]) => (
                <tr key={cap} className="hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low">
                  <td className="cell text-body-sm">{cap}</td>
                  <td className="cell">{cell(a)}</td><td className="cell">{cell(b)}</td><td className="cell">{cell(c)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="border-t border-light-outline-variant px-4 py-3 text-label-sm text-light-on-surface-variant dark:border-dark-outline-variant dark:text-dark-on-surface-variant">“Needs work” means the capability exists in the demo but requires a production-grade replacement before external use. “Roadmap” means it is not implemented.</p>
        </motion.div>
      </div>
    </section>

    <section className="mx-auto w-full max-w-[1280px] px-5 py-16 lg:px-8">
      <motion.div {...M} className="max-w-2xl">
        <span className="chip bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]"><Database size={13} />What running it actually costs</span>
        <h2 className="mt-4 font-display text-[30px] font-semibold leading-[36px] tracking-[-.8px]">The demo’s real infrastructure footprint.</h2>
        <p className="mt-3 text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">No cloud bill is hidden in a “free tier”. The demo runs entirely on your machine, and the trade-offs are explicit.</p>
      </motion.div>
      <div className="mt-8 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {[
          ['Compute', 'One Node.js API process and one Vite dev server. Ports 9000 and 8000.', Server, 'bg-[#DDF4FB] text-[#006385] dark:bg-[#0B2F3B] dark:text-[#77D1FF]'],
          ['Storage', 'A single JSON file at server/data/store.json. No database server.', HardDrive, 'bg-[#F1EBFF] text-[#6D28D9] dark:bg-[#24183D] dark:text-[#C4B5FD]'],
          ['Identity', 'Seeded bcrypt passwords and a signed HttpOnly JWT cookie. No SSO.', KeyRound, 'bg-[#FEF3C7] text-[#92400E] dark:bg-[#3B2A0A] dark:text-[#FCD34D]'],
          ['Evidence', 'Local SHA-256 chain. Exportable, but not externally anchored.', Fingerprint, 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]'],
        ].map(([title, desc, Icon, tone], i) => (
          <motion.article key={title} {...M} transition={{ ...M.transition, delay: i * 0.05 }} className="rounded-2xl border border-light-outline-variant p-5 dark:border-dark-outline-variant">
            <span className={`flex h-10 w-10 items-center justify-center rounded-xl ${tone}`}><Icon size={18} /></span>
            <h3 className="mt-3 font-title text-title-md">{title}</h3>
            <p className="mt-1 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{desc}</p>
          </motion.article>
        ))}
      </div>

      <motion.div {...M} transition={{ ...M.transition, delay: 0.1 }} className="mt-8 rounded-2xl border border-light-outline-variant bg-light-surface-container-lowest p-5 dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-light-surface-container text-light-primary dark:bg-dark-surface-container dark:text-dark-primary"><Terminal size={18} /></span>
            <div>
              <h3 className="font-title text-title-md">Run it yourself in three commands</h3>
              <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">From the repository root. Uses ports 8000 (web) and 9000 (API); never port 5173.</p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link to="/login" className="btn-dark"><Play size={15} />Demo login</Link>
            <Link to="/platform" className="btn-ghost"><Lock size={15} />Production gap</Link>
          </div>
        </div>
        <pre className="mt-4 overflow-x-auto rounded-xl bg-charcoal p-4 font-mono text-[11.5px] leading-relaxed text-white/80">{`npm install
npm run dev --prefix server   # API  · http://localhost:9000
npm run dev --prefix client   # Web  · http://localhost:8000`}</pre>
      </motion.div>
    </section>

    <section className="mx-auto w-full max-w-[1280px] px-5 pb-20 lg:px-8">
      <motion.div {...M} className="grid gap-6 rounded-[2rem] bg-charcoal p-7 text-white md:grid-cols-2 md:p-10">
        <div>
          <span className="chip border border-white/15 bg-white/[.07] text-white/70"><CircleHelp size={13} />Before you ask</span>
          <h2 className="mt-4 font-display text-[30px] font-semibold leading-[36px] tracking-[-.8px]">“Can we just use this in production?”</h2>
          <p className="mt-3 text-body-md text-white/60">No. It is an honest MVP: JSON persistence, synthetic tools, seeded demo credentials and a locally anchored chain. The enforcement logic is real; the operational hardening is not done. Read the Platform page for the exact list.</p>
          <div className="mt-5 flex flex-wrap gap-2.5">
            <Link to="/platform" className="inline-flex items-center gap-2 rounded-full bg-light-primary px-5 py-2.5 font-label text-label-md text-white transition hover:bg-brand-coral">Production checklist <ArrowRight size={15} /></Link>
            <Link to="/faq" className="inline-flex items-center gap-2 rounded-full border border-white/25 px-5 py-2.5 font-label text-label-md text-white transition hover:bg-white/10">Straight answers</Link>
          </div>
        </div>
        <div className="flex flex-col gap-2">
          {[
            ['No hosted plan is offered', 'This build runs locally. There is no signup, billing or hosted trial.', DollarSign],
            ['No support contract exists', 'Contact columns describe intent, not a purchasable service.', Landmark],
            ['No certifications claimed', 'There is no SOC 2, ISO 27001 or penetration-test report for this codebase.', ShieldCheck],
            ['No customer logos shown', 'Every agent and record in the demo is synthetic.', Users],
          ].map(([t, d, Icon]) => (
            <div key={t} className="flex items-start gap-3 rounded-xl border border-white/10 bg-white/[.05] p-3.5">
              <Icon size={16} className="mt-0.5 shrink-0 text-brand-coral" />
              <div><p className="font-label text-label-md">{t}</p><p className="mt-0.5 text-body-sm text-white/45">{d}</p></div>
            </div>
          ))}
        </div>
      </motion.div>
    </section>
  </>);
}
