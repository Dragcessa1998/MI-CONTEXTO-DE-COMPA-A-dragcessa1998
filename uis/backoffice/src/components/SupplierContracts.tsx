"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

import { useAuth } from "@/components/AuthProvider";
import Markdown from "@/components/Markdown";
import { PlatformError, contractsApi, type Alert, type Communication, type Decision } from "@/lib/platform";

const card = "rounded-2xl border border-slate-200 bg-white p-5 shadow-sm";
const input = "mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm";
const primary = "rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60";
const secondary = "rounded-lg border border-slate-300 px-4 py-2.5 text-sm font-semibold text-slate-700 disabled:opacity-60";
const message = (error: unknown) => (error instanceof PlatformError ? error.message : "Algo ha fallado. Inténtalo de nuevo.");
const STATUS: Record<string, string> = { pending: "Espera aprobación", approved: "Aprobada", rejected: "Rechazada", sent: "Aprobada y en el buzón de salida" };

export default function SupplierContracts() {
  const [suppliers, setSuppliers] = useState<Array<{ id: string; name: string }>>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [communications, setCommunications] = useState<Communication[]>([]);
  const [error, setError] = useState("");
  const [denied, setDenied] = useState(false);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [names, notices, messages] = await Promise.all([contractsApi.suppliers(), contractsApi.alerts(), contractsApi.communications()]);
      setSuppliers(names);
      setAlerts(notices.reverse());
      setCommunications(messages);
      setError("");
    } catch (failure) {
      setDenied(failure instanceof PlatformError && failure.status === 403);
      setError(message(failure));
    }
  }, []);
  useEffect(() => { void load(); }, [load]);

  async function checkAlerts() {
    setBusy(true);
    try {
      await contractsApi.runAlerts();
      await new Promise((resolve) => setTimeout(resolve, 1500));
      await load();
    } catch (failure) {
      setError(message(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <h2 className="text-2xl font-extrabold text-slate-900">Contratos y precios de proveedores</h2>
        <p className="mt-1 text-sm text-slate-600">Dos especialistas consultan los precios y los contratos. Nada sale hacia un proveedor sin aprobación.</p>
      </header>
      {error && <p role="alert" className="text-sm text-rose-700">{error}</p>}
      {!denied && (
        <>
          <Ask />
          <section className={card}>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="font-bold text-slate-900">Avisos</h3>
              <button disabled={busy} onClick={() => void checkAlerts()} className={secondary}>{busy ? "Revisando…" : "Revisar precios y plazos"}</button>
            </div>
            {alerts.length === 0 ? <p className="mt-3 text-sm text-slate-600">Todavía no hay avisos.</p>
              : <ul className="mt-3 space-y-2">{alerts.map((a) => <li key={a.id}><details className="rounded-xl border border-slate-200 p-3 text-sm"><summary className="cursor-pointer font-medium text-slate-900">{a.subject}</summary><div className="mt-3"><Markdown text={a.body} /></div></details></li>)}</ul>}
          </section>
          <Draft suppliers={suppliers} reload={load} />
          <section className={card}>
            <h3 className="font-bold text-slate-900">Comunicaciones</h3>
            {communications.length === 0 ? <p className="mt-3 text-sm text-slate-600">Todavía no hay borradores.</p>
              : <ul className="mt-3 space-y-4">{communications.map((c) => <Item key={c.id} item={c} reload={load} />)}</ul>}
          </section>
        </>
      )}
    </div>
  );
}

function Ask() {
  const [question, setQuestion] = useState("¿JobReach Pro puede subirnos un 8 %?");
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setAnswer("");
    try {
      setAnswer((await contractsApi.ask(question)).text);
    } catch (failure) {
      setError(message(failure));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className={card}>
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
        <label className="min-w-64 flex-1 text-sm font-medium text-slate-700">Pregunta sobre un proveedor<input required minLength={3} maxLength={500} value={question} onChange={(e) => setQuestion(e.target.value)} className={input} /></label>
        <button disabled={busy} className={primary}>{busy ? "Consultando…" : "Preguntar"}</button>
      </form>
      {error && <p role="alert" className="mt-3 text-sm text-rose-700">{error}</p>}
      {answer && <div role="status" className="mt-4 border-t border-slate-200 pt-4"><Markdown text={answer} /></div>}
    </section>
  );
}

function Draft({ suppliers, reload }: { suppliers: Array<{ id: string; name: string }>; reload: () => Promise<void> }) {
  const [supplier, setSupplier] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await contractsApi.draft(supplier, note);
      setNote("");
      await reload();
    } catch (failure) {
      setError(message(failure));
    } finally {
      setBusy(false);
    }
  }
  return (
    <form onSubmit={submit} className={card}>
      <h3 className="font-bold text-slate-900">Preparar una comunicación</h3>
      <div className="mt-3 grid gap-3 md:grid-cols-[240px_1fr]">
        <label className="text-sm text-slate-700">Proveedor<select required value={supplier} onChange={(e) => setSupplier(e.target.value)} className={input}><option value="">Elige uno</option>{suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
        <label className="text-sm text-slate-700">Nota para el proveedor (opcional)<input maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} className={input} /></label>
      </div>
      {error && <p role="alert" className="mt-3 text-sm text-rose-700">{error}</p>}
      <button disabled={busy} className={`mt-3 ${primary}`}>{busy ? "Preparando…" : "Crear borrador"}</button>
    </form>
  );
}

function Item({ item, reload }: { item: Communication; reload: () => Promise<void> }) {
  const { user } = useAuth();
  const [comments, setComments] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const missing = item.required.filter((name) => !item.approved.includes(name));
  const mine = item.status === "pending" && missing.includes(user?.profile.name ?? "");
  async function decide(decision: Decision) {
    setBusy(true);
    setError("");
    try {
      await contractsApi.decide(item.id, decision, comments);
      await reload();
    } catch (failure) {
      setError(message(failure));
    } finally {
      setBusy(false);
    }
  }
  return (
    <li className="rounded-xl border border-slate-200 p-4 text-sm text-slate-700">
      <strong className="text-slate-900">{item.subject}</strong>
      <p>{STATUS[item.status] ?? item.status}{item.status === "pending" ? `: falta ${missing.join(" y ")}` : ""}</p>
      {item.notice && <p className="mt-2 rounded-lg bg-amber-50 p-2 text-amber-950">{item.notice}</p>}
      <p className="mt-3 whitespace-pre-wrap rounded-lg bg-slate-50 p-3">{item.body}</p>
      {mine && (
        <>
          <label className="mt-3 block">Comentario<input maxLength={1000} value={comments} onChange={(e) => setComments(e.target.value)} className={input} /></label>
          <div className="mt-3 flex gap-2">
            <button disabled={busy} onClick={() => void decide("approve")} className={primary}>Aprobar</button>
            <button disabled={busy} onClick={() => void decide("reject")} className={secondary}>Rechazar</button>
          </div>
        </>
      )}
      {error && <p role="alert" className="mt-2 text-rose-700">{error}</p>}
    </li>
  );
}
