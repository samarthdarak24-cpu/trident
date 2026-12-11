import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ArrowRight, Search, Scale, FileCheck2, Bot, ShieldCheck, Ban, Hourglass, CheckCircle2,
  Fingerprint, AlertTriangle, GitBranch, Lock, Terminal, ArrowDown, Play,
} from 'lucide-react';
import PublicLayout, { PublicHero } from '../../components/PublicLayout';

const M = { initial: { opacity: 0, y: 22 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true, margin: '-40px' }, transition: { duration: 0.55, ease: [0.22, 1, 0.36, 1] } };
const STEPS = [
  { n: '01', icon: Bot, title: 'An agent asks', text: 'A registered AI worker requests one protected tool with explicit arguments. Agents hold no direct tool credentials — the gateway is the only entrance.', tone: 'bg-gradient-to-br from-[#E55A31] to-[#9A3412]', chip: 'Identity · tool · arguments' },
  { n: '02', icon: Scale, title: 'Deterministic policy decides', text: 'Identity, assignment, prohibition and approval rules are evaluated in a documented order. Malformed input or no matching rule fails closed. No model is in the decision path.', tone: 'bg-gradient-to-br from-[#0EA5C9] to-[#075985]', chip: 'ALLOW · DENY · REQUIRE_APPROVAL' },
  { n: '03', icon: FileCheck2, title: 'The decision is proven', text: 'ALLOW executes exactly once. DENY never touches the tool. Approval pauses for a named human, binds to the argument hash, expires, and executes at most once. Every step is chained.', tone: 'bg-gradient-to-br from-[#8B5CF6] to-[#5B21B6]', chip: 'Hash chain · counter · export' },
];
const PRECEDENCE = [
  ['1', 'Invalid identity, disabled agent, unknown or disabled tool, malformed arguments', 'DENY', 'red'],
  ['2', 'Tool is not assigned to this agent', 'DENY', 'red'],
  ['3', 'Explicit prohibition — bulk export, destructive action', 'DENY', 'red'],
  ['4', 'High-impact finance operation', 'APPROVAL', 'amber'],
  ['5', 'Assigned read within scope', 'ALLOW', 'green'],
  ['6', 'Nothing matched — fail closed', 'DENY', 'red'],
];
const TONE = { red: 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]', amber: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]', green: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' };

