"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

import { useAuth } from "@/components/AuthProvider";

const NAV = [
  { title: "Operaciones", links: [
    { label: "Panel", href: "/" },
    { label: "Procesos de selección", href: "/processes" },
    { label: "Incidentes", href: "/incidents" },
    { label: "Analizar CSV de incidentes", href: "/incident-analysis" },
  ] },
  { title: "Proveedores e inventario", links: [
    { label: "Directorio de proveedores", href: "/suppliers" },
    { label: "Contratos y precios", href: "/supplier-contracts" },
    { label: "Productos", href: "/inventory/products" },
    { label: "Entradas", href: "/inventory/orders/inbound" },
    { label: "Salidas", href: "/inventory/orders/outbound" },
    { label: "Historial de inventario", href: "/inventory/orders" },
  ] },
  { title: "Agentes de IA", links: [
    { label: "Conocimiento (RAG)", href: "/knowledge" },
    { label: "Soporte en vivo", href: "/support" },
    { label: "RFP", href: "/rfps" },
    { label: "Incorporaciones", href: "/onboarding" },
    { label: "Cierre financiero", href: "/financial-close" },
  ] },
  { title: "Datos", links: [
    { label: "Informe semanal", href: "/reporting" },
    { label: "Telemetría", href: "/telemetry" },
    { label: "Previsión de ventas", href: "/sales-forecast" },
  ] },
  { title: "Cuenta", links: [
    { label: "Mi perfil", href: "/account/profile" },
    { label: "Cambiar contraseña", href: "/account/change-password" },
  ] },
];

/** Todos los módulos de la plataforma, agrupados, con la ruta activa resaltada. */
export default function NavLinks() {
  const pathname = usePathname();
  const router = useRouter();
  const { logout } = useAuth();
  return (
    <div className="space-y-4 pb-4">
      {NAV.map((group) => (
        <section key={group.title}>
          <h2 className="px-3 pb-1 text-xs font-semibold text-slate-400">{group.title}</h2>
          <ul className="space-y-0.5">
            {group.links.map((item) => {
              const active = pathname === item.href;
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    aria-current={active ? "page" : undefined}
                    className={`block rounded-lg px-3 py-1.5 text-sm font-medium ${
                      active ? "bg-brand-600 text-white" : "text-slate-300 hover:bg-slate-800"
                    }`}
                  >
                    {item.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </section>
      ))}
      <button
        type="button"
        onClick={() => { logout(); router.replace("/login"); }}
        className="w-full rounded-lg px-3 py-2 text-left text-sm font-medium text-slate-300 hover:bg-slate-800"
      >
        Cerrar sesión
      </button>
    </div>
  );
}
