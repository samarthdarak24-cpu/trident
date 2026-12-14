import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { useAuth } from './AuthContext';

const API_BASE = (import.meta.env.VITE_API_URL || '') + '/api/v1';
const MAX_EVENTS = 60;
const LiveContext = createContext({ status: 'idle', head: 0, lastEvent: null, events: [], ready: null });

/**
 * One EventSource per signed-in tab. The server tails persisted audit rows, so a
 * reconnecting client can replay from Last-Event-ID (`?last=`) without losing
 * decisions and without ever receiving synthetic traffic.
 */
export function LiveProvider({ children }) {
  const { user } = useAuth();
  const [state, setState] = useState({ status: 'idle', head: 0, lastEvent: null, events: [], ready: null });
  const sourceRef = useRef(null);
  const timerRef = useRef(null);
  const lastSeqRef = useRef(0);
  const attemptRef = useRef(0);
  const generationRef = useRef(0);

  const close = useCallback(() => {
    clearTimeout(timerRef.current);
    sourceRef.current?.close();
    sourceRef.current = null;
  }, []);

  useEffect(() => {
    if (!user) {
      close();
      lastSeqRef.current = 0;
      attemptRef.current = 0;
      setState({ status: 'idle', head: 0, lastEvent: null, events: [], ready: null });
      return undefined;
    }

    const generation = ++generationRef.current;
    let disposed = false;

    const schedule = () => {
      if (disposed || generation !== generationRef.current) return;
      const delay = Math.min(15000, 1000 * 2 ** Math.min(attemptRef.current, 4));
      attemptRef.current += 1;
      setState((prev) => ({ ...prev, status: 'reconnecting' }));
      clearTimeout(timerRef.current);
      timerRef.current = setTimeout(connect, delay);
    };

    const connect = () => {
      if (disposed || generation !== generationRef.current) return;
      close();
      const resumed = lastSeqRef.current > 0;
      const url = `${API_BASE}/events/stream${resumed ? `?last=${lastSeqRef.current}` : ''}`;
      const source = new EventSource(url, { withCredentials: true });
      sourceRef.current = source;
      setState((prev) => ({ ...prev, status: resumed ? 'reconnecting' : 'connecting' }));

      source.addEventListener('ready', (event) => {
        if (disposed) return;
        attemptRef.current = 0;
        let payload = {};
        try { payload = JSON.parse(event.data); } catch { payload = {}; }
        const head = Number(payload.head || 0);
        if (!resumed) lastSeqRef.current = head;
        setState((prev) => ({ ...prev, status: 'live', head, ready: payload }));
      });

      source.addEventListener('audit', (event) => {
        if (disposed) return;
        let payload = null;
        try { payload = JSON.parse(event.data); } catch { return; }
        const seq = Number(payload.sequence_number || 0);
        if (seq && seq <= lastSeqRef.current) return;
        if (seq) lastSeqRef.current = seq;
        setState((prev) => {
          const next = prev.events.some((item) => item.id === payload.id)
            ? prev.events
            : [...prev.events, payload].slice(-MAX_EVENTS);
          return { ...prev, status: 'live', head: Math.max(prev.head, seq), lastEvent: payload, events: next };
        });
      });

      source.addEventListener('stream_error', (event) => {
        if (disposed) return;
        let payload = {};
        try { payload = JSON.parse(event.data); } catch { payload = {}; }
        setState((prev) => ({ ...prev, status: 'degraded', ready: { ...(prev.ready || {}), stream_error: payload.error } }));
      });

      source.addEventListener('reconnect', () => {
        if (disposed) return;
        close();
        schedule();
      });

      source.onerror = () => {
        if (disposed) return;
        close();
        setState((prev) => ({ ...prev, status: 'reconnecting' }));
        schedule();
      };
    };

    connect();
    return () => {
      disposed = true;
      if (generation === generationRef.current) close();
    };
  }, [user?.id, close]); // eslint-disable-line react-hooks/exhaustive-deps

  return <LiveContext.Provider value={state}>{children}</LiveContext.Provider>;
}

export const useLiveEvents = () => useContext(LiveContext);

/** Debounced reload whenever a new real audit event arrives. */
export function useLiveRefresh(reload, eventTypes = null) {
  const { lastEvent } = useLiveEvents();
  const reloadRef = useRef(reload);
  const typesRef = useRef(eventTypes);
  const timerRef = useRef(null);
  const seenRef = useRef(null);
  reloadRef.current = reload;
  typesRef.current = eventTypes;
  useEffect(() => {
    if (!lastEvent || lastEvent.id === seenRef.current) return;
    seenRef.current = lastEvent.id;
    const types = typesRef.current;
    if (types && !types.includes(lastEvent.event_type)) return;
    clearTimeout(timerRef.current);
    timerRef.current = setTimeout(() => reloadRef.current?.(), 450);
  }, [lastEvent]);
  useEffect(() => () => clearTimeout(timerRef.current), []);
}
