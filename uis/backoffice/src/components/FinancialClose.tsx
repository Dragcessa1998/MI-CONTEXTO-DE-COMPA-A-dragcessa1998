"use client";

import { useCallback, useEffect, useState } from "react";

import Markdown from "@/components/Markdown";
import { PlatformError, closeApi, type CloseMonth, type CloseRun, type Decision, type Figure } from "@/lib/platform";

const card = "rounded-2xl border border-slate-200 bg-white p-5 shadow-sm";
const input = "mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm";
const primary = "rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60";
const secondary = "rounded-lg border border-slate-300 px-4 py-2.5 text-sm font-semibold text-slate-700 disabled:opacity-60";
const message = (error: unknown) => (error instanceof PlatformError ? error.message : "Algo ha fallado. Inténtalo de nuevo.");
const STATUS: Record<string, string> = {
  not_started: "Sin preparar", running: "En marcha", waiting_for_review: "Espera la revisión de Tom Reeves",
  approved: "Aprobado", rejected: "En corrección", distributed: "Aprobado y distribuido",
};

export default function FinancialClose() {
  const [months, setMonths] = useState<CloseMonth[]>([]);
  const [month, setMonth] = useState("");
  const [run, setRun] = useState<CloseRun | null>(null);
  const [figure, setFigure] = useState<Figure | null>(null);
  const [comments, setComments] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const current = months.find((item) => item.month === month);

  const load = useCallback(async () => {
    const list = await closeApi.months();
    setMonths(list);
    setMonth((selected) => selected || (list[0]?.month ?? ""));
    return list;
  }, []);

  useEffect(() => { load().catch((failure) => setError(message(failure))); }, [load]);
  const runId = current && !["not_started", "running"].includes(current.status) ? current.run_id : null;
  useEffect(() => {
    setRun(null);
    setFigure(null);
    if (!runId) return;
    let active = true;
    closeApi.read(runId).then((value) => active && setRun(value)).catch((failure) => active && setError(message(failure)));
    return () => { active = false; };
  }, [runId]);

  async function act(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (failure) {
      setError(message(failure));
    } finally {
      setBusy(false);
    }
  }

  const prepare = () => act(async () => {
    await closeApi.run(month);
    // El agente trabaja en segundo plano: se consulta hasta un minuto.
    for (let i = 0; i < 40; i++) {
      const state = (await load()).find((item) => item.month === month)?.status;
      if (state && !["not_started", "running"].includes(state)) return;
      await new Promise((resolve) => setTimeout(resolve, 1500));
    }
    setError("El cierre sigue en marcha. Vuelve a esta página en unos minutos.");
  });
  const review = (decision: Decision) => act(async () => {
    setRun(await closeApi.review(run!.run_id, decision, comments));
    setComments("");
    setFigure(null);
    await load();
  });

  return (
    <div className="space-y-6">
      <header>
        <h2 className="text-2xl font-extrabold text-slate-900">Cierre financiero mensual</h2>
        <p className="mt-1 text-sm text-slate-600">El agente calcula las desviaciones y redacta el informe. Tom Reeves lo revisa antes de que se distribuya.</p>
      </header>
      {error && <p role="alert" className="text-sm text-rose-700">{error}</p>}
      <section className={`flex flex-wrap items-end gap-4 ${card}`}>
        <label className="text-sm font-medium text-slate-700">Mes
          <select value={month} onChange={(e) => setMonth(e.target.value)} className={input}>{months.map((item) => <option key={item.month}>{item.month}</option>)}</select>
        </label>
        <p role="status" className="py-2.5 text-sm text-slate-700">{current ? STATUS[current.status] ?? current.status : "Sin datos"}{run ? ` · versión ${run.version}` : ""}</p>
        {current && ["not_started", "running"].includes(current.status) && <button disabled={busy} onClick={() => void prepare()} className={primary}>{busy ? "Preparando…" : "Preparar cierre"}</button>}
      </section>
      {run && (
        <div className="grid items-start gap-6 xl:grid-cols-[1fr_320px]">
          <article className={`min-w-0 ${card}`}><Markdown text={run.report} onCode={(code) => void act(async () => setFigure(await closeApi.figure(run.run_id, code)))} /></article>
          <div className="space-y-6 xl:sticky xl:top-6">
            {run.status === "waiting_for_review" && (
              <section className={card}>
                <h3 className="font-bold text-slate-900">Revisión</h3>
                <label className="mt-3 block text-sm text-slate-700">Comentarios (obligatorios si rechazas)<textarea rows={4} maxLength={2000} value={comments} onChange={(e) => setComments(e.target.value)} className={input} /></label>
                <div className="mt-3 flex gap-2">
                  <button disabled={busy} onClick={() => void review("approve")} className={primary}>Aprobar</button>
                  <button disabled={busy || !comments.trim()} onClick={() => void review("reject")} className={secondary}>Rechazar</button>
                </div>
              </section>
            )}
            <section className={card} aria-live="polite">
              <h3 className="font-bold text-slate-900">Origen de una cifra</h3>
              {figure ? (
                <div className="mt-2 text-sm text-slate-700">
                  <p className="font-semibold">{figure.label}</p>
                  <p className="text-slate-500">Cálculo: {figure.formula}</p>
                  <ul className="mt-2 max-h-72 space-y-2 overflow-y-auto">
                    {figure.records.map((r) => <li key={r.entry_id} className="border-t border-slate-100 pt-2"><strong>{r.amount} {r.currency}</strong> · {r.date}<span className="block break-all text-xs text-slate-500">{r.entry_id} · {r.source_ref}</span></li>)}
                  </ul>
                  {figure.records.length === 0 && <p className="mt-2">Procede del presupuesto o de los indicadores operativos, no de asientos contables.</p>}
                </div>
              ) : <p className="mt-2 text-sm text-slate-600">Pulsa un identificador subrayado del informe para ver los asientos que lo forman.</p>}
            </section>
          </div>
        </div>
      )}
    </div>
  );
}
