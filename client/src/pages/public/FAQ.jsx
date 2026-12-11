import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  CircleHelp, Search, ChevronDown, ShieldCheck, Hourglass, Fingerprint, Play,
  Server, LifeBuoy, ArrowRight, SearchX, X, BookOpen, Terminal, AlertTriangle,
  Lock, FlaskConical, CheckCircle2, Ban,
} from 'lucide-react';
import { PublicHero } from '../../components/PublicLayout';

const M = { initial: { opacity: 0, y: 18 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true, margin: '-40px' }, transition: { duration: 0.5, ease: [0.22, 1, 0.36, 1] } };

const GROUPS = [
  {
    key: 'start', label: 'Getting started', icon: Play,
    tone: 'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]',
    items: [
      ['Where do I start?', 'Open the Gateway page and run “Safe ticket read”. Read the verdict and note the tool invocation counter. Then run “Bulk customer export”: the verdict is DENY and the counter does not move. That contrast is the product. After that, pause a credit-limit change and decide it in the Approval Centre.'],
      ['What are the demo credentials?', 'admin@aiguard.demo, analyst@aiguard.demo and approver@aiguard.demo all use demo1234. The sign-in page has one-click role buttons. Demo login is disabled when NODE_ENV=production unless ALLOW_DEMO_LOGIN=true is set explicitly.'],
      ['Can I break something in the demo?', 'The tools are synthetic and local; no customer system is connected. You can safely create agents, toggle core policies, run the test lab and approve actions. Every change is audited. To reset, stop the API, delete server/data/store.json and start it again — the demo reseeds.'],
      ['Do I need to install anything?', 'Node.js and npm are enough. From the repository root run npm install, then npm run dev --prefix server (port 9000) and npm run dev --prefix client (port 8000). The JSON store is created automatically. No external database is required.'],
    ],
  },
  {
    key: 'security', label: 'Security model', icon: ShieldCheck,
    tone: 'bg-[#DDF4FB] text-[#006385] dark:bg-[#0B2F3B] dark:text-[#77D1FF]',
    items: [
      ['What stops an agent from bypassing AIGuard?', 'Deployment design: agents hold no direct tool credentials. Protected tools accept calls only from the gateway, so every action crosses the policy boundary. AIGuard protects what routes through it. A tool that is directly reachable another way is outside that boundary, and we say so openly.'],
      ['Does an LLM make allow / deny decisions?', 'No. Core decisions are deterministic rules evaluated server-side in a documented precedence, fail-closed. A model may propose an action; it never authorises one. The console shows the matched policy and reason code for every decision.'],
      ['What does “fail closed” mean?', 'If no rule matches — an unknown or disabled agent, an unknown or disabled tool, a missing assignment or malformed arguments — the request is denied. There is no silent allow-by-default path.'],
      ['Is hiding a button the access control?', 'No. The React app only renders what the API returns, and every protected route calls auth and role middleware on the server. An Analyst who requests an admin route gets 403 regardless of what the browser displays. The UI access-denied screen is a convenience, not the boundary.'],
      ['How strict is argument validation?', 'Minimal. The demo checks required fields and a few basic types or ranges, not a full JSON Schema. Production needs per-tool schemas, size limits and canonicalisation before hashing. The approval argument hash uses a deterministic canonical form, but that is not a substitute for schema validation.'],
      ['Can AIGuard stop every dangerous action?', 'No, and no gateway can. It enforces the policies you configure over the calls that route through it. If a policy is too permissive, or a tool is reachable without the gateway, the guarantee does not hold. The test lab proves specific bounded behaviours, not universal safety.'],
    ],
  },
  {
    key: 'approvals', label: 'Approvals', icon: Hourglass,
    tone: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
    items: [
      ['Can an approval be replayed or reused for different arguments?', 'No. An approval binds to the SHA-256 hash of the exact canonical arguments, expires after 15 minutes, and is consumed atomically before execution. A replay returns 409; modified arguments are rejected. The test lab exercises both paths against the real endpoint.'],
      ['What happens when an approval expires?', 'The approver receives 410, the request status becomes expired, and the tool is never called. The expiry is written to the audit chain. The “Expired approval” test scenario proves this without touching a real system.'],
      ['Who can approve?', 'The Human Approver role and, in this demo, the Security Admin. A review reason of at least 3 characters is required and audited. There is no dual-control or four-eyes requirement, and no separation between the person who requested and the person who approves — that is a known gap.'],
      ['What if I reject?', 'The request status becomes rejected, the protected tool never runs, and the decision is audited. A rejected action cannot be resurrected; the agent would have to submit a new request, which is evaluated again under current policy.'],
      ['Can an approver change the arguments before approving?', 'No. The approval is bound to the argument hash captured when the request was created. Changing the payload invalidates it. The correct action is to reject and ask for a new, explicit request.'],
    ],
  },
  {
    key: 'audit', label: 'Audit & evidence', icon: Fingerprint,
    tone: 'bg-[#EDE9FE] text-[#5B21B6] dark:bg-[#24183D] dark:text-[#C4B5FD]',
    items: [
      ['What does the audit hash chain prove?', 'Tamper evidence: editing, removing or reordering any event breaks verification. It does not claim absolute immutability against an attacker who rewrites the entire store and rebuilds every hash. Production systems anchor the chain head in an external append-only store.'],
      ['What can I export?', 'Admins and Analysts can export a JSON bundle containing the summary, chain verification and full event list, plus a CSV with one row per audit event. Exports are themselves recorded as audit events. Approvers can read the report but cannot export.'],
      ['What does the security test lab actually prove?', 'It runs bounded, repeatable scenarios through the real gateway and shows expected vs observed, the reason code and whether the protected tool counter moved. Blocked scenarios assert zero execution; approval scenarios exercise replay, expiry and argument binding; a tamper scenario edits a cloned chain in memory. Results are persisted and audited.'],
      ['Does verification cover the verification event itself?', 'Not in the same pass. The verify endpoint walks the stored chain, then appends a new audit.verified event. Run verify again to include that event in the verified window. The console states this rather than overclaiming.'],
      ['Can I prove the chain to a third party?', 'You can hand over the exported bundle and the verification procedure. Without external anchoring, a third party cannot distinguish a rebuilt chain from the original. That is why production needs an external anchor, such as a WORM store or a signed timestamp.'],
    ],
  },
  {
    key: 'ops', label: 'Demo & production', icon: Server,
    tone: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
    items: [
      ['Is the demo data real customer data?', 'No. All agents, tools, requests, approvals and audit records are synthetic and labelled as demo data. The numbers in reports describe this seeded workspace only.'],
      ['Is this production-ready?', 'No. It is an honest hackathon MVP: Express with a JSON store, synthetic tools, bcrypt demo passwords and a local hash chain. A production build needs PostgreSQL with migrations, secret management, external audit anchoring, full schema validation, rate limiting at the edge, SSO/SCIM and an independent security review.'],
      ['What is not implemented yet?', 'SSO, SCIM, multi-tenant isolation, custom-role definitions, dual approval, email/SMS notifications, third-party anchoring of the audit head, high availability and load testing at scale. Profile editing and password change are available in Settings. Custom policies are enforced when enabled and configured with matchers; signed local audit anchors and per-tool JSON Schema validation are implemented.'],
      ['Which ports does it use?', 'The API runs on 9000 and the web app on 8000. The Vite dev server proxies /api to 9000. Port 5173 is deliberately not used in this project.'],
      ['How are passwords stored?', 'Seeded and newly created passwords are bcrypt-hashed at rest and never returned by the API. Sessions are signed JWTs in an HttpOnly, SameSite=Lax cookie with an 8-hour lifetime. The shared demo password is public knowledge by design; change it before any shared deployment.'],
      ['Where can I read the exact commands?', 'The Help & Glossary page inside the console lists install, run, test and build commands, plus the full limitations list. The README in the repository has the same information.'],
    ],
  },
];

