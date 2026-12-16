import { createContext, useContext, useEffect, useState } from 'react';
import { api } from '../lib/api';
const Ctx = createContext(null);
export function AuthProvider({ children }) {
  // Dark charcoal is the default brand experience; light mode remains opt-in.
  const [user, setUser] = useState(null); const [caps, setCaps] = useState(null); const [loading, setLoading] = useState(true); const [dark, setDark] = useState(() => localStorage.getItem('ag-dark') !== '0');
  useEffect(() => { document.documentElement.classList.toggle('dark', dark); localStorage.setItem('ag-dark', dark ? '1' : '0'); }, [dark]);
  useEffect(() => { api.me().then((r) => { setUser(r.user); setCaps(r.capabilities); }).catch(() => {}).finally(() => setLoading(false)); }, []);
  const login = async (fn) => { const r = await fn(); setUser(r.user); const me = await api.me(); setCaps(me.capabilities); return r.user; };
  const logout = async () => { try { await api.logout(); } catch {} setUser(null); setCaps(null); };
  const refresh = async () => { const me = await api.me(); setUser(me.user); setCaps(me.capabilities); return me.user; };
  return <Ctx.Provider value={{ user, caps, loading, dark, setDark, login, logout, refresh }}>{children}</Ctx.Provider>;
}
export const useAuth = () => useContext(Ctx);
