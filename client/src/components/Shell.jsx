import { Link, Outlet, useNavigate, useLocation } from 'react-router-dom';
import {
  Search, Bell, ChevronDown, Sun, Moon, Settings, LogOut, ShieldCheck, UserCog,
  ArrowRight, Radio, Hourglass, Menu,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useLiveEvents, useLiveRefresh } from '../context/LiveContext';
import { Logo, ROLE_CHIP, ROLE_LABEL } from './ui';
import Sidebar from './Sidebar';
import { api, fmtDate } from '../lib/api';
import { useCallback, useEffect, useState } from 'react';

const LIVE_LABEL = { live: 'Live', connecting: 'Connecting', reconnecting: 'Reconnecting', degraded: 'Degraded', idle: 'Offline' };
const LIVE_TONE = {
  live: 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]',
  connecting: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
  reconnecting: 'bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]',
  degraded: 'bg-[#FEE2E2] text-[#B91C1C] dark:bg-[#3A1010] dark:text-[#FCA5A5]',
  idle: 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant',
};
const LIVE_DOT = { live: 'bg-emerald-500', connecting: 'bg-amber-500 animate-pulse', reconnecting: 'bg-amber-500 animate-pulse', degraded: 'bg-red-500', idle: 'bg-zinc-400' };

function LiveBadge() {
  const { status, head, lastEvent, ready } = useLiveEvents();
  const label = LIVE_LABEL[status] || status;
  const title = status === 'live'
    ? `Live audit stream connected. Head sequence ${head}${lastEvent ? `; latest ${lastEvent.event_type}` : ''}.`
    : status === 'idle' ? 'Live stream starts when you sign in.' : `Live stream ${label.toLowerCase()}${ready?.note ? ` — ${ready.note}` : ''}.`;
  return (
    <span title={title} className={`chip hidden sm:inline-flex ${LIVE_TONE[status] || LIVE_TONE.idle}`}>
      <Radio size={12} className={status === 'live' ? 'animate-pulse' : ''} />
      <span className={`h-1.5 w-1.5 rounded-full ${LIVE_DOT[status] || LIVE_DOT.idle}`} />
      {label}
    </span>
  );
}