const ALL = {
  key: 'all', label: 'All questions', icon: LifeBuoy,
  tone: 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant',
  items: [],
};

export default function FAQ() {
  const [cat, setCat] = useState('all');
  const [q, setQ] = useState('');
  const [open, setOpen] = useState('start-0');

  const filtered = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return GROUPS
      .filter((g) => cat === 'all' || g.key === cat)
      .map((g) => ({
        ...g,
        items: g.items.filter(([question, answer]) => !needle || `${question} ${answer}`.toLowerCase().includes(needle)),
      }))
      .filter((g) => g.items.length);
  }, [cat, q]);

  const total = GROUPS.reduce((n, g) => n + g.items.length, 0);
  const shown = filtered.reduce((n, g) => n + g.items.length, 0);

  return (<>
    <PublicHero eyebrow="FAQ" icon={CircleHelp}
      title={<>Straight answers. <span className="text-light-primary dark:text-dark-primary">Including the awkward ones.</span></>}
      lead="What AIGuard does, what it deliberately does not do, and what this demo can actually prove. If an answer here sounds cautious, that is because the alternative would be a security claim without evidence.">
      <Link to="/login" className="btn-dark"><Play size={16} />Try the demo<ArrowRight size={16} /></Link>
      <Link to="/how-it-works" className="btn-ghost">See the decision path</Link>
    </PublicHero>

    <section className="mx-auto w-full max-w-[1280px] px-5 py-12 lg:px-8">
      <div className="grid gap-3 sm:grid-cols-3">
        {[
          ['Deterministic decisions', 'No model in the allow / deny path.', ShieldCheck, 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]'],
          ['Bounded proof', '12 lab scenarios with expected vs observed.', FlaskConical, 'bg-[#DDF4FB] text-[#006385] dark:bg-[#0B2F3B] dark:text-[#77D1FF]'],
          ['Honest gaps', 'No certifications, SLAs or invented customers.', AlertTriangle, 'bg-[#FEF3C7] text-[#92400E] dark:bg-[#3B2A0A] dark:text-[#FCD34D]'],
        ].map(([t, d, Icon, tone], i) => (
          <motion.div key={t} {...M} transition={{ ...M.transition, delay: i * 0.06 }} className="flex items-start gap-3 rounded-2xl border border-light-outline-variant bg-light-surface-container-lowest p-4 dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest">
            <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${tone}`}><Icon size={17} /></span>
            <div><p className="font-label text-label-lg">{t}</p><p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{d}</p></div>
          </motion.div>
        ))}
      </div>
    </section>

    <section className="mx-auto w-full max-w-[1280px] px-5 pb-20 lg:px-8">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap items-center gap-1 rounded-2xl border border-light-outline-variant bg-light-surface-container-low p-1.5 dark:border-dark-outline-variant dark:bg-dark-surface-container-low">
          {[ALL, ...GROUPS].map(({ key, label, icon: Icon }) => (
            <button key={key} onClick={() => { setCat(key); setQ(''); }}
              className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-2 font-label text-label-md transition ${cat === key ? 'bg-light-secondary text-light-on-secondary shadow-sm dark:bg-dark-secondary dark:text-dark-on-secondary' : 'text-light-on-surface-variant hover:bg-light-surface-container dark:text-dark-on-surface-variant dark:hover:bg-dark-surface-container'}`}>
              <Icon size={13} />{label}
            </button>
          ))}
        </div>
        <label className="flex w-full items-center gap-2 rounded-full border border-light-outline-variant bg-light-surface-container-lowest px-4 py-2.5 dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest lg:w-80">
          <Search size={15} className="shrink-0 text-light-on-surface-variant dark:text-dark-on-surface-variant" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search all questions…" aria-label="Search frequently asked questions"
            className="w-full bg-transparent text-body-sm outline-none placeholder:text-light-on-surface-variant/60 dark:placeholder:text-dark-on-surface-variant/60" />
          {q && <button onClick={() => setQ('')} aria-label="Clear search" className="shrink-0 rounded-full p-0.5 text-light-on-surface-variant hover:text-light-primary"><X size={14} /></button>}
        </label>
      </div>

      <p className="mt-3 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
        {q ? `${shown} of ${total} questions match “${q}”` : `${shown} questions in ${filtered.length} ${filtered.length === 1 ? 'group' : 'groups'}`}
      </p>

      <div className="mt-5 flex flex-col gap-6">
        {filtered.map((g) => (
          <motion.section key={g.key} {...M} className="overflow-hidden rounded-2xl border border-light-outline-variant bg-light-surface-container-lowest dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest">
            <div className="flex items-center gap-2.5 border-b border-light-outline-variant px-5 py-3.5 dark:border-dark-outline-variant">
              <span className={`flex h-8 w-8 items-center justify-center rounded-xl ${g.tone}`}><g.icon size={15} /></span>
              <h2 className="font-title text-title-md">{g.label}</h2>
              <span className="ml-auto chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{g.items.length}</span>
            </div>
            <div className="flex flex-col">
              {g.items.map(([question, answer], i) => {
                const id = `${g.key}-${i}`;
                const isOpen = open === id;
                return (
                  <div key={question} className="border-b border-light-outline-variant last:border-0 dark:border-dark-outline-variant">
                    <button onClick={() => setOpen(isOpen ? null : id)} aria-expanded={isOpen} className="group flex w-full items-center gap-3 px-5 py-4 text-left transition hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low">
                      <span className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full font-mono text-[10px] transition ${isOpen ? 'bg-light-primary text-white dark:bg-dark-primary dark:text-dark-on-primary' : 'bg-light-surface-container text-light-on-surface-variant group-hover:bg-light-surface-container-high dark:bg-dark-surface-container dark:text-dark-on-surface-variant'}`}>{isOpen ? <CheckCircle2 size={12} /> : i + 1}</span>
                      <span className="flex-1 font-label text-label-lg">{question}</span>
                      <ChevronDown size={17} className={`shrink-0 text-light-on-surface-variant transition ${isOpen ? 'rotate-180 text-light-primary' : ''}`} />
                    </button>
                    <AnimatePresence initial={false}>
                      {isOpen && (
                        <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.24 }} className="overflow-hidden">
                          <p className="px-5 pb-4 pl-14 text-body-md leading-relaxed text-light-on-surface-variant dark:text-dark-on-surface-variant">{answer}</p>
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </div>
                );
              })}
            </div>
          </motion.section>
        ))}

        {!filtered.length && (
          <div className="flex flex-col items-center gap-3 rounded-2xl border border-dashed border-light-outline-variant px-6 py-14 text-center dark:border-dark-outline-variant">
            <span className="flex h-12 w-12 items-center justify-center rounded-full bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><SearchX size={22} /></span>
            <h2 className="font-title text-title-md">No question matches “{q}”</h2>
            <p className="max-w-sm text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Try a shorter term, switch group, or open the console glossary for the vocabulary used across AIGuard.</p>
            <button onClick={() => { setQ(''); setCat('all'); }} className="btn-ghost"><X size={14} />Clear filters</button>
          </div>
        )}
      </div>

      <motion.div {...M} className="mt-8 grid gap-4 rounded-2xl border border-light-outline-variant bg-light-surface-container-lowest p-5 dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest md:grid-cols-2">
        <div className="flex items-start gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]"><BookOpen size={18} /></span>
          <div>
            <h2 className="font-title text-title-md">Want the vocabulary first?</h2>
            <p className="mt-1 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">The in-console glossary defines agent, tool, policy, approval, invocation counter and idempotency key in plain language. The role guide adapts to whoever is signed in.</p>
            <Link to="/login" className="mt-2 inline-flex items-center gap-1 font-label text-label-md text-light-primary hover:underline">Open Help & Glossary <ArrowRight size={14} /></Link>
          </div>
        </div>
        <div className="flex items-start gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Terminal size={18} /></span>
          <div>
            <h2 className="font-title text-title-md">Prefer to read the code?</h2>
            <p className="mt-1 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">The evaluator, gateway, approval and hash-chain logic live in the server source. The automated suite asserts the core behaviours; the README lists the commands.</p>
            <span className="mt-2 inline-flex items-center gap-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Lock size={12} />Synthetic data · no external systems</span>
          </div>
        </div>
      </motion.div>

      <motion.div {...M} className="mt-8 flex flex-col items-center gap-4 rounded-[2rem] bg-charcoal px-6 py-12 text-center text-white">
        <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-white/10"><Ban size={26} className="text-brand-coral" /></span>
        <h2 className="max-w-2xl text-balance font-display text-[30px] font-semibold leading-[36px] tracking-[-.8px] sm:text-[38px] sm:leading-[44px]">The fastest way to judge it is to run it.</h2>
        <p className="max-w-xl text-white/60">One allowed action, one blocked action, one approval. The counters and the chain tell you what actually happened.</p>
        <div className="flex flex-wrap justify-center gap-2.5">
          <Link to="/login" className="inline-flex items-center gap-2 rounded-full bg-white px-6 py-3 font-label text-label-md text-light-primary transition hover:scale-[1.02]"><Play size={16} />Open the demo console <ArrowRight size={16} /></Link>
          <Link to="/pricing" className="inline-flex items-center gap-2 rounded-full border border-white/30 px-6 py-3 font-label text-label-md text-white transition hover:bg-white/10">Deployment options</Link>
        </div>
        <span className="inline-flex items-center gap-1.5 text-label-sm text-white/35"><Lock size={12} />Password for seeded accounts: demo1234</span>
      </motion.div>
    </section>
  </>);
}
