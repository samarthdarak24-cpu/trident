import { useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { ArrowRight, Menu, X, ShieldCheck } from 'lucide-react';
import { Logo } from './ui';
import { useAuth } from '../context/AuthContext';

const NAV = [
  ['Platform', '/platform'],
  ['How it works', '/how-it-works'],
  ['Roles', '/roles'],
  ['Pricing', '/pricing'],
  ['FAQ', '/faq'],
];
const FOOTER = [
  ['Product', [['Platform', '/platform'], ['How it works', '/how-it-works'], ['Roles & access', '/roles'], ['Pricing', '/pricing']]],
  ['Console', [['Overview', '/app'], ['Gateway', '/app/gateway'], ['Approvals', '/app/approvals'], ['Audit & integrity', '/app/audit']]],
  ['Learn', [['FAQ', '/faq'], ['Help & glossary', '/app/help'], ['Sign in', '/login'], ['Demo accounts', '/login']]],
];

export default function PublicLayout() {
  const { user } = useAuth();
  const [menu, setMenu] = useState(false);
  const location = useLocation();
  const close = () => setMenu(false);
  return (
    <div className="flex min-h-screen flex-col bg-light-surface dark:bg-dark-surface">
      <header className="sticky top-0 z-40 border-b border-light-outline-variant/80 bg-light-surface/90 backdrop-blur dark:border-dark-outline-variant/80 dark:bg-dark-surface/90">
        <div className="mx-auto flex w-full max-w-[1280px] items-center justify-between gap-3 px-5 py-3 lg:px-8">
          <Link to="/" onClick={close}><Logo /></Link>
          <nav aria-label="Public" className="hidden items-center gap-1 rounded-full border border-light-outline-variant bg-light-surface-container-lowest p-1.5 dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest lg:flex">
            {NAV.map(([label, to]) => (
              <NavLink key={to} to={to} end className={({ isActive }) => `rounded-full px-4 py-2 font-label text-label-md transition ${isActive ? 'bg-light-secondary text-light-on-secondary dark:bg-dark-secondary dark:text-dark-on-secondary' : 'text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-on-surface dark:text-dark-on-surface-variant dark:hover:bg-dark-surface-container'}`}>{label}</NavLink>
            ))}
          </nav>
          <div className="flex items-center gap-2">
            <Link to="/login" className="hidden px-4 py-2.5 font-label text-label-md text-light-on-surface-variant transition hover:text-light-primary dark:text-dark-on-surface-variant sm:inline-flex">Sign in</Link>
            <Link to={user ? '/app' : '/login'} className="btn-dark !px-4 !py-2.5 !text-label-md">{user ? 'Open console' : 'Open demo'}<ArrowRight size={15} /></Link>
            <button onClick={() => setMenu(!menu)} aria-label={menu ? 'Close menu' : 'Open menu'} aria-expanded={menu} className="flex h-10 w-10 items-center justify-center rounded-full border border-light-outline-variant text-light-on-surface-variant dark:border-dark-outline-variant dark:text-dark-on-surface-variant lg:hidden">{menu ? <X size={18} /> : <Menu size={18} />}</button>
          </div>
        </div>
        <AnimatePresence>
          {menu && (
            <motion.nav initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden border-t border-light-outline-variant bg-light-surface-container-lowest px-5 dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest lg:hidden">
              <div className="flex flex-col gap-1 py-3">
                {NAV.map(([label, to]) => <NavLink key={to} to={to} onClick={close} className={({ isActive }) => `rounded-full px-4 py-2.5 font-label text-label-md ${isActive ? 'bg-light-secondary text-light-on-secondary dark:bg-dark-secondary dark:text-dark-on-secondary' : 'text-light-on-surface-variant dark:text-dark-on-surface-variant'}`}>{label}</NavLink>)}
                <Link to="/login" onClick={close} className="rounded-full px-4 py-2.5 font-label text-label-md text-light-primary">Sign in</Link>
              </div>
            </motion.nav>
          )}
        </AnimatePresence>
      </header>

      <main key={location.pathname} className="flex-1"><Outlet /></main>

      <footer className="mt-16 rounded-t-[2rem] bg-charcoal text-white">
        <div className="mx-auto grid w-full max-w-[1280px] gap-10 px-5 py-14 md:grid-cols-12 lg:px-8">
          <div className="flex flex-col gap-4 md:col-span-5 [&_span]:text-white">
            <Logo />
            <p className="max-w-sm text-body-md text-white/50">The security gateway for AI agents. Deterministic policy before execution, human approval for the sensitive, and verifiable evidence for everything.</p>
            <span className="chip w-fit border border-white/10 bg-white/[.07] !text-[11px] text-white/70"><span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" />Demo workspace · synthetic data only</span>
          </div>
          {FOOTER.map(([heading, links]) => (
            <div key={heading} className="flex flex-col gap-3 md:col-span-2">
              <h3 className="font-label text-label-md uppercase tracking-[.14em] text-white/40">{heading}</h3>
              {links.map(([label, to]) => <Link key={label} to={to} className="w-fit text-body-md text-white/65 transition hover:text-white">{label}</Link>)}
            </div>
          ))}
          <div className="md:col-span-1" />
        </div>
        <div className="border-t border-white/10">
          <div className="mx-auto flex w-full max-w-[1280px] flex-wrap justify-between gap-3 px-5 py-5 text-body-sm text-white/40 lg:px-8">
            <span>© 2026 AIGuard — hackathon MVP. Enforcement is server-side; claims are test-backed.</span>
            <span className="font-mono text-[12px]">ALLOW → once · DENY → never · APPROVE → expires</span>
          </div>
        </div>
      </footer>
    </div>
  );
}

export function PublicHero({ eyebrow, title, lead, children, icon: Icon = ShieldCheck }) {
  return (
    <section className="relative overflow-hidden border-b border-light-outline-variant bg-gradient-to-br from-[#FFF7F2] via-light-surface to-[#F0FAFF] dark:border-dark-outline-variant dark:from-[#1C1411] dark:via-dark-surface dark:to-[#0E1A20]">
      <div aria-hidden className="drift-a pointer-events-none absolute -right-20 -top-24 h-72 w-72 rounded-full bg-[#FFD9CC] opacity-50 blur-3xl dark:bg-[#7C2D12] dark:opacity-25" />
      <div aria-hidden className="drift-b pointer-events-none absolute -bottom-24 left-[8%] h-64 w-64 rounded-full bg-[#C9F0FF] opacity-40 blur-3xl dark:bg-[#0E4A5C] dark:opacity-25" />
      <div className="relative mx-auto w-full max-w-[1280px] px-5 py-16 lg:px-8 lg:py-20">
        <motion.div initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }} className="max-w-3xl">
          <span className="chip bg-light-surface-container-lowest text-light-primary shadow-sm dark:bg-dark-surface-container-lowest dark:text-dark-primary"><Icon size={13} />{eyebrow}</span>
          <h1 className="mt-4 text-balance font-display text-[36px] font-semibold leading-[42px] tracking-[-1.2px] text-light-on-surface dark:text-dark-on-surface sm:text-[50px] sm:leading-[54px]">{title}</h1>
          <p className="mt-4 max-w-2xl text-lg text-light-on-surface-variant dark:text-dark-on-surface-variant">{lead}</p>
          {children && <div className="mt-6 flex flex-wrap gap-2.5">{children}</div>}
        </motion.div>
      </div>
    </section>
  );
}
