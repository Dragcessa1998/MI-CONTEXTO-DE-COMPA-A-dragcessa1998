"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

import { SESSION_TOKEN_KEY, incidentsApi } from "@/lib/incidents";
import { OnboardingApiError, onboardingApi, type OnboardingStep, type OnboardingSummary, type QuestionReply } from "@/lib/onboarding";

const card = "rounded-2xl border border-slate-200 bg-white p-5 shadow-sm";
const input = "mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm";
const primary = "rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60";
const day = (iso: string) => new Date(iso.length === 10 ? `${iso}T12:00:00` : iso).toLocaleDateString("es-ES", { day: "numeric", month: "long" });
const message = (error: unknown) => (error instanceof OnboardingApiError ? error.message : "Algo ha fallado. Inténtalo de nuevo.");

export default function Onboarding() {
  const [session, setSession] = useState<"loading" | "out" | "in">("loading");
  const [mine, setMine] = useState<OnboardingStep | null>(null);
  const [all, setAll] = useState<OnboardingSummary[] | null>(null);
  const [pending, setPending] = useState<OnboardingSummary[] | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const [step, list, waiting] = await Promise.all([onboardingApi.mine(), onboardingApi.all(), onboardingApi.pending()]);
      setMine(step);
      setAll(list);
      setPending(waiting);
      setError("");
      setLoaded(true);
    } catch (failure) {
      if (failure instanceof OnboardingApiError && failure.status === 401) {
        window.localStorage.removeItem(SESSION_TOKEN_KEY);
        setSession("out");
      } else setError(message(failure));
    }
  }, []);

  useEffect(() => setSession(window.localStorage.getItem(SESSION_TOKEN_KEY) ? "in" : "out"), []);
  useEffect(() => { if (session === "in") void load(); }, [session, load]);

  if (session === "loading") return <div className="h-48 animate-pulse rounded-2xl bg-slate-200/70" />;
  if (session === "out") return <Login onDone={() => setSession("in")} />;
  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs font-bold uppercase tracking-widest text-brand-600">RR. HH. · Patricia Solís</p>
        <h2 className="text-2xl font-extrabold text-slate-900">Incorporaciones</h2>
      </header>
      {error && <p role="alert" className="text-sm text-rose-700">{error} <button onClick={() => void load()} className="font-semibold underline">Reintentar</button></p>}
      {!!pending?.length && <Pending items={pending} reload={load} />}
      {all && <Team items={all} />}
      {mine && <Mine step={mine} reload={load} />}
      {loaded && !mine && !all && !pending?.length && <p className={card}>No tienes ningún onboarding asignado ni aprobaciones pendientes.</p>}
    </div>
  );
}

function Login({ onDone }: { onDone: () => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      const result = await incidentsApi.login(email, password);
      window.localStorage.setItem(SESSION_TOKEN_KEY, result.access_token);
      onDone();
    } catch {
      setError("No pudimos iniciar sesión. Revisa tus credenciales.");
    }
  }
  return (
    <form onSubmit={submit} className={`mx-auto max-w-lg space-y-4 ${card}`}>
      <h2 className="text-2xl font-extrabold text-slate-900">Incorporaciones</h2>
      <label className="block text-sm font-medium text-slate-700">Email<input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className={input} /></label>
      <label className="block text-sm font-medium text-slate-700">Contraseña<input type="password" required value={password} onChange={(e) => setPassword(e.target.value)} className={input} /></label>
      {error && <p role="alert" className="text-sm text-rose-700">{error}</p>}
      <button className={`w-full ${primary}`}>Iniciar sesión</button>
    </form>
  );
}

