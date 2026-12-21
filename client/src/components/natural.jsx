import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Sparkles, RotateCw, CheckCircle2, AlertTriangle, Info, ChevronDown, Loader2,
  HelpCircle, Wand2, ShieldCheck,
} from 'lucide-react';
import { api } from '../lib/api';
import { Notice } from './ui';

const INTERPRETERS = {
  gateway: (body) => api.interpretGateway(body),
  policy: (body) => api.interpretPolicy(body),
  'policy-conditions': (body) => api.interpretConditions(body),
  tool: (body) => api.interpretTool(body),
  agent: (body) => api.interpretAgent(body),
};

/**
 * Ask the backend to turn a plain-English request into the exact payload the
 * existing APIs accept. Debounced, read-only and safe to call on every edit.
 * Stale responses are discarded so the preview always matches the current text.
 */
export function useNlInterpreter({ kind, text, answers, extra, enabled = true, delay = 350 }) {
  const trimmed = String(text || '').trim();
  const answersKey = JSON.stringify(answers && Object.keys(answers).length ? answers : {});
  const extraKey = JSON.stringify(extra || {});
  const sig = `${kind}|${trimmed}|${answersKey}|${extraKey}`;
  const [state, setState] = useState({ loading: false, result: null, error: null, sig: '', text: '' });
  const [nonce, setNonce] = useState(0);
  const seq = useRef(0);

  useEffect(() => {
    const id = ++seq.current;
    if (!enabled || !trimmed) {
      setState({ loading: false, result: null, error: null, sig, text: trimmed });
      return undefined;
    }
    setState((prev) => ({
      loading: true,
      // Keep the previous preview only while the request text is unchanged
      // (for example while a follow-up answer is being typed) so the
      // follow-up inputs stay mounted and keep focus.
      result: prev.text === trimmed ? prev.result : null,
      error: null,
      sig,
      text: trimmed,
    }));
    const timer = setTimeout(async () => {
      try {
        const body = { text: trimmed };
        if (answersKey !== '{}') body.answers = JSON.parse(answersKey);
        if (extraKey !== '{}') Object.assign(body, JSON.parse(extraKey));
        const result = await INTERPRETERS[kind](body);
        if (seq.current === id) setState({ loading: false, result, error: null, sig, text: trimmed });
      } catch (e) {
        if (seq.current === id) {
          setState({
            loading: false, result: null,
            error: e?.message || 'I could not understand that request. Please try again.',
            sig, text: trimmed,
          });
        }
      }
    }, delay);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sig, enabled, nonce, delay]);

  const retry = useCallback(() => setNonce((n) => n + 1), []);
  const fresh = state.sig === sig;
  const pending = enabled && !!trimmed && (!fresh || state.loading);
  const showable = enabled
    ? fresh
      ? state.result
      : state.text === trimmed
        ? state.result
        : null
    : null;
  return {
    loading: pending,
    result: showable,
    error: fresh ? state.error : null,
    retry,
  };
}

/** Small clickable examples that fill the plain-English box. */
export function ExampleChips({ examples = [], onPick, label = 'Try an example', disabled = false, className = '' }) {
  if (!examples.length) return null;
  return (
    <div className={`flex flex-col gap-1.5 ${className}`}>
      <span className="flex items-center gap-1.5 font-label text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
        <Wand2 size={12} />{label}
      </span>
      <div className="flex flex-wrap gap-1.5">
        {examples.map((ex) => {
          const text = typeof ex === 'string' ? ex : ex.text;
          const title = typeof ex === 'string' ? ex : ex.label;
          return (
            <button key={text} type="button" disabled={disabled}
              onClick={() => onPick?.(text)}
              title={text === title ? undefined : text}
              className="max-w-full truncate rounded-full border border-light-outline-variant bg-light-surface-container-low px-2.5 py-1 text-left text-label-sm text-light-on-surface-variant transition hover:border-light-primary hover:text-light-primary disabled:opacity-50 dark:border-dark-outline-variant dark:bg-dark-surface-container-low dark:text-dark-on-surface-variant dark:hover:border-dark-primary dark:hover:text-dark-primary">
              {title}
            </button>
          );
        })}
      </div>
    </div>
  );
}

