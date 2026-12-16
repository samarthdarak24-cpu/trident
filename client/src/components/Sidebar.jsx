import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity, Bot, ChevronDown, FileBarChart, FlaskConical, Hourglass, Layers, LayoutGrid,
  LogOut, MessagesSquare, MoreHorizontal, PanelLeftClose, PanelLeftOpen, Plug,
  Scale, ScrollText, Settings, ShieldCheck, UserCog, Users, Wrench, X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const TOOLTIP_ID = 'sidebar-tooltip';

const PRIMARY_LINKS = [
  { to: '/app', label: 'Dashboard', icon: LayoutGrid, end: true, roles: ['admin', 'analyst', 'approver', 'evaluator'] },
  { to: '/app/runs', label: 'AI Agent Runs', icon: Bot, roles: ['admin', 'evaluator'] },
  { to: '/app/gateway', label: 'Security Gateway', icon: ShieldCheck, roles: ['admin', 'evaluator'] },
  { to: '/app/policies', label: 'Policies', icon: Scale, roles: ['admin', 'analyst'] },
  { to: '/app/approvals', label: 'Approvals', icon: Hourglass, roles: ['admin', 'approver'] },
  { to: '/app/tools', label: 'Tools & Integrations', icon: Wrench, roles: ['admin'] },
  { to: '/app/audit', label: 'Audit Logs', icon: ScrollText, roles: ['admin', 'analyst', 'approver', 'evaluator'] },
  { to: '/app/tests', label: 'Security Test Lab', icon: FlaskConical, evaluator: '/app/evaluator', roles: ['admin', 'analyst', 'evaluator'] },
  { to: '/app/reports', label: 'Reports', icon: FileBarChart, roles: ['analyst'] },
];

const MORE_LINKS = [
  { to: '/app/workspace', label: 'Agent Workspace', icon: MessagesSquare, roles: ['admin', 'evaluator'] },
  { to: '/app/reports', label: 'Reports', icon: FileBarChart, roles: ['admin'] },
  { to: '/app/gateway', label: 'Security Gateway', icon: ShieldCheck, roles: ['analyst'] },
  { to: '/app/policies', label: 'Policies', icon: Scale, roles: ['approver'] },
  { to: '/app/agents', label: 'Agent Registry', icon: Users, roles: ['admin', 'analyst', 'approver'] },
];

const ADMIN_MORE_LINKS = [
  { to: '/app/providers', label: 'AI Providers', icon: Activity },
  { to: '/app/connectors', label: 'Integration Centre', icon: Plug },
  { to: '/app/integrations', label: 'Integration Overview', icon: Layers },
  { to: '/app/users', label: 'Users & Roles', icon: UserCog },
];

const ADMIN_ROLES = new Set(['admin', 'company_admin', 'platform_admin']);

function BrandMark({ size = 32 }) {
  return <span style={{ width: size, height: size }} className="flex shrink-0 items-center justify-center rounded-full bg-light-primary text-light-on-primary">
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path d="M7 17L17 7M17 7H9M17 7V15" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  </span>;
}

function SidebarLink({ to, label, icon: Icon, expanded, onNavigate, showTooltip, hideTooltip, tooltipLabel, end }) {
  return <NavLink
    to={to}
    end={end}
    aria-label={label}
    aria-describedby={tooltipLabel === label ? TOOLTIP_ID : undefined}
    onMouseEnter={(e) => showTooltip(label, e.currentTarget)}
    onMouseLeave={hideTooltip}
    onFocus={(e) => showTooltip(label, e.currentTarget)}
    onBlur={hideTooltip}
    onClick={onNavigate}
    className={({ isActive }) => `relative flex h-10 shrink-0 items-center rounded-xl font-label text-label-md transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary focus-visible:ring-offset-2 focus-visible:ring-offset-light-surface-container-lowest dark:focus-visible:ring-dark-primary dark:focus-visible:ring-offset-dark-surface-container-lowest ${expanded ? 'w-full gap-3 px-3' : 'mx-auto w-10 justify-center'} ${isActive ? 'bg-light-secondary text-light-on-secondary shadow-sm dark:bg-dark-secondary dark:text-dark-on-secondary' : 'text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-on-surface dark:text-dark-on-surface-variant dark:hover:bg-dark-surface-container dark:hover:text-dark-on-surface'}`}
  >
    <Icon size={18} strokeWidth={1.9} className="shrink-0" aria-hidden="true" />
    <span className={`min-w-0 truncate whitespace-nowrap transition-opacity duration-150 ${expanded ? 'opacity-100' : 'w-0 overflow-hidden opacity-0'}`} aria-hidden={!expanded}>{label}</span>
  </NavLink>;
}