function Team({ items }: { items: OnboardingSummary[] }) {
  return (
    <section className={`overflow-x-auto ${card}`}>
      <h3 className="font-bold text-slate-900">Todas las incorporaciones</h3>
      <table className="mt-3 w-full text-left text-sm">
        <thead className="text-xs uppercase text-slate-500"><tr><th className="py-2 pr-4">Persona</th><th className="pr-4">Oficina</th><th className="pr-4">Etapa</th><th className="pr-4">Vence</th><th>Situación</th></tr></thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.id} className="border-t border-slate-100 align-top">
              <td className="py-3 pr-4"><strong className="block text-slate-900">{item.name}</strong><span className="text-slate-500">{item.position}</span></td>
              <td className="py-3 pr-4">{item.office}</td>
              <td className="py-3 pr-4">{item.status === "closed" ? "—" : `${item.stage} de 8 · ${item.stage_name}`}</td>
              <td className="py-3 pr-4">{item.status === "closed" ? "—" : day(item.due)}</td>
              <td className="py-3">
                {item.status === "closed" ? <Tag tone="green">Cerrado</Tag> : item.blocked.length === 0 ? <Tag tone="blue">En marcha</Tag>
                  : item.blocked.map((reason) => <Tag key={reason} tone={reason === "fuera de plazo" ? "red" : "amber"}>{reason}</Tag>)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {items.length === 0 && <p className="mt-3 text-sm text-slate-500">Todavía no hay incorporaciones.</p>}
    </section>
  );
}

function Tag({ tone, children }: { tone: "green" | "blue" | "red" | "amber"; children: React.ReactNode }) {
  const tones = { green: "bg-emerald-100 text-emerald-800", blue: "bg-blue-100 text-blue-800", red: "bg-rose-100 text-rose-800", amber: "bg-amber-100 text-amber-900" };
  return <span className={`mb-1 mr-1 inline-block rounded-full px-2.5 py-1 text-xs font-semibold ${tones[tone]}`}>{children}</span>;
}

function Pending({ items, reload }: { items: OnboardingSummary[]; reload: () => Promise<void> }) {
  return (
    <section className={card}>
      <h3 className="font-bold text-slate-900">Esperan tu decisión</h3>
      <ul className="mt-3 space-y-3">{items.map((item) => <Decision key={`${item.id}-${item.token}`} item={item} reload={reload} />)}</ul>
    </section>
  );
}

function Decision({ item, reload }: { item: OnboardingSummary; reload: () => Promise<void> }) {
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function decide(decision: "approve" | "reject") {
    setBusy(true);
    setError("");
    try {
      await onboardingApi.decide(item.id, item.token ?? "", decision, comment);
      await reload();
    } catch (failure) {
      setError(message(failure));
    } finally {
      setBusy(false);
    }
  }
  return (
    <li className="rounded-xl border border-slate-200 p-4 text-sm">
      <strong className="text-slate-900">{item.name}</strong> · {item.stage_name}
      <label className="mt-2 block text-slate-700">Comentario (obligatorio si rechazas)<input maxLength={500} value={comment} onChange={(e) => setComment(e.target.value)} className={input} /></label>
      {error && <p role="alert" className="mt-2 text-rose-700">{error}</p>}
      <div className="mt-3 flex gap-2">
        <button disabled={busy} onClick={() => void decide("approve")} className={primary}>{item.stage === 1 ? "Documentación recibida" : item.stage === 2 ? "Acuerdo firmado" : "Aprobar"}</button>
        <button disabled={busy || !comment.trim()} onClick={() => void decide("reject")} className="rounded-lg border border-slate-300 px-4 py-2.5 font-semibold text-slate-700 disabled:opacity-60">Rechazar</button>
      </div>
    </li>
  );
}