/** Follow-up questions for the essential details that are still missing. */
export function FollowUpQuestions({ result, answers = {}, onAnswer, disabled = false }) {
  const missing = result?.missing || [];
  if (!missing.length) return null;
  return (
    <div className="flex flex-col gap-3 rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-3.5 dark:border-[#713F12] dark:bg-[#2A2008]">
      <p className="flex items-center gap-1.5 font-label text-label-md text-[#92400E] dark:text-[#FDE047]">
        <HelpCircle size={15} />A little more information is needed
      </p>
      {missing.map((m) => {
        const value = answers[m.field] ?? '';
        return (
          <div key={m.field} className="flex flex-col gap-1.5">
            <label className="flex flex-col gap-1.5">
              <span className="font-label text-label-md text-[#92400E] dark:text-[#FDE047]">{m.question}</span>
              {m.options?.length ? (
                <div className="flex flex-wrap gap-1.5">
                  {m.options.map((opt) => (
                    <button key={opt.value} type="button" disabled={disabled}
                      onClick={() => onAnswer?.(m.field, opt.value)}
                      aria-pressed={String(value) === String(opt.value)}
                      className={`rounded-full border px-3 py-1.5 text-label-sm font-label transition disabled:opacity-50 ${String(value) === String(opt.value) ? 'border-[#B45309] bg-[#FEF3C7] text-[#92400E] dark:border-[#FCD34D] dark:bg-[#3A2A0C] dark:text-[#FDE047]' : 'border-[#FDE68A] bg-white/60 text-[#92400E] hover:border-[#B45309] dark:border-[#713F12] dark:bg-[#2A2008] dark:text-[#FDE047]'}`}>
                      {opt.label}
                    </button>
                  ))}
                </div>
              ) : (
                <input value={value} disabled={disabled}
                  onChange={(e) => onAnswer?.(m.field, e.target.value)}
                  placeholder={m.example ? `For example: ${m.example}` : 'Type your answer'}
                  aria-label={m.question}
                  className="input !rounded-xl" />
              )}
            </label>
            {m.hint && <span className="text-label-sm text-[#92400E]/80 dark:text-[#FDE047]/70">{m.hint}</span>}
          </div>
        );
      })}
      {onAnswer && <p className="text-label-sm text-[#92400E]/80 dark:text-[#FDE047]/70">I will update the preview as soon as you answer.</p>}
    </div>
  );
}

/**
 * Shows the interpreted request in plain English before anything important is
 * submitted: summary, details, assumptions, warnings, follow-ups and the raw
 * payload only on demand.
 */