function SidebarContent({ expanded, onToggle, onCloseMobile, isMobile = false }) {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  const location = useLocation();
  const [moreOpen, setMoreOpen] = useState(false);
  const [tooltip, setTooltip] = useState(null);
  const tooltipRef = useRef(null);

  const role = user?.role || 'admin';
  const isEvaluator = role === 'evaluator';
  const isAdmin = ADMIN_ROLES.has(role);
  const canSee = (item) => !item.roles || item.roles.includes(role) || (isAdmin && item.roles.includes('admin'));
  const primaryLinks = PRIMARY_LINKS.filter(canSee).map((item) => isEvaluator && item.evaluator
    ? { ...item, to: item.evaluator, label: 'Evaluator Workspace', icon: FlaskConical }
    : item);
  const moreLinks = [...MORE_LINKS.filter(canSee), ...(isAdmin ? ADMIN_MORE_LINKS : [])];
  const moreActive = moreLinks.some(({ to }) => location.pathname === to || location.pathname.startsWith(`${to}/`));

  const hideTooltip = () => setTooltip(null);
  const showTooltip = (label, element) => {
    if (expanded || !element) return;
    const rect = element.getBoundingClientRect();
    setTooltip({ label, top: rect.top + rect.height / 2, left: rect.right + 12 });
  };

  useEffect(() => {
    const hide = () => setTooltip(null);
    window.addEventListener('resize', hide);
    window.addEventListener('scroll', hide, true);
    return () => {
      window.removeEventListener('resize', hide);
      window.removeEventListener('scroll', hide, true);
    };
  }, []);

  useEffect(() => { hideTooltip(); }, [location.pathname, expanded]);

  useEffect(() => {
    if (moreActive) setMoreOpen(true);
    // Keep a deliberately collapsed More section collapsed until the route changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.pathname]);

  useEffect(() => {
    if (!tooltip) return;
    const node = tooltipRef.current;
    if (!node) return;
    const rect = node.getBoundingClientRect();
    if (rect.bottom > window.innerHeight - 8) {
      setTooltip((current) => current ? { ...current, top: Math.max(28, window.innerHeight - rect.height / 2 - 8) } : current);
    }
  }, [tooltip]);

  const handleNavigate = () => {
    hideTooltip();
    onCloseMobile?.();
  };

  const handleLogout = async () => {
    hideTooltip();
    await logout();
    nav('/login');
  };

  const headerClass = expanded || isMobile
    ? 'flex h-16 shrink-0 items-center justify-between gap-2 border-b border-light-outline-variant px-3 dark:border-dark-outline-variant'
    : 'flex h-16 shrink-0 flex-col items-center justify-center gap-1 border-b border-light-outline-variant px-2 dark:border-dark-outline-variant';

  return <>
    <header className={headerClass}>
      <NavLink
        to="/app"
        end
        aria-label="AIGuard dashboard"
        aria-describedby={tooltip?.label === 'Dashboard' ? TOOLTIP_ID : undefined}
        onMouseEnter={(e) => showTooltip('Dashboard', e.currentTarget)}
        onMouseLeave={hideTooltip}
        onFocus={(e) => showTooltip('Dashboard', e.currentTarget)}
        onBlur={hideTooltip}
        onClick={handleNavigate}
        className="flex min-w-0 items-center gap-2 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary focus-visible:ring-offset-2 focus-visible:ring-offset-light-surface-container-lowest dark:focus-visible:ring-dark-primary dark:focus-visible:ring-offset-dark-surface-container-lowest"
      >
        <BrandMark size={expanded || isMobile ? 32 : 26} />
        {expanded && <span className="truncate font-title text-title-lg">AIGuard</span>}
      </NavLink>

      {isMobile ? <button
        type="button"
        aria-label="Close navigation menu"
        onClick={onCloseMobile}
        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-light-on-surface-variant hover:bg-light-surface-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary dark:text-dark-on-surface-variant dark:hover:bg-dark-surface-container dark:focus-visible:ring-dark-primary"
      ><X size={18} /></button> : <button
        type="button"
        aria-label={expanded ? 'Collapse sidebar' : 'Expand sidebar'}
        aria-expanded={expanded}
        aria-controls="sidebar-navigation"
        onClick={onToggle}
        onMouseEnter={(e) => showTooltip(expanded ? 'Collapse sidebar' : 'Expand sidebar', e.currentTarget)}
        onMouseLeave={hideTooltip}
        onFocus={(e) => showTooltip(expanded ? 'Collapse sidebar' : 'Expand sidebar', e.currentTarget)}
        onBlur={hideTooltip}
        className={`flex shrink-0 items-center justify-center rounded-lg text-light-on-surface-variant transition-colors hover:bg-light-surface-container hover:text-light-on-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary dark:text-dark-on-surface-variant dark:hover:bg-dark-surface-container dark:hover:text-dark-on-surface dark:focus-visible:ring-dark-primary ${expanded ? 'h-9 w-9' : 'h-8 w-8'}`}
      >
        {expanded ? <PanelLeftClose size={18} /> : <PanelLeftOpen size={16} />}
      </button>}
    </header>

    <div className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden px-2 py-3 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
      <nav id="sidebar-navigation" aria-label="Primary navigation" className="flex flex-col gap-1">
        {primaryLinks.map((item) => <SidebarLink
          key={item.to}
          {...item}
          expanded={expanded}
          onNavigate={handleNavigate}
          showTooltip={showTooltip}
          hideTooltip={hideTooltip}
          tooltipLabel={tooltip?.label}
        />)}
      </nav>

      <div className="mt-4 border-t border-light-outline-variant pt-3 dark:border-dark-outline-variant">
        <button
          type="button"
          aria-label="More navigation"
          aria-expanded={moreOpen}
          aria-controls="sidebar-more"
          aria-describedby={tooltip?.label === 'More' ? TOOLTIP_ID : undefined}
          onMouseEnter={(e) => showTooltip('More', e.currentTarget)}
          onMouseLeave={hideTooltip}
          onFocus={(e) => showTooltip('More', e.currentTarget)}
          onBlur={hideTooltip}
          onClick={() => setMoreOpen((value) => !value)}
          className={`flex h-10 shrink-0 items-center rounded-xl font-label text-label-md transition-colors hover:bg-light-surface-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary focus-visible:ring-offset-2 focus-visible:ring-offset-light-surface-container-lowest dark:focus-visible:ring-dark-primary dark:focus-visible:ring-offset-dark-surface-container-lowest ${moreActive && !moreOpen ? 'bg-light-secondary-container text-light-on-secondary-container dark:bg-dark-secondary-container dark:text-dark-on-secondary-container' : 'text-light-on-surface-variant hover:text-light-on-surface dark:text-dark-on-surface-variant dark:hover:bg-dark-surface-container dark:hover:text-dark-on-surface'} ${expanded ? 'w-full gap-3 px-3' : 'mx-auto w-10 justify-center'}`}
        >
          <MoreHorizontal size={18} strokeWidth={1.9} className="shrink-0" aria-hidden="true" />
          <span className={`min-w-0 truncate whitespace-nowrap transition-opacity duration-150 ${expanded ? 'opacity-100' : 'w-0 overflow-hidden opacity-0'}`} aria-hidden={!expanded}>More</span>
          {expanded && <ChevronDown size={14} className={`ml-auto shrink-0 transition-transform duration-150 ${moreOpen ? 'rotate-180' : ''}`} aria-hidden="true" />}
        </button>

        {moreOpen && <div id="sidebar-more" className="mt-1 flex flex-col gap-1">
          {moreLinks.map((item) => <SidebarLink
            key={item.to}
            {...item}
            expanded={expanded}
            onNavigate={handleNavigate}
            showTooltip={showTooltip}
            hideTooltip={hideTooltip}
            tooltipLabel={tooltip?.label}
          />)}
        </div>}
      </div>
    </div>

    <div className="shrink-0 border-t border-light-outline-variant p-2 dark:border-dark-outline-variant">
      <SidebarLink
        to="/app/settings"
        label="Settings"
        icon={Settings}
        expanded={expanded}
        onNavigate={handleNavigate}
        showTooltip={showTooltip}
        hideTooltip={hideTooltip}
        tooltipLabel={tooltip?.label}
      />
      <button
        type="button"
        aria-label="Log out"
        aria-describedby={tooltip?.label === 'Log out' ? TOOLTIP_ID : undefined}
        onMouseEnter={(e) => showTooltip('Log out', e.currentTarget)}
        onMouseLeave={hideTooltip}
        onFocus={(e) => showTooltip('Log out', e.currentTarget)}
        onBlur={hideTooltip}
        onClick={handleLogout}
        className={`mt-1 flex h-10 shrink-0 items-center rounded-xl font-label text-label-md text-light-error transition-colors hover:bg-light-error-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-error focus-visible:ring-offset-2 focus-visible:ring-offset-light-surface-container-lowest dark:text-dark-error dark:hover:bg-dark-error-container dark:focus-visible:ring-dark-error dark:focus-visible:ring-offset-dark-surface-container-lowest ${expanded ? 'w-full gap-3 px-3' : 'mx-auto w-10 justify-center'}`}
      >
        <LogOut size={18} strokeWidth={1.9} className="shrink-0" aria-hidden="true" />
        <span className={`min-w-0 truncate whitespace-nowrap transition-opacity duration-150 ${expanded ? 'opacity-100' : 'w-0 overflow-hidden opacity-0'}`} aria-hidden={!expanded}>Log out</span>
      </button>
    </div>

    {tooltip && typeof document !== 'undefined' && createPortal(
      <div
        ref={tooltipRef}
        id={TOOLTIP_ID}
        role="tooltip"
        style={{ top: tooltip.top, left: tooltip.left }}
        className="sidebar-tooltip pointer-events-none fixed z-[100] -translate-y-1/2 whitespace-nowrap rounded-lg bg-charcoal px-2.5 py-1.5 font-label text-label-md text-white shadow-lg ring-1 ring-black/10 dark:bg-dark-secondary dark:text-dark-on-secondary"
      >
        {tooltip.label}
      </div>,
      document.body,
    )}
  </>;
}

export default function Sidebar({ expanded, setExpanded, mobileOpen, setMobileOpen }) {
  useEffect(() => {
    if (!mobileOpen) return;
    const previousOverflow = document.body.style.overflow;
    const previousFocus = document.activeElement;
    document.body.style.overflow = 'hidden';
    const onKeyDown = (event) => {
      if (event.key === 'Escape') { setMobileOpen(false); return; }
      if (event.key !== 'Tab') return;
      const drawer = document.getElementById('mobile-navigation');
      if (!drawer) return;
      const focusable = [...drawer.querySelectorAll('a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])')]
        .filter((node) => node.getClientRects().length > 0);
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    const drawer = document.getElementById('mobile-navigation');
    drawer?.querySelector('button[aria-label="Close navigation menu"]')?.focus();
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener('keydown', onKeyDown);
      if (previousFocus && typeof previousFocus.focus === 'function') previousFocus.focus();
    };
  }, [mobileOpen, setMobileOpen]);

  return <>
    <aside
      aria-label="Sidebar"
      className={`fixed inset-y-0 left-0 z-40 hidden flex-col border-r border-light-outline-variant bg-light-surface-container-lowest transition-[width] duration-200 ease-out dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest lg:flex ${expanded ? 'w-[256px]' : 'w-[68px]'}`}
    >
      <SidebarContent expanded={expanded} onToggle={() => setExpanded((value) => !value)} />
    </aside>

    {mobileOpen && <>
      <button
        type="button"
        aria-label="Close navigation menu"
        onClick={() => setMobileOpen(false)}
        className="sidebar-backdrop-in fixed inset-0 z-[60] bg-black/40 lg:hidden"
      />
      <aside
        id="mobile-navigation"
        role="dialog"
        aria-modal="true"
        aria-label="Navigation menu"
        className="sidebar-drawer-in fixed inset-y-0 left-0 z-[70] flex w-[280px] max-w-[86vw] flex-col border-r border-light-outline-variant bg-light-surface-container-lowest shadow-2xl dark:border-dark-outline-variant dark:bg-dark-surface-container-lowest lg:hidden"
      >
        <SidebarContent expanded onCloseMobile={() => setMobileOpen(false)} isMobile />
      </aside>
    </>}
  </>;
}
