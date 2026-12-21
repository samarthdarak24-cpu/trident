import { useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import {
  Users as UsersIcon, UserPlus, ShieldCheck, Search, UserCog, Lock, CheckCircle2,
  Ban, KeyRound, Mail, Clock3, AlertTriangle, Crown, Eye, Check, Pencil, UserCheck,
  ShieldAlert, FileKey2,
} from 'lucide-react';
import { api, fmtDate } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import {
  Page, Loading, ErrorBox, PageHeader, StatCard, Panel, SearchInput, Modal, Field,
  Notice, RoleNotice, Empty, AccessDenied, Switch, ROLE_LABEL, ROLE_CHIP, useLoad, fadeUp,
} from '../components/ui';

const ROLE_INFO = {
  admin: {
    tone: 'bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]',
    desc: 'Configures agents, tools, policies and users. Can execute gateway requests and run the lab.',
    can: ['Register agents & tools', 'Edit / activate / roll back policies', 'Execute gateway actions', 'Manage users & roles'],
  },
  analyst: {
    tone: 'bg-[#DDF4FB] text-[#0F766E] dark:bg-[#0B2F3B] dark:text-[#77D1FF]',
    desc: 'Investigates decisions and proves them. Cannot change configuration or execute new actions.',
    can: ['Search every decision', 'Run security test scenarios', 'Verify & export audit evidence', 'Inspect approvals read-only'],
  },
  approver: {
    tone: 'bg-[#FDF1D9] text-[#9A5B10] dark:bg-[#3A2A0C] dark:text-[#FCD34D]',
    desc: 'Decides sensitive actions. Sees exact arguments and must record a review reason.',
    can: ['View pending approvals', 'Approve or reject with a reason', 'See execution outcome', 'Read audit & reports'],
  },
};
const DEMO = [
  ['admin@aiguard.demo', 'Security Admin'],
  ['analyst@aiguard.demo', 'GRC Analyst'],
  ['approver@aiguard.demo', 'Human Approver'],
];

export default function Users() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const { data, err, loading, reload } = useLoad(() => isAdmin ? api.users() : Promise.resolve(null));
  const [q, setQ] = useState('');
  const [roleFilter, setRoleFilter] = useState('ALL');
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({ display_name: '', email: '', role: 'analyst', password: '' });
  const [confirm, setConfirm] = useState(null); // { user, nextActive }
  const [editingRole, setEditingRole] = useState(null); // user
  const [nextRole, setNextRole] = useState('analyst');
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);

  if (!isAdmin) return <AccessDenied roles="admin" />;
  if (loading && !data) return <Page><Loading text="Loading team members…" /></Page>;
  if (err) return <Page><ErrorBox e={err} onRetry={reload} /></Page>;

  const users = data || [];
  const filtered = users.filter((u) => (roleFilter === 'ALL' || u.role === roleFilter) && `${u.display_name} ${u.email}`.toLowerCase().includes(q.toLowerCase()));
  const stats = {
    total: users.length,
    admins: users.filter((u) => u.role === 'admin').length,
    active: users.filter((u) => u.is_active !== false).length,
    disabled: users.filter((u) => u.is_active === false).length,
  };

  const create = async (e) => {
    e.preventDefault(); setBusy(true); setMsg(null);
    try {
      const u = await api.createUser(form);
      setCreating(false);
      setForm({ display_name: '', email: '', role: 'analyst', password: '' });
      setMsg({ type: 'success', text: `${u.display_name} was created with the ${ROLE_LABEL[u.role]} role. Share the temporary password securely; there is no email delivery in this demo.` });
      reload();
    } catch (x) { setMsg({ type: 'error', text: x.message }); }
    finally { setBusy(false); }
  };

  const saveRole = async () => {
    setBusy(true); setMsg(null);
    try {
      await api.patchUser(editingRole.id, { role: nextRole });
      setMsg({ type: 'success', text: `${editingRole.display_name} is now ${ROLE_LABEL[nextRole]}. The change applies on their next request; the server re-checks RBAC every time.` });
      setEditingRole(null); reload();
    } catch (x) { setMsg({ type: 'error', text: x.message }); }
    finally { setBusy(false); }
  };

  const setActive = async () => {
    setBusy(true); setMsg(null);
    try {
      await api.patchUser(confirm.user.id, { is_active: confirm.nextActive });
      setMsg({ type: 'success', text: `${confirm.user.display_name} is now ${confirm.nextActive ? 'active' : 'disabled'}. ${confirm.nextActive ? 'They can sign in again.' : 'Their existing session is rejected on the next API call.'}` });
      setConfirm(null); reload();
    } catch (x) { setMsg({ type: 'error', text: x.message }); }
    finally { setBusy(false); }
  };

  return (<Page>
    <PageHeader icon={UsersIcon} title="Users & Roles" toneName="coral"
      subtitle="Who can do what in this workspace. Roles are stored on the server and re-checked on every request — a URL cannot grant a capability."
      chips={[
        <span key="admins" className="chip bg-[#FFEDE8] text-[#C4421B] dark:bg-[#3B1409] dark:text-[#FFB199]"><Crown size={12} />{stats.admins} admin{stats.admins === 1 ? '' : 's'}</span>,
        <span key="active" className="chip bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]">{stats.active} active</span>,
        <span key="rbac" className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Lock size={12} />server-enforced RBAC</span>,
      ]}
      actions={<button onClick={() => { setCreating(true); setMsg(null); }} className="btn-dark"><UserPlus size={16} />Add user</button>} />

    <RoleNotice role="admin">Admin: you can add users and change roles. You cannot demote or deactivate your own account — the server blocks it to avoid locking the workspace out.</RoleNotice>
    {msg && <Notice toneName={msg.type} onClose={() => setMsg(null)}>{msg.text}</Notice>}

    <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
      <StatCard icon={UsersIcon} label="Workspace users" value={stats.total} sub="One demo organisation" meta="org-1" toneName="coral" spark={[1, 2, 3, stats.total]} />
      <StatCard icon={Crown} label="Security admins" value={stats.admins} sub="Can execute & configure" meta="Least privilege" toneName="amber" spark={[1, 1, stats.admins]} />
      <StatCard icon={CheckCircle2} label="Active sessions allowed" value={stats.active} sub="Sign-in permitted" meta={`${stats.total ? Math.round(stats.active / stats.total * 100) : 0}%`} toneName="green" spark={[1, 2, stats.active]} />
      <StatCard icon={Ban} label="Disabled" value={stats.disabled} sub="Existing sessions are rejected" meta="Instant" toneName="copper" spark={[0, 0, stats.disabled]} />
    </div>

    <div className="grid gap-4 lg:grid-cols-3">
      {Object.entries(ROLE_INFO).map(([role, info], i) => (
        <motion.article key={role} {...fadeUp} transition={{ delay: i * 0.05 }} className="card flex flex-col gap-3 p-4">
          <div className="flex items-center gap-2">
            <span className={`flex h-10 w-10 items-center justify-center rounded-2xl ${info.tone}`}><UserCog size={18} /></span>
            <div><h2 className="font-title text-title-md">{ROLE_LABEL[role]}</h2><p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{role}</p></div>
            <span className="ml-auto chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">{users.filter((u) => u.role === role).length} user{users.filter((u) => u.role === role).length === 1 ? '' : 's'}</span>
          </div>
          <p className="text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{info.desc}</p>
          <ul className="mt-auto flex flex-col gap-1.5">{info.can.map((c) => <li key={c} className="flex items-start gap-2 text-label-md"><Check size={14} className="mt-0.5 shrink-0 text-[#15803D] dark:text-[#86EFAC]" />{c}</li>)}</ul>
        </motion.article>
      ))}
    </div>

    <div className="flex flex-wrap items-center justify-between gap-2">
      <div className="flex items-center gap-1 overflow-x-auto rounded-full border border-light-outline-variant bg-light-surface-container-low p-1 dark:border-dark-outline-variant dark:bg-dark-surface-container-low">
        {[['ALL', 'All'], ['admin', 'Admins'], ['analyst', 'Analysts'], ['approver', 'Approvers']].map(([k, l]) => (
          <button key={k} onClick={() => setRoleFilter(k)} className={`whitespace-nowrap rounded-full px-3 py-1.5 font-label text-label-md transition ${roleFilter === k ? 'bg-light-secondary text-light-on-secondary dark:bg-dark-secondary dark:text-dark-on-secondary' : 'text-light-on-surface-variant hover:bg-light-surface-container dark:text-dark-on-surface-variant dark:hover:bg-dark-surface-container'}`}>{l}</button>
        ))}
      </div>
      <SearchInput value={q} onChange={setQ} placeholder="Search name or email…" />
    </div>

    <motion.article {...fadeUp} className="card overflow-hidden">
      <div className="w-full overflow-x-auto">
        <table className="w-full min-w-[860px] text-left">
          <thead className="bg-light-surface-container-low dark:bg-dark-surface-container-low">
            <tr><th className="lbl">User</th><th className="lbl">Role</th><th className="lbl">Status</th><th className="lbl">Last sign-in</th><th className="lbl">Created</th><th className="lbl">Actions</th></tr>
          </thead>
          <tbody className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
            {filtered.map((u) => {
              const self = u.id === user.id;
              const active = u.is_active !== false;
              return (
                <tr key={u.id} className="transition hover:bg-light-surface-container-low dark:hover:bg-dark-surface-container-low">
                  <td className="cell">
                    <div className="flex items-center gap-2.5">
                      <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-charcoal font-title text-white dark:bg-dark-secondary dark:text-dark-on-secondary">{(u.display_name || '?')[0]}</span>
                      <div className="min-w-0"><p className="truncate font-label text-label-md">{u.display_name} {self && <span className="ml-1 chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">you</span>}</p><p className="truncate text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{u.email}</p></div>
                    </div>
                  </td>
                  <td className="cell"><span className={`chip ${ROLE_INFO[u.role]?.tone || ''}`}>{ROLE_LABEL[u.role] || u.role}</span></td>
                  <td className="cell"><span className={`chip ${active ? 'bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]' : 'bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant'}`}><span className={`h-1.5 w-1.5 rounded-full ${active ? 'bg-emerald-500' : 'bg-light-outline'}`} />{active ? 'Active' : 'Disabled'}</span></td>
                  <td className="cell whitespace-nowrap text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{u.last_login_at ? fmtDate(u.last_login_at) : 'never'}</td>
                  <td className="cell whitespace-nowrap text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{fmtDate(u.created_at)}</td>
                  <td className="cell">
                    {self ? <span className="inline-flex items-center gap-1 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Lock size={12} />self-protected</span> : (
                      <div className="flex flex-wrap items-center gap-1.5">
                        <button onClick={() => { setEditingRole(u); setNextRole(u.role); setMsg(null); }} className="rounded-full border border-light-outline-variant px-2.5 py-1 text-label-sm transition hover:border-light-primary hover:text-light-primary dark:border-dark-outline-variant"><Pencil size={11} className="mr-1 inline" />Role</button>
                        <button onClick={() => setConfirm({ user: u, nextActive: !active })} className={`rounded-full px-2.5 py-1 text-label-sm transition ${active ? 'border border-light-outline-variant text-light-on-surface-variant hover:border-light-error hover:text-light-error dark:border-dark-outline-variant' : 'bg-[#DCFCE7] text-[#15803D] hover:bg-[#BBF7D0] dark:bg-[#0D2A19] dark:text-[#86EFAC]'}`}>{active ? <><Ban size={11} className="mr-1 inline" />Disable</> : <><CheckCircle2 size={11} className="mr-1 inline" />Enable</>}</button>
                      </div>
                    )}
                  </td>
                </tr>
              );
            })}
            {!filtered.length && <tr><td colSpan={6} className="px-4 py-10 text-center text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">No users match that filter.</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="border-t border-light-outline-variant px-5 py-3 text-label-sm text-light-on-surface-variant dark:border-dark-outline-variant dark:text-dark-on-surface-variant">
        <ShieldCheck size={12} className="mr-1 inline" />Server-side RBAC: analyst & approver requests to admin routes return 403 regardless of what the browser shows.
      </div>
    </motion.article>

    <div className="grid gap-4 lg:grid-cols-2">
      <Panel icon={KeyRound} title="Demo accounts" subtitle="Seeded for this demo workspace. Password for each: demo1234" delay={0.06}>
        <div className="flex flex-col gap-2">
          {DEMO.map(([email, role]) => (
            <div key={email} className="flex items-center gap-2.5 rounded-xl bg-light-surface-container-low px-3 py-2.5 dark:bg-dark-surface-container-low">
              <Mail size={15} className="shrink-0 text-light-on-surface-variant dark:text-dark-on-surface-variant" />
              <div className="min-w-0 flex-1"><p className="truncate font-mono text-[11.5px]">{email}</p><p className="text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">{role}</p></div>
              <span className="chip bg-light-surface-container text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant">demo1234</span>
            </div>
          ))}
        </div>
        <p className="mt-3 text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><AlertTriangle size={12} className="mr-1 inline" />Demo login is disabled when NODE_ENV=production unless ALLOW_DEMO_LOGIN=true. Change seeded passwords before any shared deployment.</p>
      </Panel>

      <Panel icon={FileKey2} title="Role boundaries, in one table" subtitle="What the backend accepts — not just what the UI hides." delay={0.1}>
        <div className="overflow-x-auto rounded-xl border border-light-outline-variant dark:border-dark-outline-variant">
          <table className="w-full min-w-[420px] text-left">
            <thead className="bg-light-surface-container-low dark:bg-dark-surface-container-low"><tr><th className="lbl">Capability</th><th className="lbl">Admin</th><th className="lbl">Analyst</th><th className="lbl">Approver</th></tr></thead>
            <tbody className="divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
              {[
                ['Inspect decisions', true, true, true],
                ['Run gateway (execute)', true, false, false],
                ['Approve / reject', true, false, true],
                ['Edit policies & agents', true, false, false],
                ['Verify / export audit', true, true, false],
                ['Manage users', true, false, false],
              ].map(([cap, a, an, ap]) => (
                <tr key={cap}><td className="cell text-body-sm">{cap}</td>{[a, an, ap].map((ok, i) => <td key={i} className="cell">{ok ? <CheckCircle2 size={16} className="text-[#15803D] dark:text-[#86EFAC]" /> : <Ban size={15} className="text-light-on-surface-variant/50 dark:text-dark-on-surface-variant/50" />}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>

    {/* Create user */}
    <Modal open={creating} onClose={() => setCreating(false)} title="Add a workspace user" subtitle="The role determines what every API will accept." wide
      footer={<><button onClick={() => setCreating(false)} className="btn-ghost">Cancel</button><button onClick={create} disabled={busy || !form.display_name.trim() || !form.email.trim() || form.password.length < 8} className="btn-dark disabled:opacity-50">{busy ? 'Creating…' : <><UserPlus size={15} />Create user</>}</button></>}>
      <form onSubmit={create} className="flex flex-col gap-4">
        {msg && !editingRole && !confirm && <Notice toneName={msg.type} onClose={() => setMsg(null)}>{msg.text}</Notice>}
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Display name"><input value={form.display_name} onChange={(e) => setForm({ ...form, display_name: e.target.value })} placeholder="e.g. Sam Rivera" className="input" required /></Field>
          <Field label="Work email"><input value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} type="email" placeholder="sam@company.com" className="input" required /></Field>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Role" hint={ROLE_INFO[form.role]?.desc}><select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} className="input !rounded-xl">{Object.keys(ROLE_INFO).map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}</select></Field>
          <Field label="Temporary password" hint="Minimum 8 characters. No email delivery in this demo."><input value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} type="password" autoComplete="new-password" className="input" minLength={8} required /></Field>
        </div>
        <Notice toneName="info">The account is created active immediately. Share the password out-of-band; it is bcrypt-hashed at rest and never returned by the API.</Notice>
      </form>
    </Modal>

    {/* Change role */}
    <Modal open={!!editingRole} onClose={() => setEditingRole(null)} title={`Change role · ${editingRole?.display_name || ''}`} subtitle="Takes effect on the next API request."
      footer={<><button onClick={() => setEditingRole(null)} className="btn-ghost">Cancel</button><button onClick={saveRole} disabled={busy || nextRole === editingRole?.role} className="btn-dark disabled:opacity-50">{busy ? 'Saving…' : 'Save role'}</button></>}>
      {editingRole && <div className="flex flex-col gap-3">
        <div className="flex items-center gap-3 rounded-xl bg-light-surface-container-low p-3 dark:bg-dark-surface-container-low">
          <span className="flex h-10 w-10 items-center justify-center rounded-full bg-charcoal font-title text-white dark:bg-dark-secondary dark:text-dark-on-secondary">{editingRole.display_name[0]}</span>
          <div><p className="font-label text-label-lg">{editingRole.display_name}</p><p className="font-mono text-[11px] text-light-on-surface-variant dark:text-dark-on-surface-variant">{editingRole.email}</p></div>
          <span className={`chip ml-auto ${ROLE_INFO[editingRole.role]?.tone || ''}`}>{ROLE_LABEL[editingRole.role]}</span>
        </div>
        <Field label="New role"><select value={nextRole} onChange={(e) => setNextRole(e.target.value)} className="input !rounded-xl">{Object.keys(ROLE_INFO).map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}</select></Field>
        <Notice toneName={nextRole === 'admin' ? 'warning' : 'info'}>{ROLE_INFO[nextRole]?.desc}</Notice>
      </div>}
    </Modal>

    {/* Activate / deactivate */}
    <Modal open={!!confirm} onClose={() => setConfirm(null)} title={`${confirm?.nextActive ? 'Enable' : 'Disable'} ${confirm?.user?.display_name}?`} subtitle="This is a server-side account change."
      footer={<><button onClick={() => setConfirm(null)} className="btn-ghost">Cancel</button><button onClick={setActive} disabled={busy} className={`inline-flex items-center gap-2 rounded-full px-4 py-2.5 text-label-md font-label text-white transition disabled:opacity-60 ${confirm?.nextActive ? 'bg-[#15803D] hover:bg-[#166534]' : 'bg-light-error hover:opacity-90'}`}>{busy ? 'Saving…' : confirm?.nextActive ? <><CheckCircle2 size={15} />Enable account</> : <><Ban size={15} />Disable account</>}</button></>}>
      {confirm && <Notice toneName={confirm.nextActive ? 'success' : 'warning'}>
        {confirm.nextActive
          ? <>The account can sign in again. Its existing role ({ROLE_LABEL[confirm.user.role]}) is unchanged.</>
          : <>The next API call with this account's session is rejected with <span className="font-mono">401</span>. The user record and audit history are retained; nothing is deleted.</>}
      </Notice>}
    </Modal>
  </Page>);
}
