import type { ReactNode } from "react";

/**
 * Los informes de los agentes: títulos, listas, tablas, negrita y código. Crea nodos de React, nunca HTML.
 * ponytail: solo el Markdown que generan nuestros informes; para texto libre, usar una biblioteca.
 */
export default function Markdown({ text, onCode }: { text: string; onCode?: (code: string) => void }) {
  const inline = (value: string): ReactNode[] =>
    value.split(/(\*\*[^*]+\*\*|`[^`]+`)/).map((part, i) => {
      if (part.startsWith("**")) return <strong key={i}>{part.slice(2, -2)}</strong>;
      if (!part.startsWith("`")) return part;
      const code = part.slice(1, -1);
      return onCode
        ? <button key={i} type="button" onClick={() => onCode(code)} className="break-all font-mono text-xs text-brand-700 underline">{code}</button>
        : <code key={i} className="break-all font-mono text-xs">{code}</code>;
    });
  const cells = (row: string) => row.trim().replace(/^\||\|$/g, "").split("|").map((cell) => cell.trim());

  return (
    <div className="space-y-3 text-sm leading-6 text-slate-700">
      {text.trim().split(/\n\s*\n/).map((block, i) => {
        const lines = block.split("\n");
        const heading = /^(#{1,3}) (.*)/.exec(lines[0]);
        if (heading) {
          const Tag = (["h3", "h4", "h5"] as const)[heading[1].length - 1];
          return <Tag key={i} className={`pt-2 font-bold text-slate-900 ${heading[1].length === 1 ? "text-xl" : "text-base"}`}>{inline(heading[2])}</Tag>;
        }
        if (lines[0].startsWith("|") && lines.length > 1) {
          return (
            <div key={i} className="overflow-x-auto">
              <table className="w-full text-left">
                <thead className="text-xs text-slate-500"><tr>{cells(lines[0]).map((c, j) => <th key={j} className="py-2 pr-4">{inline(c)}</th>)}</tr></thead>
                <tbody>{lines.slice(2).map((row, r) => <tr key={r} className="border-t border-slate-100 align-top">{cells(row).map((c, j) => <td key={j} className="py-2 pr-4 tabular-nums">{inline(c)}</td>)}</tr>)}</tbody>
              </table>
            </div>
          );
        }
        if (lines[0].startsWith("- ")) {
          return <ul key={i} className="list-disc space-y-1 pl-5">{lines.map((line, l) => <li key={l}>{inline(line.replace(/^- /, ""))}</li>)}</ul>;
        }
        return <p key={i}>{inline(lines.join(" "))}</p>;
      })}
    </div>
  );
}