function Mine({ step, reload }: { step: OnboardingStep; reload: () => Promise<void> }) {
  return (
    <div className="grid gap-6 xl:grid-cols-[280px_1fr]">
      <section className={card}>
        <h3 className="font-bold text-slate-900">Tu recorrido</h3>
        <ol className="mt-3 space-y-2 text-sm">
          {step.stages.map((stage) => (
            <li key={stage.number} aria-current={stage.status === "current" ? "step" : undefined}
              className={`rounded-lg px-3 py-2 ${stage.status === "current" ? "bg-brand-600 text-white" : stage.status === "done" ? "bg-emerald-50 text-emerald-900" : "bg-slate-50 text-slate-600"}`}>
              <span className="font-semibold">{stage.number}. {stage.name}</span>
              <span className="block text-xs">{stage.status === "done" ? "Completada" : `Hasta el ${day(stage.due)}`}</span>
            </li>
          ))}
        </ol>
      </section>
      <div className="space-y-6">
        {step.comment && <p className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950"><strong>Comentario de tu revisión:</strong> {step.comment}</p>}
        {step.status === "closed" ? <p className={card}>Has terminado tu onboarding.</p>
          : step.questions.length > 0 ? <Check key={step.token} step={step} reload={reload} />
            : <section className={card}><h3 className="font-bold text-slate-900">{step.stage_name}</h3><p className="mt-2 text-sm text-slate-600">No tienes que hacer nada ahora: {step.blocked.find((b) => b.startsWith("espera")) ?? "el agente está preparando el paso"}.</p><button onClick={() => void reload()} className="mt-3 text-sm font-semibold text-brand-600 underline">Actualizar</button></section>}
        <Ask />
      </div>
    </div>
  );
}

function Check({ step, reload }: { step: OnboardingStep; reload: () => Promise<void> }) {
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await onboardingApi.answer(step.token ?? "", step.questions.map((_, i) => answers[i]));
      await reload();
    } catch (failure) {
      setError(message(failure));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className={card}>
      <h3 className="text-lg font-bold text-slate-900">{step.stage_name}</h3>
      {step.review.length > 0 && (
        <div className="mt-3 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950">
          <strong>No has llegado al mínimo. Repasa esto antes de repetir:</strong>
          {step.review.map((s) => <p key={s.heading} className="mt-2"><b>{s.heading}.</b> {s.text}</p>)}
        </div>
      )}
      {step.content.map((s) => <div key={s.heading} className="mt-4"><h4 className="font-semibold text-slate-900">{s.heading}</h4><p className="text-sm leading-6 text-slate-700">{s.text}</p></div>)}
      <form onSubmit={submit} className="mt-6 space-y-5 border-t border-slate-200 pt-5">
        <h4 className="font-bold text-slate-900">Comprobación</h4>
        {step.questions.map((q, i) => (
          <fieldset key={q.question} className="text-sm">
            <legend className="font-medium text-slate-900">{i + 1}. {q.question}</legend>
            {q.options.map((option, j) => (
              <label key={option} className="mt-1.5 flex items-start gap-2 text-slate-700">
                <input type="radio" required name={`q${i}`} checked={answers[i] === j} onChange={() => setAnswers({ ...answers, [i]: j })} className="mt-1" />{option}
              </label>
            ))}
          </fieldset>
        ))}
        {error && <p role="alert" className="text-sm text-rose-700">{error}</p>}
        <button disabled={busy} className={primary}>{busy ? "Enviando…" : "Enviar respuestas"}</button>
      </form>
    </section>
  );
}

function Ask() {
  const [question, setQuestion] = useState("");
  const [reply, setReply] = useState<QuestionReply | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setReply(null);
    try {
      setReply(await onboardingApi.ask(question));
    } catch (failure) {
      setError(message(failure));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className={card}>
      <h3 className="font-bold text-slate-900">¿Tienes una duda?</h3>
      <form onSubmit={submit} className="mt-2 flex flex-wrap items-end gap-3">
        <label className="min-w-64 flex-1 text-sm text-slate-700">Se responde con la documentación oficial<input required minLength={3} maxLength={500} value={question} onChange={(e) => setQuestion(e.target.value)} className={input} /></label>
        <button disabled={busy} className={primary}>{busy ? "Buscando…" : "Preguntar"}</button>
      </form>
      {error && <p role="alert" className="mt-3 text-sm text-rose-700">{error}</p>}
      {reply && <div role="status" className="mt-3 rounded-xl bg-slate-50 p-4 text-sm text-slate-800"><p>{reply.answer}</p>{reply.sources.length > 0 && <p className="mt-2 text-xs text-slate-500">Fuente: {reply.sources.join("; ")}</p>}</div>}
    </section>
  );
}
