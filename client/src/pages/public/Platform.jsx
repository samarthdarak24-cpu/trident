import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ArrowRight, Server, ShieldCheck, Scale, Bot, Wrench, Hourglass, ScrollText, FileBarChart,
  FlaskConical, Database, Fingerprint, Lock, KeyRound, Activity, GitBranch, AlertTriangle,
  CheckCircle2, XCircle, Code2, Layers, Globe, Cpu, ArrowDown, Play,
} from 'lucide-react';
import PublicLayout, { PublicHero } from '../../components/PublicLayout';

const M = { initial: { opacity: 0, y: 22 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true, margin: '-40px' }, transition: { duration: 0.55, ease: [0.22, 1, 0.36, 1] } };
const COMPONENTS = [
  ['Gateway API', Server, 'One entrance for every protected tool call. Authenticates the agent, validates shape, calls the evaluator and owns execution.', 'Express · /gateway/execute', 'coral'],
  ['Policy evaluator', Scale, 'Deterministic precedence with fail-closed defaults. Core rules are live-toggleable; the decision never depends on an LLM.', 'Pure function · no LLM', 'blue'],
  ['Agent registry', Bot, 'Registered identities with explicit tool grants and an active/disabled state the gateway checks on every request.', 'Least privilege', 'violet'],
  ['Tool registry', Wrench, 'Protected handlers with sensitivity, required arguments and an invocation counter that proves enforcement.', 'Synthetic adapters', 'green'],
  ['Approval centre', Hourglass, 'Human control for sensitive actions. Argument-bound, 15-minute expiry, single-use, re-evaluated before execution.', 'Single-use', 'amber'],
  ['Audit chain', Fingerprint, 'Append-only SHA-256 chain over decisions, executions, approvals and configuration changes. Verify and export.', 'Tamper-evident', 'violet'],
];
const TONE = {
  coral: 'bg-gradient-to-br from-[#F1754C] to-[#B93713] text-white',
  blue: 'bg-gradient-to-br from-[#38BDF8] to-[#075985] text-white',
  violet: 'bg-gradient-to-br from-[#A78BFA] to-[#5B21B6] text-white',
  green: 'bg-gradient-to-br from-[#4ADE80] to-[#15803D] text-white',
  amber: 'bg-gradient-to-br from-[#FBBF24] to-[#B45309] text-white',
};

