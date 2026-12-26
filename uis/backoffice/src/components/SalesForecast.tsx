"use client";

import { useEffect, useState } from "react";

import { PlatformError, forecastApi, type Forecast } from "@/lib/platform";

const usd = (value: number) => value.toLocaleString("es-ES", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
const number = (value: number) => value.toLocaleString("es-ES", { maximumFractionDigits: 2 });
const month = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString("es-ES", { month: "short", year: "numeric" });

export default function SalesForecast() {
  const [data, setData] = useState<Forecast | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    forecastApi.read().then(setData).catch((failure) => setError(failure instanceof PlatformError ? failure.message : "No se pudo cargar la previsión."));
  }, []);
  return (
    <div className="space-y-6">
      <header>
        <h2 className="text-2xl font-extrabold text-slate-900">Previsión de ventas</h2>
        <p className="mt-1 text-sm text-slate-600">Ingresos mensuales reales frente a los que predijo el modelo Random Forest en el periodo de prueba, que no vio al entrenar.</p>
      </header>
      {error && <p role="alert" className="text-sm text-rose-700">{error}</p>}
      {data && (
        <>
          <dl className="grid gap-4 sm:grid-cols-3">
            {[
              ["Error típico (RMSE)", `${usd(data.metrics.rmse_usd)} (${number(data.metrics.rmse_percent_of_mean_revenue)} % del ingreso medio)`],
              ["R²", number(data.metrics.k2_score)],
              ["Meses dentro del rango P10–P90", `${number(data.metrics.prediction_band_coverage_percent)} %`],
            ].map(([label, value]) => <div key={label} className="rounded-2xl border border-slate-200 bg-white p-5"><dt className="text-sm text-slate-600">{label}</dt><dd className="mt-1 text-lg font-bold text-slate-900">{value}</dd></div>)}
          </dl>
          <section className="overflow-x-auto rounded-2xl border border-slate-200 bg-white p-5">
            <table className="w-full text-right text-sm tabular-nums text-slate-700">
              <thead className="text-xs text-slate-500"><tr><th className="py-2 text-left">Mes</th><th>Real</th><th>Previsto</th><th>Diferencia</th><th>Rango P10–P90</th></tr></thead>
              <tbody>
                {data.predictions.map((p) => {
                  const outside = p.actual_revenue_usd < p.prediction_p10_usd || p.actual_revenue_usd > p.prediction_p90_usd;
                  return (
                    <tr key={p.month} className="border-t border-slate-100">
                      <td className="py-2 text-left">{month(p.month)}</td><td>{usd(p.actual_revenue_usd)}</td><td>{usd(p.predicted_revenue_usd)}</td>
                      <td>{number((p.predicted_revenue_usd / p.actual_revenue_usd - 1) * 100)} %</td>
                      <td className={outside ? "font-semibold text-amber-800" : ""}>{usd(p.prediction_p10_usd)} – {usd(p.prediction_p90_usd)}{outside ? " (fuera)" : ""}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </section>
        </>
      )}
    </div>
  );
}
