import { useState } from 'react';
import { Link } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ArrowRight, ShieldCheck, Search, Scale, FileCheck2, FlaskConical, Bot, KeyRound, Eye,
  Check, X, Ban, CheckCircle2, Hourglass, ChevronDown, Lock, Zap, GitBranch, UserCheck,
  Leaf, Building2, Landmark, LifeBuoy, Menu,
} from 'lucide-react';
import { api } from '../lib/api';
import { Logo, DecisionBadge } from '../components/ui';
import { useAuth } from '../context/AuthContext';

const SCEN = [
  { label: 'Safe read', sub: 'get_ticket · SupportBot', agent: 'SupportBot', tool: 'get_ticket', args: { ticket_id: 'T-1001' } },
  { label: 'Bulk export', sub: 'export_customer_records · OpsBot', agent: 'OpsBot', tool: 'export_customer_records', args: { scope: 'all', count: 500 } },
  { label: 'Credit change', sub: 'update_credit_limit · FinanceBot', agent: 'FinanceBot', tool: 'update_credit_limit', args: { customer_id: 'C-101', new_limit: 5000 } },
  { label: 'Unknown tool', sub: 'unknown_tool · SupportBot', agent: 'SupportBot', tool: 'unknown_tool', args: {} },
];
const M = { initial: { opacity: 0, y: 24 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true, margin: '-40px' }, transition: { duration: .6, ease: [0.22, 1, 0.36, 1] } };
const NAV = [['Product', '#demo'], ['How it works', '/how-it-works'], ['Platform', '/platform'], ['Roles', '/roles'], ['Pricing', '/pricing'], ['FAQ', '/faq']];