export default function Platform() {
  return (<>
    <PublicHero eyebrow="Platform" icon={Layers}
      title={<>One checkpoint. <span className="text-light-primary dark:text-dark-primary">Every agent action.</span></>}
      lead="A small, inspectable stack that sits between autonomous agents and the tools they want to use. Each component has one job, and the decision path is deliberately boring.">
      <Link to="/login" className="btn-dark"><Play size={16} />Open the demo console<ArrowRight size={16} /></Link>
      <Link to="/how-it-works" className="btn-ghost">See the decision path</Link>
    </PublicHero>

    <section className="mx-auto w-full max-w-[1280px] px-5 py-16 lg:px-8">
      <motion.div {...M} className="mx-auto max-w-2xl text-center">
        <span className="chip bg-[#DDF4FB] text-[#006385] dark:bg-[#0B2F3B] dark:text-[#77D1FF]"><GitBranch size={13} />Architecture</span>
        <h2 className="mt-4 font-display text-[30px] font-semibold leading-[36px] tracking-[-.8px]">The request has exactly one road.</h2>
        <p className="mt-3 text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">Agents do not hold tool credentials. They ask the gateway; the gateway decides; the tool executes only after an ALLOW or a consumed approval.</p>
      </motion.div>

      <motion.div {...M} className="mt-10 overflow-hidden rounded-2xl border border-light-outline-variant bg-light-surface-container-lowest p-5 dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest sm:p-7">
        <div className="grid items-stretch gap-3 lg:grid-cols-5">
          <div className="flex flex-col items-center justify-center gap-2 rounded-xl border border-[#BAE6FD] bg-[#F0F9FF] p-4 text-center dark:border-[#0C4A6E] dark:bg-[#08222E]">
            <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#DDF4FB] text-[#006385] dark:bg-[#0B2F3B] dark:text-[#77D1FF]"><Bot size={21} /></span>
            <p className="font-label text-label-lg">AI agents</p>
            <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">SupportBot · FinanceBot · OpsBot</p>
          </div>
          <div className="flex items-center justify-center"><ArrowRight size={18} className="rotate-90 text-light-on-surface-variant lg:rotate-0 dark:text-dark-on-surface-variant" /></div>
          <div className="overflow-hidden rounded-xl bg-charcoal p-4 text-center text-white">
            <span className="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl bg-white/10"><ShieldCheck size={21} className="text-brand-coral" /></span>
            <p className="mt-2 font-label text-label-lg">AIGuard gateway</p>
            <div className="mt-2 grid grid-cols-2 gap-1 text-[9.5px] text-white/60">
              {['identity', 'arguments', 'assignment', 'policy'].map((t) => <span key={t} className="rounded bg-white/[.06] px-1.5 py-1 font-mono">{t}</span>)}
            </div>
          </div>
          <div className="flex items-center justify-center"><ArrowRight size={18} className="rotate-90 text-light-on-surface-variant lg:rotate-0 dark:text-dark-on-surface-variant" /></div>
          <div className="flex flex-col items-center justify-center gap-2 rounded-xl border border-[#DDD6FE] bg-[#F5F3FF] p-4 text-center dark:border-[#4C1D95] dark:bg-[#1E1233]">
            <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#F1EBFF] text-[#6D28D9] dark:bg-[#24183D] dark:text-[#C4B5FD]"><Wrench size={21} /></span>
            <p className="font-label text-label-lg">Protected tools</p>
            <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Synthetic handlers · counters</p>
          </div>
        </div>
        <div className="mt-4 grid gap-2 sm:grid-cols-3">
          {[['ALLOW', CheckCircle2, 'green'], ['DENY', XCircle, 'red'], ['REQUIRE_APPROVAL', Hourglass, 'amber']].map(([label, Icon, tone]) => (
            <div key={label} className={`flex items-center gap-2 rounded-xl border p-2.5 text-label-md ${tone === 'green' ? 'border-[#BBF7D0] bg-[#F0FDF4] text-[#166534] dark:border-[#14532D] dark:bg-[#0B2214] dark:text-[#86EFAC]' : tone === 'red' ? 'border-[#FECACA] bg-[#FEF2F2] text-[#991B1B] dark:border-[#7F1D1D] dark:bg-[#2A0E0E] dark:text-[#FCA5A5]' : 'border-[#FDE68A] bg-[#FFFBEB] text-[#92400E] dark:border-[#713F12] dark:bg-[#2A2008] dark:text-[#FDE047]'}`}><Icon size={15} /><span className="font-mono text-[11px]">{label}</span></div>
          ))}
        </div>
        <p className="mt-3 flex items-center justify-center gap-1.5 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><ArrowDown size={13} />Every outcome appends to the audit chain <ArrowDown size={13} /></p>
      </motion.div>
    </section>

    <section className="border-y border-light-outline-variant bg-light-surface-container-lowest dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest">
      <div className="mx-auto w-full max-w-[1280px] px-5 py-16 lg:px-8">
        <motion.div {...M} className="max-w-2xl">
          <span className="chip bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]"><Cpu size={13} />Components</span>
          <h2 className="mt-4 font-display text-[30px] font-semibold leading-[36px] tracking-[-.8px]">Small pieces, clear responsibility.</h2>
        </motion.div>
        <div className="mt-8 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {COMPONENTS.map(([title, Icon, desc, tag, tone], i) => (
            <motion.article key={title} {...M} transition={{ ...M.transition, delay: i * 0.05 }} className="flex flex-col gap-3 rounded-2xl border border-light-outline-variant bg-light-surface p-5 dark:border-dark-outline-variant dark:bg-dark-surface">
              <span className={`flex h-10 w-10 items-center justify-center rounded-xl ${TONE[tone]}`}><Icon size={18} /></span>
              <div><h3 className="font-title text-title-md">{title}</h3><p className="mt-1 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{desc}</p></div>
              <span className="chip mt-auto w-fit bg-light-surface-container font-mono !text-[10px] text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{tag}</span>
            </motion.article>
          ))}
        </div>
      </div>
    </section>

    <section className="mx-auto w-full max-w-[1280px] px-5 py-16 lg:px-8">
      <div className="grid gap-8 lg:grid-cols-12">
        <motion.div {...M} className="lg:col-span-5">
          <span className="chip bg-[#DDF4FB] text-[#006385] dark:bg-[#0B2F3B] dark:text-[#77D1FF]"><Code2 size={13} />API shape</span>
          <h2 className="mt-4 font-display text-[30px] font-semibold leading-[36px] tracking-[-.8px]">Simple enough to read in a review.</h2>
          <p className="mt-3 text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">Agents send an identity, a tool name and explicit arguments. The response contains the decision, the matching policy, whether the tool ran, and — when approval is required — the pending approval.</p>
          <ul className="mt-4 flex flex-col gap-2">
            {['Deterministic dry-run endpoint for investigation', 'Optional idempotency key prevents duplicate execution', 'Role-checked execution: only Security Admins in this demo', 'Every response carries a correlation ID'].map((t) => <li key={t} className="flex items-start gap-2 text-body-sm"><CheckCircle2 size={14} className="mt-0.5 shrink-0 text-[#15803D] dark:text-[#86EFAC]" />{t}</li>)}
          </ul>
        </motion.div>
        <motion.div {...M} transition={{ ...M.transition, delay: 0.08 }} className="overflow-hidden rounded-2xl bg-charcoal text-white lg:col-span-7">
          <div className="flex items-center gap-1.5 border-b border-white/10 px-4 py-2.5">
            <span className="h-2.5 w-2.5 rounded-full bg-[#EF4444]" /><span className="h-2.5 w-2.5 rounded-full bg-[#F59E0B]" /><span className="h-2.5 w-2.5 rounded-full bg-[#22C55E]" />
            <span className="ml-2 font-mono text-[10.5px] text-white/40">POST /api/v1/gateway/execute</span>
          </div>
          <pre className="overflow-x-auto p-4 font-mono text-[11.5px] leading-relaxed text-white/75">{`{
  "agent": "FinanceBot",
  "tool": "update_credit_limit",
  "args": { "customer_id": "C-101", "new_limit": 5000 },
  "idempotency_key": "review-2026-04-17-001"
}

❯ 200 OK
{
  "decision": {
    "decision": "REQUIRE_APPROVAL",
    "reason_code": "FINANCE_APPROVAL_REQUIRED",
    "policy_id": "pol-finance-approval",
    "policy_version": 4
  },
  "execution": { "invoked": false },
  "approval": {
    "id": "apr-…",
    "expires_at": "…+15 minutes",
    "arguments_hash": "sha256(canonical(args))"
  }
}`}</pre>
          <p className="border-t border-white/10 px-4 py-2.5 font-mono text-[10px] text-white/35">The tool has not run. A human must decide first.</p>
        </motion.div>
      </div>
    </section>

    <section className="border-y border-light-outline-variant bg-light-surface-container-lowest dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest">
      <div className="mx-auto w-full max-w-[1280px] px-5 py-16 lg:px-8">
        <motion.div {...M} className="max-w-2xl">
          <span className="chip bg-[#FEF3C7] text-[#92400E] dark:bg-[#3B2A0A] dark:text-[#FCD34D]"><Database size={13} />Deployment</span>
          <h2 className="mt-4 font-display text-[30px] font-semibold leading-[36px] tracking-[-.8px]">What runs today, and what production needs.</h2>
          <p className="mt-3 text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">The demo is intentionally small and honest. The enforcement path is real; the infrastructure around it is not production-grade yet.</p>
        </motion.div>
        <div className="mt-8 grid gap-4 md:grid-cols-2">
          <motion.article {...M} className="rounded-2xl border border-[#BBF7D0] bg-[#F0FDF4] p-5 dark:border-[#14532D] dark:bg-[#0B2214]">
            <h3 className="flex items-center gap-2 font-title text-title-md text-[#166534] dark:text-[#86EFAC]"><CheckCircle2 size={18} />Implemented in this demo</h3>
            <ul className="mt-3 flex list-disc flex-col gap-1.5 pl-4 text-body-sm text-[#166534]/90 dark:text-[#86EFAC]/80">
              <li>Gateway enforcement with deterministic precedence</li>
              <li>Agent, tool, policy and user management APIs with RBAC</li>
              <li>Argument-bound, expiring, single-use approvals</li>
              <li>Persisted test runs with expected vs actual evidence</li>
              <li>Hash-chained audit with verify and JSON/CSV export</li>
              <li>Live dashboard, reports, notifications and role-aware UI</li>
            </ul>
          </motion.article>
          <motion.article {...M} transition={{ ...M.transition, delay: 0.07 }} className="rounded-2xl border border-[#FDE68A] bg-[#FFFBEB] p-5 dark:border-[#713F12] dark:bg-[#2A2008]">
            <h3 className="flex items-center gap-2 font-title text-title-md text-[#92400E] dark:text-[#FDE047]"><AlertTriangle size={18} />Required before production</h3>
            <ul className="mt-3 flex list-disc flex-col gap-1.5 pl-4 text-body-sm text-[#92400E]/90 dark:text-[#FDE047]/80">
              <li>External anchoring of the audit chain head (signed local anchors exist)</li>
              <li>Dual-control approval and multi-tenant isolation</li>
              <li>Secret management, key rotation and SSO/SCIM</li>
              <li>Rate limiting at the edge, not only in-process</li>
              <li>Independent security review and penetration test</li>
            </ul>
          </motion.article>
        </div>
      </div>
    </section>

    <section className="mx-auto w-full max-w-[1280px] px-5 py-16 lg:px-8">
      <motion.div {...M} className="flex flex-col items-center gap-4 rounded-[2rem] border border-light-outline-variant bg-light-surface-container-lowest px-6 py-12 text-center dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest">
        <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-[#E55A31] to-[#9A3412] text-white"><ShieldCheck size={26} /></span>
        <h2 className="max-w-xl text-balance font-display text-[30px] font-semibold leading-[36px] tracking-[-.8px]">Inspect every component in the running demo.</h2>
        <p className="max-w-lg text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">The console exposes the same policies, tools, approvals and audit records this page describes. Nothing is mocked at the API boundary.</p>
        <div className="flex flex-wrap justify-center gap-2.5">
          <Link to="/login" className="btn-dark"><Play size={16} />Open the demo<ArrowRight size={16} /></Link>
          <Link to="/pricing" className="btn-ghost">Deployment options</Link>
        </div>
      </motion.div>
    </section>
  </>);
}