export default function Shell() {
  const { user, dark, setDark, logout } = useAuth();
  const nav = useNavigate(); const location = useLocation();
  const [expanded, setExpanded] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [open, setOpen] = useState(false);
  const [notif, setNotif] = useState(false);
  const [q, setQ] = useState('');
  const [inbox, setInbox] = useState({ pending: [], count: 0, loadedAt: null });

  const loadInbox = useCallback(() => {
    Promise.all([api.approvals(), api.summary()]).then(([approvals, summary]) => {
      setInbox({ pending: (approvals || []).filter((a) => a.status === 'pending').slice(0, 5), count: summary?.pendingApprovals || 0, loadedAt: new Date() });
    }).catch(() => {});
  }, []);
  useEffect(() => { loadInbox(); const t = setInterval(loadInbox, 20000); return () => clearInterval(t); }, [loadInbox, location.pathname]);
  useLiveRefresh(loadInbox);
  useEffect(() => { setMobileOpen(false); }, [location.pathname]);

  const closeMenus = () => { setOpen(false); setNotif(false); setMobileOpen(false); };

  return (
    <div className="min-h-screen w-full bg-light-surface dark:bg-dark-surface">
      <Sidebar expanded={expanded} setExpanded={setExpanded} mobileOpen={mobileOpen} setMobileOpen={setMobileOpen} />

      <div className={`min-h-screen min-w-0 transition-[margin-left] duration-200 ease-out ${expanded ? 'lg:ml-[256px]' : 'lg:ml-[68px]'}`}>
        <div className="mx-auto flex min-h-screen w-full max-w-[1440px] flex-col gap-gutter-md px-4 py-4 sm:px-6 lg:gap-gutter-lg lg:px-6 xl:px-8">
          <header className="relative flex items-center justify-between gap-2.5">
            <div className="flex min-w-0 items-center gap-2 lg:hidden">
              <button
                type="button"
                aria-label="Open navigation menu"
                aria-expanded={mobileOpen}
                aria-controls="mobile-navigation"
                onClick={() => { setMobileOpen(true); setNotif(false); setOpen(false); }}
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-light-outline-variant text-light-on-surface-variant hover:bg-light-surface-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary dark:border-dark-outline-variant dark:text-dark-on-surface-variant dark:hover:bg-dark-surface-container dark:focus-visible:ring-dark-primary"
              >
                <Menu size={18} />
              </button>
              <Link to="/app" className="shrink-0" onClick={closeMenus}><Logo size={30} /></Link>
            </div>

            <div className="ml-auto flex shrink-0 items-center gap-2">
              <div className="hidden 2xl:flex items-center gap-1 bg-light-surface-container-lowest dark:bg-dark-surface-container-lowest border border-light-outline-variant dark:border-dark-outline-variant rounded-full px-1.5 py-1.5">
                <label className="flex items-center">
                  <Search size={17} className="text-light-on-surface-variant ml-1" />
                  <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search actions…" aria-label="Search actions"
                    className="w-32 bg-transparent px-2 text-body-sm focus:outline-none"
                    onKeyDown={(e) => { if (e.key === 'Enter' && q.trim()) { const target = user?.role === 'approver' ? '/app/approvals' : user?.role === 'analyst' ? '/app/audit' : `/app/gateway?q=${encodeURIComponent(q.trim())}`; nav(target); closeMenus(); } }} />
                </label>
              </div>

              <LiveBadge />

              <button aria-label="Toggle light and dark mode" onClick={() => setDark(!dark)} className="w-9 h-9 rounded-full border border-light-outline-variant dark:border-dark-outline-variant flex items-center justify-center text-light-on-surface-variant dark:text-dark-on-surface-variant hover:bg-light-surface-container dark:hover:bg-dark-surface-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary dark:focus-visible:ring-dark-primary">
                {dark ? <Sun size={17} /> : <Moon size={17} />}
              </button>

              <div className="relative">
                <button aria-label={`Notifications${inbox.count ? `, ${inbox.count} pending approvals` : ''}`} onClick={() => { setNotif(!notif); setOpen(false); if (!notif) loadInbox(); }}
                  className="relative w-9 h-9 rounded-full border border-light-outline-variant dark:border-dark-outline-variant flex items-center justify-center text-light-on-surface-variant dark:text-dark-on-surface-variant hover:bg-light-surface-container dark:hover:bg-dark-surface-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary dark:focus-visible:ring-dark-primary">
                  <Bell size={17} />
                  {inbox.count > 0 && <span className="absolute -right-1 -top-1 min-w-[16px] h-4 px-1 rounded-full bg-light-primary text-[9px] font-bold text-white flex items-center justify-center">{inbox.count > 9 ? '9+' : inbox.count}</span>}
                </button>
                {notif && <>
                  <button className="fixed inset-0 z-40 cursor-default" aria-label="Close notifications" onClick={() => setNotif(false)} />
                  <div className="absolute right-0 z-50 mt-2 w-[min(88vw,340px)] card overflow-hidden p-0 shadow-xl">
                    <div className="flex items-center justify-between border-b border-light-outline-variant px-4 py-3 dark:border-dark-outline-variant">
                      <div><p className="font-title text-title-md">Needs attention</p><p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{inbox.count ? `${inbox.count} action${inbox.count === 1 ? '' : 's'} waiting for a human` : 'Nothing waiting right now'}</p></div>
                      <button onClick={loadInbox} className="text-label-sm text-light-primary hover:underline">Refresh</button>
                    </div>
                    <div className="flex flex-col">
                      {inbox.pending.map((a) => (
                        <Link key={a.id} to="/app/approvals" onClick={closeMenus} className="flex items-start gap-2.5 border-b border-light-outline-variant px-4 py-3 transition last:border-0 hover:bg-light-surface-container-low dark:border-dark-outline-variant dark:hover:bg-dark-surface-container-low">
                          <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[#FEF3C7] text-[#B45309] dark:bg-[#3B2A0A] dark:text-[#FCD34D]"><Hourglass size={15} /></span>
                          <span className="min-w-0 flex-1">
                            <span className="block truncate font-label text-label-md">{a.agent_name} → <span className="font-mono text-[11px]">{a.tool_name}</span></span>
                            <span className="block truncate text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Expires {fmtDate(a.expires_at)}</span>
                          </span>
                          <ArrowRight size={14} className="mt-1 shrink-0 text-light-on-surface-variant" />
                        </Link>
                      ))}
                      {!inbox.pending.length && <div className="px-4 py-8 text-center"><span className="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]"><ShieldCheck size={18} /></span><p className="mt-2 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">No approval is pending. Every action has been decided.</p></div>}
                    </div>
                    <Link to={user?.role === 'analyst' ? '/app/audit' : '/app/approvals'} onClick={closeMenus} className="flex items-center justify-between border-t border-light-outline-variant px-4 py-2.5 text-label-md font-label text-light-primary hover:bg-light-surface-container-low dark:border-dark-outline-variant dark:hover:bg-dark-surface-container-low">{user?.role === 'analyst' ? 'Open audit logs' : 'Open approval centre'} <ArrowRight size={14} /></Link>
                  </div>
                </>}
              </div>

              <div className="relative">
                <button onClick={() => { setOpen(!open); setNotif(false); }} aria-expanded={open} className="flex items-center gap-2 bg-light-surface-container-lowest dark:bg-dark-surface-container-lowest border border-light-outline-variant dark:border-dark-outline-variant rounded-full pl-1.5 pr-2.5 py-1.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary dark:focus-visible:ring-dark-primary">
                  <span className="w-8 h-8 rounded-full bg-charcoal text-white flex items-center justify-center font-title">{(user?.display_name || 'A')[0]}</span>
                  <span className="hidden sm:flex flex-col items-start">
                    <span className="font-label text-label-md leading-tight max-w-[130px] truncate">{user?.display_name}</span>
                    <span className="font-label text-label-sm text-light-on-surface-variant leading-tight">{ROLE_LABEL[user?.role] || user?.role}</span>
                  </span>
                  <ChevronDown size={17} className="text-light-on-surface-variant" />
                </button>
                {open && <>
                  <button className="fixed inset-0 z-40 cursor-default" aria-label="Close profile menu" onClick={() => setOpen(false)} />
                  <div className="absolute right-0 z-50 mt-2 w-64 card p-2 shadow-xl">
                    <div className="px-3 py-2">
                      <p className="font-label text-label-lg truncate">{user?.display_name}</p>
                      <p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant truncate">{user?.email}</p>
                      <span className={`chip mt-2 ${ROLE_CHIP[user?.role] || ''}`}>{ROLE_LABEL[user?.role] || user?.role} · demo workspace</span>
                    </div>
                    <div className="my-1 h-px bg-light-outline-variant dark:bg-dark-outline-variant" />
                    <button className="w-full text-left px-3 py-2 rounded-lg hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low flex gap-2 items-center text-body-md" onClick={() => { setOpen(false); nav('/app/settings'); }}><Settings size={16} /> Settings</button>
                    {['admin', 'company_admin', 'platform_admin'].includes(user?.role) && <button className="w-full text-left px-3 py-2 rounded-lg hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low flex gap-2 items-center text-body-md" onClick={() => { setOpen(false); nav('/app/users'); }}><UserCog size={16} /> Users & roles</button>}
                    <div className="my-1 h-px bg-light-outline-variant dark:bg-dark-outline-variant" />
                    <button className="w-full text-left px-3 py-2 rounded-lg hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low flex gap-2 items-center text-body-md text-light-error dark:text-dark-error" onClick={async () => { await logout(); nav('/login'); }}><LogOut size={16} /> Sign out</button>
                  </div>
                </>}
              </div>
            </div>
          </header>
          <div aria-hidden className="h-px bg-light-outline-variant dark:bg-dark-outline-variant" />

          <Outlet />
        </div>
      </div>
    </div>
  );
}