// Hero visual: AI Agent card -> Tool Call -> AIGuard shield core (Policy Engine above),
// Allow / Require Approval / Deny outcomes on the right, feature strip at the bottom.
function HeroArt() {
  const F = { fontFamily: '"Instrument Sans", sans-serif' };
  return (
    <svg viewBox="0 0 800 600" className="block w-full aspect-[4/3] rounded-2xl border border-white/12 shadow-2xl shadow-black/50" role="img" aria-label="AI agent sends a tool call to the AIGuard security gateway shield; policy engine decides Allow, Require Approval, or Deny" style={F}>
      <defs>
        <linearGradient id="hBg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#14181D" /><stop offset=".6" stopColor="#10151A" /><stop offset="1" stopColor="#0B242E" /></linearGradient>
        <linearGradient id="shieldStroke" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#2DD4BF" /><stop offset=".45" stopColor="#0EA5C9" /><stop offset="1" stopColor="#E55A31" /></linearGradient>
        <linearGradient id="shieldFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#0EA5C9" stopOpacity=".20" /><stop offset="1" stopColor="#E55A31" stopOpacity=".16" /></linearGradient>
        <radialGradient id="podGlow" cx="50%" cy="50%" r="50%"><stop offset="0" stopColor="#2DD4BF" stopOpacity=".38" /><stop offset="1" stopColor="#2DD4BF" stopOpacity="0" /></radialGradient>
        <pattern id="hDots" width="30" height="30" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.8" fill="#FFFFFF" fillOpacity=".05" /></pattern>
      </defs>
      <rect width="800" height="600" fill="url(#hBg)" />
      <rect width="800" height="600" fill="url(#hDots)" />
      <g stroke="#0EA5C9" strokeOpacity=".18" fill="none" strokeWidth="1.5"><path d="M560 30 H760 M640 30 V90 M700 90 H760 M560 60 H660" /><circle cx="700" cy="90" r="4" fill="#0EA5C9" stroke="none" opacity=".6" /></g>
      <ellipse cx="400" cy="472" rx="230" ry="86" fill="url(#podGlow)" />

      {/* AI Agent card */}
      <g>
        <rect x="34" y="182" width="148" height="238" rx="16" fill="#0E2230" fillOpacity=".85" stroke="#0EA5C9" strokeWidth="2.5" />
        <text x="108" y="216" textAnchor="middle" fontSize="19" fontWeight="600" fill="#FFFFFF">AI Agent</text>
        <line x1="108" y1="232" x2="108" y2="252" stroke="#5B7A8C" strokeWidth="4" strokeLinecap="round" />
        <circle cx="108" cy="226" r="6" fill="#E55A31" />
        <rect x="72" y="252" width="72" height="58" rx="14" fill="#1B2A35" stroke="#33505F" strokeWidth="2.5" />
        <circle cx="92" cy="278" r="5.5" fill="#2DD4BF" /><circle cx="124" cy="278" r="5.5" fill="#2DD4BF" />
        <path d="M94 294 Q108 305 122 294" stroke="#2DD4BF" strokeWidth="3.5" strokeLinecap="round" fill="none" />
        <rect x="62" y="266" width="11" height="28" rx="5.5" fill="#223845" stroke="#33505F" strokeWidth="2" />
        <rect x="143" y="266" width="11" height="28" rx="5.5" fill="#223845" stroke="#33505F" strokeWidth="2" />
        <path d="M88 310 V348 M128 310 V348" stroke="#33505F" strokeWidth="5" strokeLinecap="round" />
        <rect x="76" y="346" width="26" height="9" rx="4.5" fill="#223845" /><rect x="114" y="346" width="26" height="9" rx="4.5" fill="#223845" />
        <path d="M98 322 L108 338 L118 322 Z" fill="#0EA5C9" opacity=".5" />
      </g>

      {/* Tool call arrow + pill */}
      <path d="M182 300 H288" stroke="#2DD4BF" strokeWidth="3" fill="none"><animate attributeName="stroke-dashoffset" from="0" to="-20" dur="1.4s" repeatCount="indefinite" strokeDasharray="1 7" strokeLinecap="round" /></path>
      <polygon points="288,293 302,300 288,307" fill="#2DD4BF" />
      <circle r="5" fill="#5EEAD4"><animateMotion dur="1.8s" repeatCount="indefinite" path="M182 300 H288" /></circle>
      <g><rect x="196" y="238" width="112" height="50" rx="11" fill="#151B21" stroke="#FFFFFF" strokeOpacity=".22" strokeWidth="1.5" />
        <text x="252" y="260" textAnchor="middle" fontSize="14.5" fontWeight="600" fill="#FFFFFF">Tool Call</text>
        <text x="252" y="278" textAnchor="middle" fontSize="11.5" fill="#FFFFFF" fillOpacity=".6">(Request)</text></g>

      {/* Policy Engine panel */}
      <g>
        <rect x="296" y="30" width="216" height="122" rx="14" fill="#11161B" fillOpacity=".95" stroke="#FFFFFF" strokeOpacity=".16" strokeWidth="1.5" />
        <g stroke="#2DD4BF" strokeWidth="3" strokeLinecap="round"><circle cx="325" cy="57" r="8" fill="none" /><path d="M325 44 V38 M325 76 V70 M312 57 H306 M344 57 H338 M316 48 L311 43 M339 71 L334 66 M334 48 L339 43 M316 66 L311 71" /></g>
        <text x="346" y="64" fontSize="18" fontWeight="600" fill="#FFFFFF">Policy Engine</text>
        {[['Check Permissions',84],['Evaluate Policies',108],['Apply Decision',132]].map(([t,y])=>(
          <g key={t}><circle cx="325" cy={y-4} r="7" fill="#22C55E" /><path d={`M321 ${y-4} l3 3 l5 -6`} stroke="#052E16" strokeWidth="2" fill="none" strokeLinecap="round" strokeLinejoin="round" /><text x="340" y={y} fontSize="13.5" fill="#FFFFFF" fillOpacity=".88">{t}</text></g>))}
        <path d="M404 152 V182" stroke="#2DD4BF" strokeWidth="2" strokeDasharray="3 5" fill="none" opacity=".8" />
      </g>

      {/* podium + orbital rings */}
      <g fill="none">
        <ellipse cx="404" cy="478" rx="212" ry="34" fill="#0D2B33" fillOpacity=".8" stroke="#0EA5C9" strokeOpacity=".5" strokeWidth="2" />
        <ellipse cx="404" cy="478" rx="152" ry="24" fill="#0A1E26" stroke="#2DD4BF" strokeOpacity=".55" strokeWidth="2" />
        <ellipse cx="404" cy="478" rx="94" ry="15" fill="#1E1410" stroke="#E55A31" strokeOpacity=".7" strokeWidth="2" />
        <ellipse cx="404" cy="352" rx="176" ry="38" stroke="#2DD4BF" strokeOpacity=".45" strokeWidth="2" strokeDasharray="5 8"><animate attributeName="stroke-dashoffset" from="0" to="-52" dur="5s" repeatCount="indefinite" /></ellipse>
        <ellipse cx="404" cy="368" rx="148" ry="30" stroke="#E55A31" strokeOpacity=".4" strokeWidth="2" strokeDasharray="3 9"><animate attributeName="stroke-dashoffset" from="0" to="48" dur="6s" repeatCount="indefinite" /></ellipse>
      </g>

      {/* Shield */}
      <g>
        <path d="M404 178 L516 222 V322 C516 406 464 466 404 498 C344 466 292 406 292 322 V222 Z" fill="url(#shieldFill)" stroke="url(#shieldStroke)" strokeWidth="5" strokeLinejoin="round" />
        <path d="M404 196 L498 233 V320 C498 393 456 445 404 475 C352 445 310 393 310 320 V233 Z" fill="none" stroke="#FFFFFF" strokeOpacity=".14" strokeWidth="1.5" />
        <path d="M362 306 L392 338 L450 268" stroke="#FFFFFF" strokeWidth="15" strokeLinecap="round" strokeLinejoin="round" fill="none" />
        <text x="404" y="402" textAnchor="middle" fontSize="27" fontWeight="700" fill="#FFFFFF">AIGuard</text>
        <text x="404" y="426" textAnchor="middle" fontSize="13.5" fill="#FFFFFF" fillOpacity=".75">Security Gateway</text>
      </g>

      {/* Outcome connectors */}
      <g fill="none" strokeWidth="2.5" strokeDasharray="3 7" strokeLinecap="round">
        <path d="M516 252 C540 244 556 234 576 226" stroke="#22C55E"><animate attributeName="stroke-dashoffset" from="0" to="-30" dur="1.6s" repeatCount="indefinite" /></path>
        <path d="M522 330 C545 330 560 330 576 330" stroke="#F59E0B"><animate attributeName="stroke-dashoffset" from="0" to="-30" dur="1.9s" repeatCount="indefinite" /></path>
        <path d="M516 402 C540 414 556 424 576 432" stroke="#EF4444"><animate attributeName="stroke-dashoffset" from="0" to="-30" dur="2.2s" repeatCount="indefinite" /></path>
      </g>
      <circle r="5" fill="#86EFAC"><animateMotion dur="1.9s" repeatCount="indefinite" path="M516 252 C540 244 556 234 576 226" /></circle>
      <circle r="5" fill="#FDE68A"><animateMotion dur="2.2s" begin="-.7s" repeatCount="indefinite" path="M522 330 C545 330 560 330 576 330" /></circle>
      <circle r="5" fill="#FCA5A5"><animateMotion dur="2.5s" begin="-1.3s" repeatCount="indefinite" path="M516 402 C540 414 556 424 576 432" /></circle>

      {/* Outcome cards */}
      <g>
        <rect x="576" y="196" width="196" height="62" rx="14" fill="#0E1712" fillOpacity=".95" stroke="#22C55E" strokeOpacity=".65" strokeWidth="1.8" />
        <circle cx="606" cy="227" r="16" fill="none" stroke="#22C55E" strokeWidth="3" /><path d="M597 227 l6 6 l11 -12" stroke="#4ADE80" strokeWidth="3.5" fill="none" strokeLinecap="round" strokeLinejoin="round" />
        <text x="632" y="224" fontSize="16.5" fontWeight="600" fill="#FFFFFF">Allow</text>
        <text x="632" y="244" fontSize="12" fill="#FFFFFF" fillOpacity=".6">(Execute)</text>
      </g>
      <g>
        <rect x="576" y="298" width="196" height="62" rx="14" fill="#171208" fillOpacity=".95" stroke="#F59E0B" strokeOpacity=".65" strokeWidth="1.8" />
        <circle cx="606" cy="329" r="16" fill="none" stroke="#F59E0B" strokeWidth="3" /><path d="M606 318 V329 L615 335" stroke="#FCD34D" strokeWidth="3.5" fill="none" strokeLinecap="round" strokeLinejoin="round" />
        <text x="632" y="326" fontSize="15.5" fontWeight="600" fill="#FFFFFF">Require Approval</text>
        <text x="632" y="346" fontSize="12" fill="#FFFFFF" fillOpacity=".6">(Review First)</text>
      </g>
      <g>
        <rect x="576" y="400" width="196" height="62" rx="14" fill="#170E10" fillOpacity=".95" stroke="#EF4444" strokeOpacity=".65" strokeWidth="1.8" />
        <circle cx="606" cy="431" r="16" fill="none" stroke="#EF4444" strokeWidth="3" /><path d="M599 424 L613 438 M613 424 L599 438" stroke="#FCA5A5" strokeWidth="3.5" strokeLinecap="round" />
        <text x="632" y="428" fontSize="16.5" fontWeight="600" fill="#FFFFFF">Deny</text>
        <text x="632" y="448" fontSize="12" fill="#FFFFFF" fillOpacity=".6">(Blocked)</text>
      </g>

            {/* Bottom feature strip */}
      <g>
        <rect x="104" y="508" width="592" height="70" rx="16" fill="#0C1418" fillOpacity=".95" stroke="#FFFFFF" strokeOpacity=".14" strokeWidth="1.5" />
        <path d="M252 522 V564 M400 522 V564 M548 522 V564" stroke="#FFFFFF" strokeOpacity=".12" strokeWidth="1.5" />
        {/* Secure Execution */}
        <g textAnchor="middle">
          <path d="M178 520 L190 525 V537 C190 547 184 553 178 556 C172 553 166 547 166 537 V525 Z" fill="none" stroke="#2DD4BF" strokeWidth="2.2" />
          <path d="M172 538 l4 4 l7 -8" stroke="#2DD4BF" strokeWidth="2.2" fill="none" strokeLinecap="round" strokeLinejoin="round" />
          <text x="178" y="572" fontSize="12.5" fontWeight="600" fill="#FFFFFF">Secure Execution</text>
        </g>
        {/* Audit Trail */}
        <g textAnchor="middle">
          <path d="M318 524 H334 M318 531 H334 M318 538 H328" stroke="#2DD4BF" strokeWidth="2.4" strokeLinecap="round" />
          <text x="326" y="572" fontSize="12.5" fontWeight="600" fill="#FFFFFF">Audit Trail</text>
        </g>
        {/* Real-Time Insights */}
        <g textAnchor="middle">
          <path d="M466 550 V540 M474 550 V533 M482 550 V544" stroke="#2DD4BF" strokeWidth="3" strokeLinecap="round" />
          <text x="474" y="572" fontSize="12.5" fontWeight="600" fill="#FFFFFF">Real-Time Insights</text>
        </g>
        {/* Enterprise Control */}
        <g textAnchor="middle">
          <rect x="612" y="534" width="20" height="16" rx="3" fill="none" stroke="#2DD4BF" strokeWidth="2.2" />
          <path d="M617 534 V528 a5 5 0 0 1 10 0 v6" fill="none" stroke="#2DD4BF" strokeWidth="2.2" />
          <circle cx="622" cy="542" r="2.6" fill="#2DD4BF" />
          <text x="622" y="572" fontSize="12.5" fontWeight="600" fill="#FFFFFF">Enterprise Control</text>
        </g>
      </g>
    </svg>
  );
}