export function InterpreterCard({
  result, loading, error, onRetry, answers = {}, onAnswer,
  heading = 'What I understood', idleHint, onPickExample,
  submitLabel = 'Ready', hideTechnical = false,
}) {
  const hasMissing = !!result?.missing?.length;
  const ready = !!result?.payload && !hasMissing && !result?.error;
  const cardTone = error || result?.error
    ? 'border-[#FECACA] bg-[#FEF2F2]/60 dark:border-[#7F1D1D] dark:bg-[#2A0E0E]/50'
    : ready
      ? 'border-[#A7F3E5] bg-[#E8FAF6]/70 dark:border-[#115E57] dark:bg-[#063B36]/40'
      : 'border-light-outline-variant bg-light-surface-container-low dark:border-dark-outline-variant dark:bg-dark-surface-container-low';

  if (!result && !loading && !error) {
    return (
      <div className="flex items-start gap-2.5 rounded-xl border border-dashed border-light-outline-variant px-3.5 py-3 text-body-sm text-light-on-surface-variant dark:border-dark-outline-variant dark:text-dark-on-surface-variant">
        <Sparkles size={16} className="mt-0.5 shrink-0 text-light-primary dark:text-dark-primary" />
        <span>{idleHint || 'Type what you want to do in normal English. I will show you what I understood before anything is sent.'}</span>
      </div>
    );
  }

  return (
    <section aria-live="polite" className={`flex flex-col gap-3 rounded-2xl border p-4 ${cardTone}`}>
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-1.5 font-label text-label-lg text-light-on-surface dark:text-dark-on-surface">
          <Sparkles size={15} className="text-light-primary dark:text-dark-primary" />{heading}
        </h3>
        <div className="flex items-center gap-1.5">
          {loading && <span className="chip bg-white/70 text-light-on-surface-variant dark:bg-dark-surface-container dark:text-dark-on-surface-variant"><Loader2 size={12} className="animate-spin" />Understanding…</span>}
          {!loading && ready && <span className="chip bg-[#DCFCE7] text-[#15803D] dark:bg-[#0D2A19] dark:text-[#86EFAC]"><CheckCircle2 size={12} />{submitLabel}</span>}
          {!loading && result && !ready && !result.error && hasMissing && <span className="chip bg-[#FEF9C3] text-[#A16207] dark:bg-[#33270A] dark:text-[#FDE047]"><HelpCircle size={12} />Needs one more detail</span>}
        </div>
      </header>

      {error && (
        <Notice toneName="error">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span>{error}</span>
            {onRetry && <button type="button" onClick={onRetry} className="inline-flex items-center gap-1 rounded-full border border-current px-2.5 py-1 text-label-sm font-label hover:opacity-80"><RotateCw size={12} />Try again</button>}
          </div>
        </Notice>
      )}

      {!error && result?.error && (
        <Notice toneName="warning">
          <span>{result.error}</span>
          {onPickExample && result.examples?.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {result.examples.slice(0, 3).map((ex) => (
                <button key={ex} type="button" onClick={() => onPickExample(ex)}
                  className="rounded-full border border-current/30 bg-white/50 px-2.5 py-0.5 text-label-sm hover:bg-white/80 dark:bg-black/20 dark:hover:bg-black/30">“{ex}”</button>
              ))}
            </div>
          )}
        </Notice>
      )}

      {!error && !result && loading && (
        <div className="flex items-center gap-2 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">
          <Loader2 size={15} className="animate-spin" />Reading your request…
        </div>
      )}

      {!error && result?.summary && (
        <p className="text-body-md font-label text-light-on-surface dark:text-dark-on-surface">{result.summary}</p>
      )}

      {!error && !!result?.details?.length && (
        <dl className="grid gap-2 sm:grid-cols-2">
          {result.details.map((d) => (
            <div key={d.label} className="min-w-0 rounded-xl border border-light-outline-variant/70 bg-white/55 px-3 py-2 dark:border-dark-outline-variant/70 dark:bg-dark-surface-container/50">
              <dt className="text-[10px] font-label uppercase tracking-[.08em] text-light-on-surface-variant dark:text-dark-on-surface-variant">{d.label}</dt>
              <dd className="mt-0.5 break-words text-body-sm text-light-on-surface dark:text-dark-on-surface">{d.value ?? '—'}</dd>
            </div>
          ))}
        </dl>
      )}

      {!error && !!result?.assumptions?.length && (
        <div className="flex flex-col gap-1 rounded-xl bg-white/55 px-3 py-2 text-body-sm dark:bg-dark-surface-container/50">
          <p className="flex items-center gap-1 font-label text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant"><Info size={12} />Sensible defaults I applied</p>
          <ul className="flex list-disc flex-col gap-0.5 pl-5 text-light-on-surface-variant dark:text-dark-on-surface-variant">
            {result.assumptions.map((a, i) => <li key={i}>{a}</li>)}
          </ul>
        </div>
      )}

      {!error && !!result?.warnings?.length && (
        <Notice toneName="warning">
          <ul className="flex list-disc flex-col gap-0.5 pl-4">
            {result.warnings.map((w, i) => <li key={i}>{w}</li>)}
          </ul>
        </Notice>
      )}

      {!error && hasMissing && (
        <FollowUpQuestions result={result} answers={answers} onAnswer={onAnswer} disabled={loading} />
      )}

      {!error && !hasMissing && ready && result?.payload && !hideTechnical && (
        <details className="group rounded-xl border border-light-outline-variant/70 bg-white/40 px-3 py-2 dark:border-dark-outline-variant/70 dark:bg-dark-surface-container/40">
          <summary className="flex cursor-pointer list-none items-center gap-1.5 text-label-sm font-label text-light-on-surface-variant hover:text-light-on-surface dark:text-dark-on-surface-variant dark:hover:text-dark-on-surface">
            <ChevronDown size={13} className="transition group-open:rotate-180" />Technical details (shown for transparency)
          </summary>
          <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-light-surface-container-low p-2.5 font-mono text-[11px] leading-relaxed text-light-on-surface-variant dark:bg-dark-surface-container-low dark:text-dark-on-surface-variant">{JSON.stringify(result.payload, null, 2)}</pre>
        </details>
      )}
      {!error && ready && !result?.payload && (
        <p className="flex items-center gap-1.5 text-label-sm text-[#15803D] dark:text-[#86EFAC]"><ShieldCheck size={13} />Looks good — nothing will happen until you press the button below.</p>
      )}
    </section>
  );
}

/** Option tab switcher used by the plain-English / advanced manual forms. */
export function PlainAdvancedTabs({ mode, onChange, labels = ['Plain English', 'Advanced details'] }) {
  return (
    <div className="flex items-center gap-1 rounded-full border border-light-outline-variant bg-light-surface-container-low p-1 dark:border-dark-outline-variant dark:bg-dark-surface-container-low" role="tablist" aria-label="Input mode">
      {[['natural', labels[0]], ['manual', labels[1]]].map(([key, label]) => (
        <button key={key} type="button" role="tab" aria-selected={mode === key} onClick={() => onChange(key)}
          className={`flex-1 whitespace-nowrap rounded-full px-3 py-1.5 font-label text-label-md transition ${mode === key ? 'bg-light-secondary text-light-on-secondary shadow-sm dark:bg-dark-secondary dark:text-dark-on-secondary' : 'text-light-on-surface-variant hover:bg-light-surface-container dark:text-dark-on-surface-variant dark:hover:bg-dark-surface-container'}`}>
          {label}
        </button>
      ))}
    </div>
  );
}

/** Small helper for the "Required details" hint block in plain English. */
export function PlainHint({ children }) {
  return (
    <p className="flex items-start gap-1.5 rounded-xl bg-light-surface-container-low px-3 py-2 text-body-sm text-light-on-surface-variant dark:bg-dark-surface-container-low dark:text-dark-on-surface-variant">
      <Info size={14} className="mt-0.5 shrink-0" />{children}
    </p>
  );
}

export function AlertLine({ children, tone = 'info' }) {
  return <Notice toneName={tone}>{children}</Notice>;
}

export const NL_ICON = { Sparkles, AlertTriangle };