export default function HowItWorks() {
  return (<>
    <PublicHero eyebrow="How it works" icon={GitBranch}
      title={<>Inspect. Enforce. Prove. <span className="text-light-primary dark:text-dark-primary">Before anything runs.</span></>}
      lead="AIGuard is a server-side checkpoint between an AI agent and the tools that can change real systems. It makes one deterministic decision at execution time, then records evidence you can verify.">
      <Link to="/login" className="btn-dark"><Play size={16} />Run the live demo<ArrowRight size={16} /></Link>
      <Link to="/platform" className="btn-ghost">See the platform</Link>
    </PublicHero>

    <section className="mx-auto w-full max-w-[1280px] px-5 py-16 lg:px-8">
      <div className="grid gap-6 lg:grid-cols-3">
        {STEPS.map((s, i) => (
          <motion.article key={s.n} {...M} transition={{ ...M.transition, delay: i * 0.08 }} className="relative flex flex-col gap-4 rounded-2xl border border-light-outline-variant bg-light-surface-container-lowest p-6 dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest">
            <div className="flex items-center justify-between">
              <span className={`flex h-12 w-12 items-center justify-center rounded-2xl text-white shadow-lg ${s.tone}`}><s.icon size={22} /></span>
              <span className="font-mono text-[11px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{s.n}</span>
            </div>
            <div><h2 className="font-title text-title-lg">{s.title}</h2><p className="mt-2 text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">{s.text}</p></div>
            <span className="chip mt-auto w-fit bg-light-surface-container font-mono !text-[10.5px] text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{s.chip}</span>
            {i < STEPS.length - 1 && <ArrowRight size={18} className="absolute -right-3 top-1/2 hidden -translate-y-1/2 text-light-outline-variant dark:text-dark-outline-variant lg:block" />}
          </motion.article>
        ))}
      </div>
    </section>

    <section className="border-y border-light-outline-variant bg-light-surface-container-lowest dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest">
      <div className="mx-auto grid w-full max-w-[1280px] gap-8 px-5 py-16 lg:grid-cols-12 lg:px-8">
        <motion.div {...M} className="lg:col-span-4">
          <span className="chip bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]"><Scale size={13} />Fixed precedence</span>
          <h2 className="mt-4 font-display text-[30px] font-semibold leading-[36px] tracking-[-.8px]">The first matching row wins. Nothing silently passes.</h2>
          <p className="mt-3 text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">The evaluator is code, not a prompt. Its order is documented, covered by automated scenarios and exposed in the console so a reviewer can see exactly which rule produced a decision.</p>
          <Link to="/app/policies" className="mt-5 inline-flex items-center gap-1.5 font-label text-label-md text-light-primary hover:underline">Inspect the rules <ArrowRight size={15} /></Link>
        </motion.div>
        <div className="flex flex-col gap-2 lg:col-span-8">
          {PRECEDENCE.map(([n, rule, outcome, tone], i) => (
            <motion.div key={n} {...M} transition={{ ...M.transition, delay: i * 0.04 }} className="flex items-center gap-3 rounded-xl border border-light-outline-variant bg-light-surface px-3.5 py-3 dark:border-dark-outline-variant dark:bg-dark-surface">
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-charcoal font-mono text-[11px] text-white dark:bg-dark-secondary dark:text-dark-on-secondary">{n}</span>
              <span className="flex-1 text-body-sm">{rule}</span>
              <span className={`chip shrink-0 ${TONE[tone]}`}>{outcome}</span>
            </motion.div>
          ))}
          <p className="mt-1 flex items-start gap-1.5 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><ArrowDown size={13} className="mt-0.5 shrink-0" />The gateway never asks a language model whether an action is allowed.</p>
        </div>
      </div>
    </section>

    <section className="mx-auto w-full max-w-[1280px] px-5 py-16 lg:px-8">
      <motion.div {...M} className="max-w-2xl">
        <span className="chip bg-[#DDF4FB] text-[#006385] dark:bg-[#0B2F3B] dark:text-[#77D1FF]"><ShieldCheck size={13} />Three outcomes</span>
        <h2 className="mt-4 font-display text-[30px] font-semibold leading-[36px] tracking-[-.8px]">What happens next is never ambiguous.</h2>
      </motion.div>
      <div className="mt-8 grid gap-4 md:grid-cols-3">
        {[
          ['ALLOW', CheckCircle2, 'green', 'The protected tool runs exactly once, through the gateway. The invocation counter increases and the execution is appended to the audit chain.'],
          ['DENY', Ban, 'red', 'The request stops before the tool. The counter is unchanged — the strongest observable proof in this demo. The reason code names the rule that blocked it.'],
          ['REQUIRE_APPROVAL', Hourglass, 'amber', 'A pending approval is created with the exact argument hash and a 15-minute expiry. The tool waits for an authorized human; nothing runs in the background.'],
        ].map(([name, Icon, tone, desc], i) => (
          <motion.article key={name} {...M} transition={{ ...M.transition, delay: i * 0.07 }} className="rounded-2xl border border-light-outline-variant p-5 dark:border-dark-outline-variant">
            <span className={`flex h-10 w-10 items-center justify-center rounded-xl ${TONE[tone]}`}><Icon size={18} /></span>
            <h3 className="mt-3 font-title text-title-md">{name.replaceAll('_', ' ')}</h3>
            <p className="mt-1.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{desc}</p>
          </motion.article>
        ))}
      </div>
    </section>

    <section className="mx-auto w-full max-w-[1280px] px-5 pb-16 lg:px-8">
      <motion.div {...M} className="grid gap-6 rounded-2xl bg-charcoal p-7 text-white md:grid-cols-2 md:p-10">
        <div>
          <span className="chip border border-white/15 bg-white/[.07] text-white/80"><Fingerprint size={13} />Evidence, not vibes</span>
          <h2 className="mt-4 font-display text-[30px] font-semibold leading-[36px] tracking-[-.8px]">The audit chain is the receipt.</h2>
          <p className="mt-3 text-body-md text-white/60">Every decision, execution, approval, expiry, policy change and export is appended as an event. Each event stores the hash of the previous event plus its own canonical payload. Editing, removing or reordering one breaks verification.</p>
          <Link to="/app/audit" className="mt-5 inline-flex items-center gap-1.5 font-label text-label-md text-brand-coral hover:text-[#FF9A76]">Open the audit trail <ArrowRight size={15} /></Link>
        </div>
        <div className="flex flex-col gap-2">
          {[
            ['1', 'Hash each event', 'event_hash = SHA256(previous_hash + canonical_event)'],
            ['2', 'Verify in one call', 'Walk the chain, check sequence and both hashes.'],
            ['3', 'Export the bundle', 'JSON summary + full events; CSV for reviewers.'],
          ].map(([n, t, d]) => (
            <div key={n} className="flex items-start gap-3 rounded-xl border border-white/10 bg-white/[.05] p-3.5">
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-white/10 font-mono text-[11px]">{n}</span>
              <div><p className="font-label text-label-md">{t}</p><p className="mt-0.5 font-mono text-[10.5px] text-white/45">{d}</p></div>
            </div>
          ))}
        </div>
      </motion.div>
    </section>

    <section className="mx-auto w-full max-w-[1280px] px-5 pb-16 lg:px-8">
      <motion.div {...M} className="rounded-2xl border border-[#FDE68A] bg-[#FFFBEB] p-6 dark:border-[#713F12] dark:bg-[#2A2008]">
        <h2 className="flex items-center gap-2 font-title text-title-md text-[#92400E] dark:text-[#FDE047]"><AlertTriangle size={18} />The honest scope</h2>
        <div className="mt-3 grid gap-3 text-body-sm text-[#92400E]/90 dark:text-[#FDE047]/80 md:grid-cols-2">
          <ul className="flex list-disc flex-col gap-1.5 pl-4">
            <li>The demo tools are synthetic and local; no external system is connected.</li>
            <li>Persistence is a JSON file, not a production database.</li>
            <li>Custom policy drafts are versioned but not yet compiled into the evaluator.</li>
          </ul>
          <ul className="flex list-disc flex-col gap-1.5 pl-4">
            <li>The local hash chain is tamper-evident, not externally anchored.</li>
            <li>Arguments are minimally validated, not against full JSON Schema.</li>
            <li>SSO, SCIM and multi-organisation isolation are not implemented.</li>
          </ul>
        </div>
        <Link to="/platform" className="mt-4 inline-flex items-center gap-1.5 font-label text-label-md text-[#92400E] underline-offset-2 hover:underline dark:text-[#FDE047]">Read the full platform boundaries <ArrowRight size={14} /></Link>
      </motion.div>
    </section>

    <section className="mx-auto w-full max-w-[1280px] px-5 pb-20 lg:px-8">
      <motion.div {...M} className="flex flex-col items-center gap-4 rounded-[2rem] bg-gradient-to-br from-light-primary to-[#9A3412] px-6 py-12 text-center text-white">
        <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-white/15"><Terminal size={26} /></span>
        <h2 className="max-w-2xl text-balance font-display text-[30px] font-semibold leading-[36px] tracking-[-.8px] sm:text-[38px] sm:leading-[44px]">See the contrast in under a minute.</h2>
        <p className="max-w-xl text-white/75">Run an allowed read, then a blocked bulk export. The verdict changes; the invocation counter proves what actually happened.</p>
        <div className="flex flex-wrap justify-center gap-2.5">
          <Link to="/login" className="inline-flex items-center gap-2 rounded-full bg-white px-6 py-3 font-label text-label-md text-light-primary transition hover:scale-[1.02]">Open the demo console <ArrowRight size={16} /></Link>
          <Link to="/faq" className="inline-flex items-center gap-2 rounded-full border border-white/35 px-6 py-3 font-label text-label-md text-white transition hover:bg-white/10">Read the FAQ</Link>
        </div>
        <span className="inline-flex items-center gap-1.5 text-label-sm text-white/50"><Lock size={12} />Synthetic data · server-enforced roles · no credit card</span>
      </motion.div>
    </section>
  </>);
}
