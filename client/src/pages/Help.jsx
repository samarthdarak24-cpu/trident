import { useState } from 'react';
import { Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  CircleHelp, BookOpen, ShieldCheck, Ban, Hourglass, CheckCircle2, ArrowRight,
  FlaskConical, Scale, ScrollText, Bot, Wrench, Hourglass as HourglassIcon, KeyRound,
  Fingerprint, Lock, ChevronDown, Terminal, Users, Search, LifeBuoy, Play, FileText,
  AlertTriangle, Sparkles, Server, GitBranch, Activity,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { Page, PageHeader, Panel, StatCard, Notice, RoleNotice, ROLE_LABEL, fadeUp } from '../components/ui';

const GLOSSARY = [
  ['Agent', 'A registered AI worker (for example SupportBot). The gateway resolves it by name or ID on every request. Unknown or disabled agents are denied.', Bot, 'bg-[#DDF4FB] text-[#006385] dark:bg-[#0B2F3B] dark:text-[#77D1FF]'],
  ['Protected tool', 'A server-side function an agent wants to run — read a ticket, export records, change a credit limit. Tools are synthetic in this demo and callable only through the gateway.', Wrench, 'bg-[#F1EBFF] text-[#6D28D9] dark:bg-[#24183D] dark:text-[#C4B5FD]'],
  ['Action request', 'One attempt by an agent to call one tool with specific arguments. It stores the decision, matched policy, argument hash and status.', Play, 'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]'],
  ['Policy', 'A deterministic rule with fixed precedence. Core rules always apply; custom rules apply when enabled and given a tool/agent matcher or argument condition. DENY wins, then REQUIRE_APPROVAL, then ALLOW.', Scale, 'bg-[#FEF3C7] text-[#92400E] dark:bg-[#3B2A0A] dark:text-[#FCD34D]'],
  ['Approval', 'A paused sensitive action bound to the exact argument hash. It expires after 15 minutes, is consumed once, and is re-checked against current policy before execution.', HourglassIcon, 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]'],
  ['Invocation counter', 'A server-side count of how many times each synthetic tool actually ran. A DENY must leave it unchanged — that is the enforcement proof.', Activity, 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]'],
  ['Audit hash chain', 'Each event stores SHA-256(previous_hash + canonical_event). Editing, removing or reordering an event breaks verification. It is tamper-evident, not magic immutability.', Fingerprint, 'bg-[#EDE9FE] text-[#5B21B6] dark:bg-[#24183D] dark:text-[#C4B5FD]'],
  ['Idempotency key', 'An optional key on gateway execution. Repeating the same key returns the original request instead of executing the tool a second time.', KeyRound, 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant'],
];


const FAQS = [
  ['Where do I start?', 'Open the Gateway page, choose “Safe ticket read”, then press “Send through gateway”. Follow it to the verdict card and notice that the tool counter increased. Then choose “Bulk customer export” and run it — the verdict is DENY and the counter does not move. That contrast is the core of the product.'],
  ['Can I break something in the demo?', 'The tools are synthetic and local; no customer system is connected. You can safely create agents, toggle core policies, run the test lab and approve actions. Every change is recorded in the audit chain. The workspace can be reset by deleting server/data/store.json, which reseeds synthetic data.'],
  ['Why does the frontend not decide access?', 'The React app only renders what the API returns. Every protected route calls auth middleware and role middleware on the server. Typing an admin URL as an Analyst returns 403 from the API and an access-denied screen in the UI.'],
  ['What happens when an approval expires?', 'The approver receives 410, the request status becomes expired, and the tool is never called. The expiry event is written to the audit chain. The test lab proves this with the “Expired approval” scenario.'],
  ['What does “fail closed” mean?', 'If no rule matches — unknown agent, unknown tool, malformed arguments, missing assignment — the request is denied. There is no silent allow-by-default path.'],
  ['Is this production-ready?', 'No. This is an honest hackathon MVP: Express with a JSON store, synthetic tools, bcrypt demo passwords and a local hash chain. A production build needs a real database, secret management, externally anchored audit heads, full schema validation and an independent security review.'],
  ['What are the demo credentials?', 'admin@aiguard.demo, analyst@aiguard.demo and approver@aiguard.demo all use demo1234. One-click role buttons on the sign-in page call the demo-login endpoint, which is disabled in production unless explicitly allowed.'],
  ['Which checks are automated?', 'The server suite asserts that unauthenticated routes return 401, ALLOW invokes once, DENY leaves the counter unchanged, approvals execute once and reject replay, RBAC blocks analysts, and the audit chain verifies. The test lab adds persisted scenarios for replay, expiry and tamper detection.'],
];

const STEPS = {
  admin: [
    ['Register the identity', 'Agents → Register agent. Grant only the tools it needs.', Bot, '/app/agents'],
    ['Control the rules', 'Policies → test a rule, toggle a core rule, inspect version history.', Scale, '/app/policies'],
    ['Prove enforcement', 'Test lab → run the full suite. Check that DENY scenarios show zero invocation delta.', FlaskConical, '/app/tests'],
    ['Review the evidence', 'Audit → verify the chain, inspect a decision, export JSON or CSV.', ScrollText, '/app/audit'],
  ],
  analyst: [
    ['Investigate a decision', 'Gateway → filter by Blocked or Needs approval, then open a request to see arguments and policy.', Search, '/app/gateway'],
    ['Run the evidence suite', 'Test lab → run all scenarios or one category. Results persist with expected vs actual.', FlaskConical, '/app/tests'],
    ['Verify integrity', 'Audit → verify the hash chain, inspect an event, export the evidence bundle.', Fingerprint, '/app/audit'],
    ['Build the report', 'Reports → review decision mix, top denied tools and latency, then export.', FileText, '/app/reports'],
  ],
  approver: [
    ['Check the queue', 'Approval Centre → open the oldest pending request. Read the exact arguments, not a summary.', HourglassIcon, '/app/approvals'],
    ['Decide with a reason', 'Approve once or reject. A review reason of at least 3 characters is required and audited.', CheckCircle2, '/app/approvals'],
    ['Confirm the outcome', 'The timeline shows consumed vs executed. A replayed approval returns 409; an expired one returns 410.', ShieldCheck, '/app/approvals'],
    ['Stay in scope', 'You can read agents, tools, policies and audit evidence. Configuration and execution are outside your role.', Lock, '/app/settings'],
  ],
};

const DECISIONS = [
  ['ALLOW', 'Green', 'The tool executes exactly once through the gateway. The request is stored and the invocation counter increases.', CheckCircle2, 'bg-[#DCFCE7] text-[#14532D] dark:bg-[#0D2A19] dark:text-[#86EFAC]'],
  ['DENY', 'Red', 'The request is blocked before execution. The protected tool is never called and the counter is unchanged.', Ban, 'bg-[#FEE2E2] text-[#7F1D1D] dark:bg-[#3A1010] dark:text-[#FCA5A5]'],
  ['REQUIRE_APPROVAL', 'Amber', 'The request pauses. A pending approval is created with an expiry and argument hash; the tool waits for a human.', HourglassIcon, 'bg-[#FEF9C3] text-[#713F12] dark:bg-[#33270A] dark:text-[#FDE047]'],
];

export default function Help() {
  const { user } = useAuth();
  const role = user?.role || 'admin';
  const [faq, setFaq] = useState(0);
  const steps = STEPS[role] || STEPS.admin;

  return (<Page>
    <PageHeader icon={CircleHelp} title="Help & Glossary" toneName="violet"
      subtitle="A first-time guide to what AIGuard does, what every screen means, and exactly what this demo can and cannot prove."
      chips={[
        <span key="role" className={`chip ${role === 'admin' ? 'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]' : role === 'analyst' ? 'bg-[#DDF4FB] text-[#006385] dark:bg-[#0B2F3B] dark:text-[#77D1FF]' : 'bg-[#F1EBFF] text-[#6D28D9] dark:bg-[#24183D] dark:text-[#C4B5FD]'}`}><Users size={12} />{ROLE_LABEL[role]} guide</span>,
        <span key="time" className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">5-minute read</span>,
      ]}
      actions={<Link to="/app/gateway" className="btn-dark"><Play size={15} />Try the gateway</Link>} />

    <RoleNotice role={role}>
      {role === 'admin' && 'You can change configuration. Start with the gateway contrast below, then review the four admin steps.'}
      {role === 'analyst' && 'Your path is investigation: decisions, test evidence, chain verification and reports — no configuration.'}
      {role === 'approver' && 'Your path is the approval queue. Read the exact arguments, decide with a reason, and confirm what actually executed.'}
    </RoleNotice>

    <section className="grid gap-4 lg:grid-cols-3">
      {DECISIONS.map(([name, tone, desc, Icon, cls], i) => (
        <motion.article key={name} {...fadeUp} transition={{ delay: i * 0.05 }} className="card flex flex-col gap-2 p-4">
          <div className="flex items-center gap-2"><span className={`flex h-9 w-9 items-center justify-center rounded-xl ${cls}`}><Icon size={17} /></span><h2 className="font-title text-title-md">{name.replaceAll('_', ' ')}</h2><span className={`chip ml-auto ${cls}`}>{tone}</span></div>
          <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{desc}</p>
        </motion.article>
      ))}
    </section>

    <Panel icon={BookOpen} title={`Your path as ${ROLE_LABEL[role]}`} subtitle="Four concrete steps, with the page that does each one." delay={0.04}>
      <div className="grid gap-3 md:grid-cols-2">
        {steps.map(([title, desc, Icon, to], i) => (
          <Link key={title} to={to} className="group flex items-start gap-3 rounded-xl border border-light-outline-variant p-3.5 transition hover:-translate-y-0.5 hover:border-light-primary/40 hover:shadow-sm dark:border-dark-outline-variant">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-light-surface-container text-light-primary dark:bg-dark-surface-container dark:text-dark-primary"><Icon size={16} /></span>
            <div className="min-w-0 flex-1"><p className="font-label text-label-lg">{i + 1}. {title}</p><p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{desc}</p></div>
            <ArrowRight size={15} className="mt-1 shrink-0 text-light-on-surface-variant transition group-hover:translate-x-0.5 group-hover:text-light-primary" />
          </Link>
        ))}
      </div>
    </Panel>

    <Panel icon={Sparkles} title="The five-minute demo script" subtitle="The shortest honest path to understanding the product." delay={0.06}>
      <ol className="flex flex-col gap-2">
        {[
          ['Run a safe action', 'Gateway → “Safe ticket read” → Send through gateway. Read the verdict and note the tool counter (+1).', '/app/gateway'],
          ['Run a blocked action', 'Same page → “Bulk customer export” → Send. The verdict is DENY and the counter is unchanged. That is the product in one screen.', '/app/gateway'],
          ['Pause a sensitive action', 'Run “Credit-limit change”. A pending approval appears. Open the Approval Centre, read the exact arguments, approve with a reason — or reject.', '/app/approvals'],
          ['Prove it persists', 'Test lab → Run all. Then Audit → Verify chain. The decisions, approvals and suite run are all on the chain.', '/app/tests'],
        ].map(([title, desc, to], i) => (
          <li key={title} className="flex items-start gap-3 rounded-xl bg-light-surface-container-low p-3.5 dark:bg-dark-surface-container-low">
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-charcoal font-mono text-[11px] text-white dark:bg-dark-secondary dark:text-dark-on-secondary">{i + 1}</span>
            <div className="min-w-0 flex-1"><p className="font-label text-label-md">{title}</p><p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{desc}</p></div>
            <Link to={to} className="shrink-0 self-center text-label-sm font-label text-light-primary hover:underline">Open</Link>
          </li>
        ))}
      </ol>
    </Panel>

    <Panel icon={BookOpen} title="Glossary" subtitle="The words used across the console, in plain language." delay={0.08}>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {GLOSSARY.map(([term, desc, Icon, tone]) => (
          <div key={term} className="rounded-xl border border-light-outline-variant p-3.5 dark:border-dark-outline-variant">
            <span className={`flex h-8 w-8 items-center justify-center rounded-xl ${tone}`}><Icon size={15} /></span>
            <p className="mt-2 font-label text-label-lg">{term}</p>
            <p className="mt-0.5 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{desc}</p>
          </div>
        ))}
      </div>
    </Panel>

    <div className="grid gap-4 lg:grid-cols-12">
      <Panel icon={Terminal} title="Run it locally" subtitle="Ports 8000 (web) and 9000 (API) — never the farmer project on 5173." className="lg:col-span-7" delay={0.1}>
        <div className="flex flex-col gap-2">
          {[
            ['Install once from the repository root', 'npm install && npm install --prefix server && npm install --prefix client'],
            ['Start the API (port 9000)', 'npm run dev --prefix server'],
            ['Start the web app (port 8000)', 'npm run dev --prefix client'],
            ['Run the automated server suite', 'npm test --prefix server'],
            ['Production build check', 'npm run build --prefix client'],
          ].map(([label, cmd]) => (
            <div key={label} className="rounded-xl bg-light-surface-container-low px-3.5 py-2.5 dark:bg-dark-surface-container-low">
              <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{label}</p>
              <code className="mt-0.5 block overflow-x-auto whitespace-nowrap font-mono text-[11.5px] text-light-primary dark:text-dark-primary">{cmd}</code>
            </div>
          ))}
        </div>
        <Notice toneName="info" className="mt-3">The JSON store lives at server/data/store.json. Delete it to reseed the demo. The API sets an HttpOnly session cookie; Vite proxies /api to port 9000.</Notice>
      </Panel>

      <Panel icon={AlertTriangle} title="Honest limitations" subtitle="Read this before quoting the demo." className="lg:col-span-5" delay={0.12}>
        <ul className="flex flex-col gap-2">
          {[
            'JSON file persistence, not PostgreSQL. Single-process only.',
            'Synthetic tools and records; no external system is connected.',
            'Custom policies are stored/versioned but only core rules drive enforcement.',
            'Minimal argument validation, not full JSON Schema.',
            'Hash chain is local; production must anchor the head externally.',
            'Demo passwords are seeded; demo login is blocked in production by default.',
            'No SSO, SCIM, multi-tenant isolation or role customisation yet.',
          ].map((l) => <li key={l} className="flex items-start gap-2 text-body-sm"><Ban size={13} className="mt-0.5 shrink-0 text-light-error dark:text-dark-error" />{l}</li>)}
        </ul>
      </Panel>
    </div>

    <motion.section {...fadeUp} transition={{ delay: 0.14 }} className="card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-light-outline-variant px-5 py-3.5 dark:border-dark-outline-variant">
        <h2 className="flex items-center gap-2 font-title text-title-md"><LifeBuoy size={16} className="text-light-primary" />Straight answers</h2>
        <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">No marketing claims</span>
      </div>
      <div className="flex flex-col">
        {FAQS.map(([q, a], i) => (
          <div key={q} className="border-b border-light-outline-variant last:border-0 dark:border-dark-outline-variant">
            <button onClick={() => setFaq(faq === i ? -1 : i)} className="flex w-full items-center justify-between gap-3 px-5 py-3.5 text-left transition hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low">
              <span className="font-label text-label-lg">{q}</span>
              <ChevronDown size={17} className={`shrink-0 text-light-on-surface-variant transition ${faq === i ? 'rotate-180 text-light-primary' : ''}`} />
            </button>
            <AnimatePresence initial={false}>
              {faq === i && (
                <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.25 }} className="overflow-hidden">
                  <p className="px-5 pb-4 text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">{a}</p>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        ))}
      </div>
    </motion.section>

    <div className="card flex flex-col items-start justify-between gap-4 p-5 sm:flex-row sm:items-center">
      <div className="flex items-center gap-3">
        <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-[#E55A31] to-[#9A3412] text-white"><ShieldCheck size={20} /></span>
        <div><p className="font-title text-title-md">Still unsure where to look?</p><p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">The Gateway contrast (allowed vs blocked) answers most first questions.</p></div>
      </div>
      <div className="flex flex-wrap gap-2">
        <Link to="/app/gateway" className="btn-ghost"><FlaskConical size={15} />Open gateway</Link>
        <Link to="/app/settings" className="btn-dark"><Server size={15} />System & session</Link>
      </div>
    </div>
  </Page>);
}