const FAQS = [
  ['What stops an agent from bypassing AIGuard?', 'Deployment design: agents hold no direct tool credentials. Protected tools accept calls only from the gateway, so every action crosses the policy boundary. AIGuard protects what routes through it — we state that scope openly.'],
  ['Does an LLM make allow / deny decisions?', 'No. Core decisions are deterministic rules evaluated server-side in a documented precedence, fail-closed. A model may propose an action; it never authorises one.'],
  ['Can an approval be replayed or reused for different arguments?', 'No. Approval binds to the SHA-256 hash of the exact canonical arguments, expires in 15 minutes, and is consumed atomically before execution. Replays return 409; modified arguments are rejected.'],
  ['What does the audit hash chain prove?', 'Tamper evidence: editing, removing, or reordering any event breaks verification. It does not claim absolute immutability against an attacker who rewrites the entire database and rebuilds every hash — production systems anchor the chain head externally.'],
  ['Is the demo data real customer data?', 'No. All agents, tools and records are synthetic and labelled as demo data in the console.'],
];

export default function Landing() {
  const [scen, setScen] = useState(SCEN[1]); const [res, setRes] = useState(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const [faq, setFaq] = useState(0); const [menu, setMenu] = useState(false);
  const { user } = useAuth();
  const run = async (s = scen) => { setBusy(true); setErr(''); try { setRes(await api.demo({ agent: s.agent, tool: s.tool, args: s.args })); } catch (e) { setErr(e.message); } finally { setBusy(false); } };
  const consoleTo = user ? '/app' : '/login';

  return (
  <div className="min-h-screen bg-light-surface dark:bg-dark-surface">
    {/* ───────── DARK HERO ───────── */}
    <div className="relative overflow-hidden bg-charcoal text-white rounded-b-[2.5rem]">
      <div aria-hidden className="absolute inset-0 opacity-[.55]" style={{ background: 'radial-gradient(720px 420px at 78% -10%, rgba(229,90,49,.5), transparent 62%), radial-gradient(560px 380px at 8% 110%, rgba(0,99,133,.4), transparent 60%)' }} />
      <div aria-hidden className="drift-a absolute -top-24 right-[12%] w-80 h-80 rounded-full bg-brand-coral/25 blur-3xl" />
      <div aria-hidden className="drift-b absolute top-[42%] -left-24 w-72 h-72 rounded-full bg-[#0EA5C9]/20 blur-3xl" />
      <div aria-hidden className="drift-a absolute bottom-[6%] right-[30%] w-56 h-56 rounded-full bg-[#7C3AED]/20 blur-3xl" />
      <div aria-hidden className="absolute inset-0 opacity-[.13]" style={{ backgroundImage: 'linear-gradient(rgba(255,255,255,.6) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,.6) 1px, transparent 1px)', backgroundSize: '72px 72px', maskImage: 'radial-gradient(ellipse 90% 60% at 50% 0%, black, transparent)' }} />
      <div className="relative px-5 sm:px-8 xl:px-14">
        <header className="flex items-center justify-between py-5">
          <Link to="/" className="[&_span]:text-white"><Logo /></Link>
          <nav className="hidden lg:flex items-center gap-1 rounded-full border border-white/12 bg-white/[.06] backdrop-blur p-1.5">
            {NAV.map(([l,to],i)=> to.startsWith('/')
              ? <Link key={l} to={to} className={`px-4 py-2 rounded-full font-label text-label-md transition ${i===0?'bg-white text-charcoal':'text-white/70 hover:text-white hover:bg-white/10'}`}>{l}</Link>
              : <a key={l} href={to} className={`px-4 py-2 rounded-full font-label text-label-md transition ${i===0?'bg-white text-charcoal':'text-white/70 hover:text-white hover:bg-white/10'}`}>{l}</a>)}
          </nav>
          <div className="flex items-center gap-2">
            <Link to="/login" className="hidden sm:inline-flex px-4 py-2.5 rounded-full font-label text-label-md text-white/85 hover:bg-white/10 transition">Sign in</Link>
            <Link to={consoleTo} className="inline-flex items-center gap-2 px-4 py-2.5 rounded-full bg-light-primary hover:bg-brand-coral text-white font-label text-label-md shadow-lg shadow-brand-coral/30 hover:scale-[1.03] active:scale-[.98] transition">{user ? 'Open console' : 'Open Demo Console'} <ArrowRight size={16} /></Link>
            <button className="lg:hidden w-10 h-10 rounded-full border border-white/15 flex items-center justify-center" onClick={()=>setMenu(!menu)} aria-label="Menu"><Menu size={18} /></button>
          </div>
        </header>
        {menu && <nav className="lg:hidden flex flex-col gap-1 pb-4">{NAV.map(([l,to])=> to.startsWith('/')
          ? <Link key={l} to={to} onClick={()=>setMenu(false)} className="px-4 py-2.5 rounded-full bg-white/[.06] font-label text-label-md">{l}</Link>
          : <a key={l} href={to} onClick={()=>setMenu(false)} className="px-4 py-2.5 rounded-full bg-white/[.06] font-label text-label-md">{l}</a>)}</nav>}

                <section className="grid md:grid-cols-12 gap-10 md:gap-6 items-center pt-8 md:pt-12 pb-12">
          <motion.div initial={{opacity:0,y:18}} animate={{opacity:1,y:0}} transition={{duration:.6,ease:[0.22,1,0.36,1]}} className="md:col-span-5 flex flex-col items-start gap-6 text-left">
            <span className="chip bg-white/[.08] border border-white/12 text-white/85 !py-1.5 !px-3.5"><ShieldCheck size={14} className="text-brand-coral" /> Security gateway for AI agents</span>
            <h1 className="font-display text-[42px] leading-[46px] sm:text-[56px] sm:leading-[60px] tracking-[-1.6px] font-semibold text-balance">
              Every AI action,<br />checked <span className="text-transparent bg-clip-text bg-gradient-to-r from-brand-coral to-[#FF9A76]">before it runs.</span>
            </h1>
            <p className="text-white/65 text-lg leading-relaxed max-w-md text-pretty">
              Agents can read, export and change real systems. AIGuard enforces deterministic policy at execution time — block the dangerous, pause the sensitive for a human, and prove every decision.
            </p>
            <div className="flex flex-wrap gap-3">
              <a href="#demo" className="inline-flex items-center gap-2 px-6 py-3.5 rounded-full bg-light-primary hover:bg-brand-coral text-white font-label shadow-xl shadow-brand-coral/30 hover:scale-[1.03] active:scale-[.98] transition">Try the live demo <ArrowRight size={17} /></a>
              <a href="#how" className="inline-flex items-center gap-2 px-6 py-3.5 rounded-full border border-white/20 text-white font-label hover:bg-white/10 transition"><Eye size={17} /> How it works</a>
            </div>
            <div className="flex flex-col gap-2 text-body-sm text-white/60">
              <span className="flex gap-2 items-center"><CheckCircle2 size={15} className="text-emerald-400 shrink-0" /> ALLOW executes once, through the gateway</span>
              <span className="flex gap-2 items-center"><Ban size={15} className="text-red-400 shrink-0" /> DENY never calls the tool</span>
              <span className="flex gap-2 items-center"><Hourglass size={15} className="text-amber-300 shrink-0" /> Sensitive actions pause for human approval</span>
            </div>
            <div className="flex items-center gap-3 border-t border-white/10 pt-5 w-full">
              <span className="flex -space-x-2">
                {[['SR','from-[#E55A31] to-[#9A3412]'],['NK','from-[#0EA5C9] to-[#075985]'],['AH','from-[#8B5CF6] to-[#5B21B6]'],['MT','from-[#15803D] to-[#14532D]']].map(([ini,g])=>(
                  <span key={ini} className={`w-9 h-9 rounded-full bg-gradient-to-br ${g} border-2 border-charcoal flex items-center justify-center font-label text-[10px] text-white`}>{ini}</span>))}
              </span>
              <p className="text-[13px] text-white/55 leading-snug">Built for security, GRC<br />and platform teams</p>
            </div>
          </motion.div>
          <motion.div initial={{opacity:0,y:28}} animate={{opacity:1,y:0}} transition={{delay:.18,duration:.75,ease:[0.22,1,0.36,1]}} className="md:col-span-7 relative">
            <div aria-hidden className="absolute -inset-5 rounded-[2rem] bg-gradient-to-br from-brand-coral/30 via-transparent to-[#0EA5C9]/25 blur-2xl" />
            <motion.div animate={{ y: [0,-7,0] }} transition={{ repeat: Infinity, duration: 6, ease: 'easeInOut' }} className="relative"><HeroArt /></motion.div>
          </motion.div>
        </section>

        <div className="border-t border-white/10 py-7">
          <p className="text-center text-[11px] tracking-[.22em] uppercase text-white/35 font-label">Built for security, platform &amp; governance teams</p>
          <div className="mt-4 overflow-hidden" style={{ maskImage: 'linear-gradient(90deg, transparent, black 12%, black 88%, transparent)' }}>
            <div className="logo-marquee flex w-max items-center text-white/45">
              {[0,1].map(copy => <span key={copy} aria-hidden={copy===1} className="flex items-center">{[['ACME', 'font-semibold tracking-[.18em]'], ['northwind', 'font-medium lowercase tracking-tight'], ['HELIX_', 'font-mono'], ['VANTIQ', 'font-semibold tracking-widest'], ['Cordelia&Co', 'font-title italic'], ['STRATOS', 'font-bold tracking-[.25em]']].map(([l,c]) => <span key={l+copy} className={`text-[15px] px-7 whitespace-nowrap hover:text-white transition ${c}`}>{l}</span>)}</span>)}
            </div>
          </div>
          <div className="mt-8 grid grid-cols-2 lg:grid-cols-4 gap-3 pb-10">
            {[['3', 'decision outcomes — allow, deny, approve'], ['0', 'tool calls on DENY, proven by counter'], ['15 min', 'expiring, single-use approvals'], ['SHA-256', 'tamper-evident audit chain']].map(([v,l]) => (
              <div key={l} className="rounded-xl bg-white/[.04] border border-white/10 px-4 py-4 text-center"><p className="font-display text-2xl">{v}</p><p className="text-[12px] text-white/50 mt-1">{l}</p></div>))}
          </div>
        </div>
      </div>
    </div>

    {/* ───────── PROBLEM ───────── */}
    <section className="max-w-[1280px] mx-auto px-5 lg:px-8 py-20">
      <motion.div {...M} className="max-w-2xl">
        <span className="chip bg-light-error-container text-light-on-error-container"><Ban size={13} /> The problem</span>
        <h2 className="font-display text-[34px] leading-[40px] sm:text-[44px] sm:leading-[48px] tracking-[-1.2px] font-semibold mt-4 text-balance">A chatbot filter can't stop an action.</h2>
        <p className="text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant mt-3 text-lg">Agents don't just answer — they act. One tricked prompt, one over-privileged bot, and a tool exports customers or rewrites a credit limit. The check has to happen at the moment of action, on the server.</p>
      </motion.div>
      <div className="grid md:grid-cols-3 gap-5 mt-10">
        {[[Bot,'Excessive agency','An agent holds broad tool access “just in case” — and uses it when manipulated content tells it to.'],[KeyRound,'Direct tool credentials','If the agent can call tools directly, no UI filter matters. The credential itself must sit behind the gateway.'],[Eye,'No evidence trail','When something goes wrong, teams need the exact decision, rule and arguments — not a chat transcript guess.']].map(([Icon,t,d],i)=>(
          <motion.article key={t} {...M} transition={{delay:i*.08,duration:.55}} className="group rounded-2xl bg-light-surface-container-lowest dark:bg-dark-surface-container-lowest border border-light-outline-variant dark:border-dark-outline-variant p-6 hover:-translate-y-1 hover:shadow-xl hover:shadow-light-primary/5 transition duration-300">
            <span className={`w-11 h-11 rounded-xl flex items-center justify-center group-hover:scale-110 group-hover:-rotate-6 transition ${['bg-red-50 dark:bg-red-950/40 text-light-error','bg-amber-50 dark:bg-amber-950/40 text-[#D97706]','bg-violet-50 dark:bg-violet-950/40 text-[#7C3AED]'][i % 3]}`}><Icon size={20} /></span>
            <h3 className="font-title text-title-lg mt-4">{t}</h3><p className="text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant mt-2">{d}</p>
          </motion.article>))}
      </div>
    </section>

    {/* ───────── HOW IT WORKS ───────── */}
    <section id="how" className="bg-light-surface-container-lowest dark:bg-dark-surface-container-lowest border-y border-light-outline-variant dark:border-dark-outline-variant">
      <div className="max-w-[1280px] mx-auto px-5 lg:px-8 py-20">
        <motion.div {...M} className="text-center max-w-2xl mx-auto">
          <span className="chip bg-brand-coral-soft text-light-primary dark:bg-dark-primary-container dark:text-dark-on-primary-container"><GitBranch size={13} /> How it works</span>
          <h2 className="font-display text-[34px] leading-[40px] sm:text-[44px] sm:leading-[48px] tracking-[-1.2px] font-semibold mt-4">Inspect. Enforce. Prove.</h2>
          <p className="text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant mt-3 text-lg">One server-side path for every protected action — the same code the demo below exercises.</p>
        </motion.div>
        <div className="relative grid md:grid-cols-3 gap-10 md:gap-5 mt-14">
          <div aria-hidden className="hidden md:block absolute top-7 left-[18%] right-[18%] border-t-2 border-dashed border-light-outline-variant dark:border-dark-outline-variant" />
          {[[Search,'01 · Inspect','Authenticate the agent identity, validate the argument schema, resolve assigned tools, sensitivity and context.','Identity · schema · scope'],[Scale,'02 · Enforce','Deterministic policy returns ALLOW, DENY or REQUIRE_APPROVAL in documented precedence — fail-closed.','No LLM decides. Ever.'],[FileCheck2,'03 · Prove','Write the decision to a SHA-256 hash chain. Approvals bind to exact arguments, expire, and execute once.','Verify · export · replay-proof']].map(([Icon,t,d,tag],i)=>(
            <motion.article key={t} {...M} transition={{delay:i*.1,duration:.55}} className="relative flex flex-col items-center text-center px-4">
              <span className={`relative z-10 w-14 h-14 rounded-2xl text-white flex items-center justify-center shadow-lg ${['bg-gradient-to-br from-[#E55A31] to-[#9A3412]','bg-gradient-to-br from-[#0EA5C9] to-[#075985]','bg-gradient-to-br from-[#8B5CF6] to-[#5B21B6]'][i % 3]}`}><Icon size={24} /></span>
              <h3 className="font-title text-title-lg mt-5">{t}</h3><p className="text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant mt-2 max-w-sm">{d}</p>
              <span className="chip bg-light-surface-container dark:bg-dark-surface-container text-light-on-surface-variant mt-4 font-mono !text-[11px]">{tag}</span>
            </motion.article>))}
        </div>
      </div>
    </section>

    {/* ───────── INTERACTIVE DEMO ───────── */}
    <section id="demo" className="max-w-[1280px] mx-auto px-5 lg:px-8 py-20">
      <motion.div {...M} className="flex flex-wrap items-end justify-between gap-4">
        <div className="max-w-xl"><span className="chip bg-brand-coral-soft text-light-primary dark:bg-dark-primary-container dark:text-dark-on-primary-container"><FlaskConical size={13} /> Interactive demo</span>
        <h2 className="font-display text-[34px] leading-[40px] sm:text-[44px] sm:leading-[48px] tracking-[-1.2px] font-semibold mt-4">Don't take our word for it. Run it.</h2>
        <p className="text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant mt-3 text-lg">These call the real backend evaluator on synthetic tools — same code path as the console. Watch whether the tool was invoked.</p></div>
        <span className="chip bg-warning-container text-on-warning-container !py-1.5 !px-3"><span className="w-2 h-2 rounded-full bg-warning animate-pulse" /> Live simulation · synthetic data</span>
      </motion.div>
      <div className="grid lg:grid-cols-12 gap-5 mt-10 items-stretch">
        <motion.article {...M} className="lg:col-span-5 rounded-2xl bg-light-surface-container-lowest dark:bg-dark-surface-container-lowest border border-light-outline-variant dark:border-dark-outline-variant p-5 flex flex-col gap-3 shadow-sm">
          {SCEN.map((s)=>(
            <button key={s.label} onClick={()=>setScen(s)} className={`text-left rounded-xl border-2 p-4 transition ${scen.label===s.label?'border-light-primary bg-brand-coral-soft/60 dark:bg-dark-primary-container/30':'border-light-outline-variant dark:border-dark-outline-variant hover:border-light-primary/50'}`}>
              <span className="flex items-center justify-between"><span className="font-label text-label-lg">{s.label}</span>{scen.label===s.label && <span className="w-5 h-5 rounded-full bg-light-primary text-white flex items-center justify-center shrink-0"><Check size={12} /></span>}</span>
              <span className="block font-mono text-mono-sm text-light-on-surface-variant mt-1">{s.sub}</span>
            </button>))}
          <p className="font-mono text-[12px] text-light-on-surface-variant bg-light-surface-container-low dark:bg-dark-surface-container-low rounded-lg px-3 py-2.5 truncate">{scen.agent} → {scen.tool}({JSON.stringify(scen.args)})</p>
          <button disabled={busy} onClick={()=>run()} className="mt-auto inline-flex justify-center items-center gap-2 px-5 py-3.5 rounded-full bg-charcoal dark:bg-dark-secondary text-white dark:text-dark-on-secondary font-label hover:opacity-90 active:scale-[.98] transition disabled:opacity-60">{busy ? 'Evaluating through gateway…' : <><Zap size={17} /> Run through gateway</>}</button>
          {err && <p className="text-light-error text-body-md">{err}</p>}
        </motion.article>
        <motion.article {...M} transition={{delay:.08,duration:.55}} className="lg:col-span-7 rounded-2xl bg-charcoal text-white p-5 flex flex-col gap-4 shadow-xl overflow-hidden relative">
          <div aria-hidden className="absolute -top-24 -right-24 w-72 h-72 rounded-full bg-brand-coral/25 blur-3xl" />
          <h3 className="relative font-title text-title-md text-white/90">Gateway verdict</h3>
          <AnimatePresence mode="wait">
          {!res ? (
            <motion.div key="empty" initial={{opacity:0}} animate={{opacity:1}} exit={{opacity:0}} className="relative flex-1 border border-dashed border-white/15 rounded-xl flex flex-col items-center justify-center py-16 text-white/45 gap-3 px-6 text-center">
              <Bot size={32} /><p className="text-body-md max-w-sm">Pick a scenario and run it — the verdict, matching policy, and invocation proof appear here.</p>
            </motion.div>
          ) : (
            <motion.div key={res.request.id} initial={{opacity:0,y:12}} animate={{opacity:1,y:0}} exit={{opacity:0}} className="relative flex flex-col gap-4">
              <div className={`rounded-xl p-4 ${res.decision.decision==='ALLOW'?'bg-emerald-500/15 text-emerald-200 border border-emerald-400/25':res.decision.decision==='DENY'?'bg-red-500/15 text-red-200 border border-red-400/25':'bg-amber-500/15 text-amber-200 border border-amber-400/25'}`}>
                <p className="font-display text-[26px] flex items-center gap-2.5"><DecisionBadge d={res.decision.decision} />{res.decision.decision === 'REQUIRE_APPROVAL' ? 'REQUIRE_APPROVAL' : res.decision.decision}</p>
                <p className="text-body-md mt-1.5">{res.decision.reason}</p>
                <p className="font-mono text-[12px] mt-2 opacity-80">{res.decision.reason_code} · {res.decision.policy_id} v{res.decision.policy_version}</p>
              </div>
              <div className="flex items-center gap-3 rounded-xl bg-white/[.06] border border-white/10 px-4 py-3">
                {res.execution.invoked ? <CheckCircle2 size={20} className="text-emerald-400 shrink-0" /> : <Ban size={20} className="text-red-400 shrink-0" />}
                <p className="text-body-md text-white/80">{res.execution.invoked ? 'Tool invoked exactly once, through the gateway.' : 'Tool was NOT invoked.'} {res.execution.note}</p>
              </div>
              <pre className="font-mono text-[11.5px] leading-relaxed bg-black/40 border border-white/10 rounded-xl p-4 overflow-auto max-h-52 text-white/75">{JSON.stringify({ agent: res.request.agent_name, tool: res.request.tool_name, args: res.request.arguments, execution_invoked: res.execution.invoked, tool_invocations: res.toolInvocations }, null, 2)}</pre>
              <Link to={consoleTo} className="relative font-label text-label-md text-brand-coral hover:text-[#FF9A76] inline-flex items-center gap-1.5 w-fit">Continue in the console — approve, audit, verify <ArrowRight size={15} /></Link>
            </motion.div>
          )}
          </AnimatePresence>
        </motion.article>
      </div>
    </section>

    {/* ───────── PLATFORM BENTO ───────── */}
    <section id="platform" className="bg-light-surface-container-lowest dark:bg-dark-surface-container-lowest border-y border-light-outline-variant dark:border-dark-outline-variant">
      <div className="max-w-[1280px] mx-auto px-5 lg:px-8 py-20">
        <motion.div {...M} className="max-w-2xl">
          <span className="chip bg-brand-coral-soft text-light-primary dark:bg-dark-primary-container dark:text-dark-on-primary-container"><Zap size={13} /> Platform</span>
          <h2 className="font-display text-[34px] leading-[40px] sm:text-[44px] sm:leading-[48px] tracking-[-1.2px] font-semibold mt-4 text-balance">One boundary. Every control your auditors asked for.</h2>
        </motion.div>
        <div className="grid md:grid-cols-3 gap-5 mt-10">
          <motion.article {...M} className="md:col-span-2 rounded-2xl border border-light-outline-variant dark:border-dark-outline-variant bg-light-surface-container-low dark:bg-dark-surface-container-low p-6 hover:shadow-lg transition">
            <Scale className="text-light-primary" size={24} /><h3 className="font-title text-title-lg mt-3">Deterministic policy engine</h3>
            <p className="text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant mt-2 max-w-lg">Explicit precedence, tested like code — never a model opinion. Toggling a core rule in the console changes live gateway behaviour.</p>
            <ol className="mt-5 flex flex-col gap-2">{[['1','Invalid identity, unknown tool, bad arguments','DENY','text-light-error'],['2','Tool not assigned to this agent','DENY','text-light-error'],['3','Explicit prohibition — bulk export, destructive','DENY','text-light-error'],['4','High-impact finance operation','APPROVAL','text-warning'],['5','Assigned read within scope','ALLOW','text-success']].map(([n,t,v,c])=>(
              <li key={n} className="flex items-center gap-3 rounded-lg bg-light-surface-container-lowest dark:bg-dark-surface-container-lowest border border-light-outline-variant dark:border-dark-outline-variant px-3.5 py-2.5"><span className="w-6 h-6 rounded-full bg-charcoal dark:bg-dark-secondary text-white dark:text-dark-on-secondary font-mono text-[11px] flex items-center justify-center shrink-0">{n}</span><span className="text-body-md flex-1">{t}</span><span className={`font-mono text-[11px] font-medium ${c}`}>{v}</span></li>))}
            </ol>
          </motion.article>
          <motion.article {...M} transition={{delay:.08}} className="rounded-2xl bg-charcoal text-white p-6 flex flex-col hover:shadow-xl transition">
            <UserCheck className="text-[#0EA5C9]" size={24} /><h3 className="font-title text-title-lg mt-3">Human approvals, bound tight</h3>
            <p className="text-body-md text-white/60 mt-2">Approval = SHA-256 of the exact arguments. Expires in 15 minutes. Consumed once. Replay returns 409 — proven in our test suite.</p>
            <p className="font-mono text-[11px] text-white/40 mt-auto pt-6 break-all">sha256(canonical_args) = 9f2c…a41b ✓ binding verified</p>
          </motion.article>
          <motion.article {...M} className="rounded-2xl border border-light-outline-variant dark:border-dark-outline-variant p-6 hover:shadow-lg transition">
            <FileCheck2 className="text-success" size={24} /><h3 className="font-title text-title-md mt-3">Hash-chained audit</h3><p className="text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant mt-2">Every decision, approval and policy change appends a chained event. Verify in one click; export JSON/CSV evidence.</p>
          </motion.article>
          <motion.article {...M} transition={{delay:.06}} className="rounded-2xl border border-light-outline-variant dark:border-dark-outline-variant p-6 hover:shadow-lg transition">
            <KeyRound className="text-[#D97706]" size={24} /><h3 className="font-title text-title-md mt-3">Agent registry</h3><p className="text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant mt-2">Least-privilege tool assignments per agent. Disable a bot and its next request is denied — instantly.</p>
          </motion.article>
          <motion.article {...M} transition={{delay:.12}} className="rounded-2xl bg-light-primary text-white p-6 flex flex-col hover:shadow-xl hover:shadow-light-primary/20 transition">
            <FlaskConical size={24} /><h3 className="font-title text-title-md mt-3">Security test lab</h3><p className="text-body-md text-white/75 mt-2">Six bounded scenarios — allowed read, blocked export, replay, disabled agent — with pass/fail evidence, not marketing claims.</p>
            <span className="mt-auto pt-5 flex gap-2">{['ALLOW ✓','DENY ✓','REPLAY ✓'].map(t=><span key={t} className="chip bg-white/15 text-white font-mono !text-[10px]">{t}</span>)}</span>
          </motion.article>
        </div>
      </div>
    </section>

    {/* ───────── ROLES ───────── */}
    <section id="roles" className="max-w-[1280px] mx-auto px-5 lg:px-8 py-20">
      <motion.div {...M} className="text-center max-w-2xl mx-auto">
        <span className="chip bg-brand-coral-soft text-light-primary dark:bg-dark-primary-container dark:text-dark-on-primary-container"><Lock size={13} /> Role-based access</span>
        <h2 className="font-display text-[34px] leading-[40px] sm:text-[44px] sm:leading-[48px] tracking-[-1.2px] font-semibold mt-4">Three roles. Enforced on the server.</h2>
        <p className="text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant mt-3 text-lg">The UI adapts — but the backend re-checks every request. Changing a URL grants nothing.</p>
      </motion.div>
      <div className="grid md:grid-cols-3 gap-5 mt-12">
        {[
          ['Security Admin','Configure the gateway','bg-charcoal text-white dark:bg-dark-secondary dark:text-dark-on-secondary', ['Register & disable agents','Create, toggle & version policies','Run the security test lab','Manage users & roles'], ['Approve by default — oversight only when granted']],
          ['GRC Analyst','Investigate & prove','bg-light-surface-container-lowest dark:bg-dark-surface-container-lowest border border-light-outline-variant dark:border-dark-outline-variant', ['Search & filter all decisions','Verify the audit hash chain','Export scoped evidence'], ['Change policies or permissions','Approve pending actions']],
          ['Human Approver','Decide the sensitive ones','bg-light-surface-container-lowest dark:bg-dark-surface-container-lowest border border-light-outline-variant dark:border-dark-outline-variant', ['Review exact arguments + risk reason','Approve / reject with recorded reason','See expiry & execution outcome'], ['Modify the requested action','Reuse an approval']],
        ].map(([role,tag,cls,can,cant],i)=>(
          <motion.article key={role} {...M} transition={{delay:i*.08}} className={`rounded-2xl p-6 flex flex-col gap-4 ${cls} hover:-translate-y-1 transition duration-300 ${i===0?'shadow-xl':''}`}>
            <div><span className={`chip ${i===0?'bg-light-primary text-white':'bg-light-surface-container dark:bg-dark-surface-container'}`}>{tag}</span><h3 className="font-title text-title-lg mt-3">{role}</h3></div>
            <ul className="flex flex-col gap-2.5">{can.map(x=><li key={x} className="flex gap-2.5 text-body-md"><Check size={17} className={i===0?'text-brand-coral shrink-0':'text-success shrink-0'} />{x}</li>)}</ul>
            <ul className="flex flex-col gap-2.5 mt-auto pt-3 border-t border-current/10 opacity-80">{cant.map(x=><li key={x} className="flex gap-2.5 text-body-sm"><X size={15} className="text-light-error shrink-0 mt-0.5" />{x}</li>)}</ul>
          </motion.article>))}
      </div>
    </section>

    {/* ───────── USE CASES ───────── */}
    <section className="max-w-[1280px] mx-auto px-5 lg:px-8 pb-20">
      <div className="grid lg:grid-cols-12 gap-5 items-stretch">
        <motion.div {...M} className="lg:col-span-4 rounded-2xl bg-charcoal text-white p-7 flex flex-col">
          <h2 className="font-display text-[30px] leading-[36px] tracking-[-0.8px] font-semibold">Where agents touch real systems, AIGuard stands in front.</h2>
          <p className="text-white/60 text-body-md mt-3 flex-1">Support, finance, internal tools and SaaS admin — anywhere a tool call changes state, the decision happens before execution, with evidence after.</p>
          <Link to={consoleTo} className="mt-6 inline-flex items-center gap-2 font-label text-label-md text-brand-coral hover:text-[#FF9A76] w-fit">See it in the console <ArrowRight size={16} /></Link>
        </motion.div>
        <div className="lg:col-span-8 grid sm:grid-cols-2 gap-5">
          {[[LifeBuoy,'Customer support','SupportBot reads tickets freely. The moment it reaches for a bulk export, policy says no — and the tool never runs.'],[Landmark,'Finance operations','A credit-limit change pauses for a named human who sees the exact amount, reason and expiry before approving.'],[Leaf,'Internal knowledge tools','Scoped search for assigned agents; sensitive destinations and oversized pulls are denied by rule, not by hope.'],[Building2,'SaaS administration','Destructive actions denied by default. Every grant, toggle and approval lands in the same verifiable trail.']].map(([Icon,t,d],i)=>(
            <motion.article key={t} {...M} transition={{delay:i*.06}} className="rounded-2xl bg-light-surface-container-lowest dark:bg-dark-surface-container-lowest border border-light-outline-variant dark:border-dark-outline-variant p-6 hover:-translate-y-1 hover:shadow-lg transition">
              <span className="w-10 h-10 rounded-xl bg-brand-coral-soft dark:bg-dark-primary-container text-light-primary dark:text-dark-on-primary-container flex items-center justify-center"><Icon size={19} /></span>
              <h3 className="font-title text-title-md mt-4">{t}</h3><p className="text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant mt-2">{d}</p>
            </motion.article>))}
        </div>
      </div>
      <motion.blockquote {...M} className="mt-5 rounded-2xl border border-light-outline-variant dark:border-dark-outline-variant bg-light-surface-container-low dark:bg-dark-surface-container-low p-7 text-center">
        <p className="font-display text-[22px] leading-[30px] tracking-[-0.3px] max-w-3xl mx-auto text-balance">“The strongest demo isn't a dashboard that says DENY — it's a counter that stays at zero.”</p>
        <footer className="mt-3 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">— Our enforcement principle · verified by automated tests in this repo (<span className="font-mono">npm test</span>)</footer>
      </motion.blockquote>
    </section>

    {/* ───────── DEPLOYMENT / PRICING ───────── */}
    <section id="pricing" className="max-w-[1280px] mx-auto px-5 lg:px-8 py-20">
      <motion.div {...M} className="text-center max-w-2xl mx-auto">
        <span className="chip bg-brand-coral-soft text-light-primary dark:bg-dark-primary-container dark:text-dark-on-primary-container"><Building2 size={13} /> Deployment</span>
        <h2 className="font-display text-[34px] leading-[40px] sm:text-[44px] sm:leading-[48px] tracking-[-1.2px] font-semibold mt-4">Start with the demo. Ship it your way.</h2>
        <p className="text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant mt-3 text-lg">Same gateway, same policy engine — three ways to run it while you evaluate.</p>
      </motion.div>
      <div className="grid md:grid-cols-3 gap-5 mt-12 items-stretch">
        {[
          ['Demo workspace', '$0', 'Evaluate the full flow', ['All three roles, server-enforced', 'Synthetic agents, tools & audit data', 'Live decision demo + test lab', 'Hash-chain verification & export'], 'Open the demo', false],
          ['Self-hosted', 'Contact', 'Run the gateway in your cloud', ['Everything in Demo, your data', 'Your agents & protected tools', 'PostgreSQL / Mongo persistence', 'Audit retention under your control'], 'Talk to us', true],
          ['Enterprise', 'Contact', 'Governance at organisational scale', ['Multi-organisation isolation', 'SSO / SCIM-ready identity', 'Anchored audit chain head', 'Priority support & review'], 'Book a briefing', false],
        ].map(([name, price, tag, feats, cta, hot], i) => (
          <motion.article key={name} {...M} transition={{ delay: i * .08, duration: .55 }} className={`relative rounded-2xl p-6 flex flex-col gap-4 hover:-translate-y-1 transition duration-300 ${hot ? 'card-shine grad-animated [background-image:linear-gradient(135deg,#3F3F46,#18181B_55%,#7C2D12,#18181B)] text-white shadow-2xl shadow-charcoal/25 md:-my-3 md:py-9' : 'bg-light-surface-container-lowest dark:bg-dark-surface-container-lowest border border-light-outline-variant dark:border-dark-outline-variant'}`}>
            {hot && <span className="absolute -top-3 left-1/2 -translate-x-1/2 chip bg-light-primary text-white !text-[10px] tracking-wider uppercase px-3">Most teams start here</span>}
            <div><h3 className="font-title text-title-md">{name}</h3><p className={`text-body-sm mt-1 ${hot ? 'text-white/55' : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'}`}>{tag}</p></div>
            <p className="font-display text-[38px] leading-none tracking-[-1px]">{price}<span className={`text-[13px] font-body tracking-normal ml-2 ${hot ? 'text-white/50' : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'}`}>{price === '$0' ? 'forever · hackathon build' : 'custom scope'}</span></p>
            <ul className="flex flex-col gap-2.5 flex-1">{feats.map((f) => <li key={f} className="flex gap-2.5 text-body-md"><Check size={17} className={hot ? 'text-brand-coral shrink-0' : 'text-success shrink-0'} />{f}</li>)}</ul>
            <Link to={consoleTo} className={`inline-flex justify-center items-center gap-2 px-5 py-3 rounded-full font-label text-label-md transition active:scale-[.98] ${hot ? 'bg-light-primary hover:bg-brand-coral text-white' : 'bg-light-secondary-container dark:bg-dark-secondary-container text-light-on-secondary-container dark:text-dark-on-secondary-container hover:bg-light-surface-container-high dark:hover:bg-dark-surface-container-high'}`}>{cta} <ArrowRight size={16} /></Link>
          </motion.article>))}
      </div>
      <motion.p {...M} className="text-center text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant mt-8">Every tier runs the real server-side gateway — no feature is “UI-only”, and demo figures are never presented as measured results.</motion.p>
    </section>

    {/* ───────── FAQ ───────── */}
    <section id="faq" className="bg-light-surface-container-lowest dark:bg-dark-surface-container-lowest border-y border-light-outline-variant dark:border-dark-outline-variant">
      <div className="max-w-[860px] mx-auto px-5 py-20">
        <motion.div {...M} className="text-center"><h2 className="font-display text-[34px] leading-[40px] sm:text-[40px] tracking-[-1px] font-semibold">Questions, answered straight.</h2></motion.div>
        <div className="mt-10 flex flex-col gap-3">
          {FAQS.map(([q,a],i)=>(
            <div key={q} className="rounded-xl border border-light-outline-variant dark:border-dark-outline-variant overflow-hidden">
              <button onClick={()=>setFaq(faq===i?-1:i)} className="w-full flex items-center justify-between gap-4 px-5 py-4 text-left font-title text-title-md hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low transition">{q}<ChevronDown size={19} className={`shrink-0 transition-transform ${faq===i?'rotate-180 text-light-primary':''}`} /></button>
              <AnimatePresence initial={false}>{faq===i && (
                <motion.div initial={{height:0,opacity:0}} animate={{height:'auto',opacity:1}} exit={{height:0,opacity:0}} transition={{duration:.28}}>
                  <p className="px-5 pb-5 text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">{a}</p>
                </motion.div>)}
              </AnimatePresence>
            </div>))}
        </div>
      </div>
    </section>

    {/* ───────── FINAL CTA ───────── */}
    <section className="max-w-[1280px] mx-auto px-5 lg:px-8 py-16">
      <motion.div {...M} className="relative overflow-hidden rounded-[2rem] bg-gradient-to-br from-light-primary to-[#9A3412] text-white px-7 py-14 sm:p-16 text-center">
        <div aria-hidden className="absolute inset-0 opacity-20" style={{ backgroundImage:'radial-gradient(circle at 85% 15%, white, transparent 45%)' }} />
        <div className="relative flex flex-col items-center gap-5">
          <span className="w-14 h-14 rounded-2xl bg-white/15 flex items-center justify-center"><ShieldCheck size={28} /></span>
          <h2 className="font-display text-[34px] leading-[40px] sm:text-[48px] sm:leading-[52px] tracking-[-1.4px] font-semibold max-w-2xl text-balance">Run the scenario. Watch the counter stay at zero.</h2>
          <p className="text-white/75 text-lg max-w-xl">Open the demo console as Admin, Approver or Analyst — every role enforced server-side, every decision on the chain.</p>
          <div className="flex flex-wrap justify-center gap-3">
            <Link to={consoleTo} className="inline-flex items-center gap-2 px-6 py-3.5 rounded-full bg-white text-light-primary font-label shadow-xl hover:scale-[1.03] active:scale-[.98] transition">Open Demo Console <ArrowRight size={17} /></Link>
            <a href="#demo" className="inline-flex items-center gap-2 px-6 py-3.5 rounded-full border border-white/35 text-white font-label hover:bg-white/10 transition">Replay the demo</a>
          </div>
        </div>
      </motion.div>
    </section>

    {/* ───────── FOOTER ───────── */}
    <footer className="bg-charcoal text-white rounded-t-[2rem]">
      <div className="max-w-[1280px] mx-auto px-5 lg:px-8 py-14 grid md:grid-cols-12 gap-10">
        <div className="md:col-span-5 flex flex-col gap-4 [&_span]:text-white">
          <Logo />
          <p className="text-white/50 text-body-md max-w-sm">The security gateway for AI agents. Deterministic policy before execution, human approval for the sensitive, verifiable evidence for everything.</p>
          <span className="chip bg-white/[.07] border border-white/10 text-white/70 w-fit !text-[11px]"><span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" /> Demo workspace · synthetic data only</span>
        </div>
        {[['Product',[['Live demo','#demo'],['How it works','/how-it-works'],['Platform','/platform'],['Roles','/roles'],['Pricing','/pricing']]],['Console',[['Overview','/app'],['Gateway & test lab','/app/gateway'],['Approvals','/app/approvals'],['Audit & verify','/app/audit']]],['Learn',[['FAQ','/faq'],['Help & glossary','/app/help'],['Sign in','/login'],['Demo accounts','/login']]]].map(([h,links])=>(
          <div key={h} className="md:col-span-2 flex flex-col gap-3">
            <h3 className="font-label text-label-md tracking-[.14em] uppercase text-white/40">{h}</h3>
            {links.map(([l,href])=> href.startsWith('/') ? <Link key={l} to={href} className="text-white/65 hover:text-white text-body-md transition w-fit">{l}</Link> : <a key={l} href={href} className="text-white/65 hover:text-white text-body-md transition w-fit">{l}</a>)}
          </div>))}
        <div className="md:col-span-1" />
      </div>
      <div className="border-t border-white/10"><div className="max-w-[1280px] mx-auto px-5 lg:px-8 py-5 flex flex-wrap gap-3 justify-between text-body-sm text-white/40">
        <span>© 2026 AIGuard — hackathon MVP. Enforcement is server-side; claims are test-backed.</span>
        <span className="font-mono text-[12px]">ALLOW → once · DENY → never · APPROVE → expires</span>
      </div></div>
    </footer>
  </div>);
}
