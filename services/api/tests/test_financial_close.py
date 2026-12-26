"""Aceptación del cierre financiero de Nexova contra las cifras del briefing."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from tinydb import Query

import database
from data.pipelines.agent_ops import OpsStore, redact, run_tool_agent
from data.pipelines.financial_close import calc
from data.pipelines.financial_close.agent import RECIPIENTS, FinancialClose, email_of
from data.pipelines.financial_close.ingest import load
from data.pipelines.financial_close.report import compute
from data.pipelines.financial_close.seed import CLIENTS, generate
from main import app
from routes.financial_close import get_close

TOM = email_of("Tom Reeves")


def no_model(**_):
    return None


@pytest.fixture
def root(tmp_path):
    generate(tmp_path / "data", date(2026, 12, 26))
    return tmp_path


@pytest.fixture
def make(root):
    opened = []

    def build(tool_agent=no_model):
        runtime = FinancialClose(root / "data", root / "state" / "c.sqlite3", OpsStore(root / "state" / "ops.sqlite3"), tool_agent)
        opened.append(runtime)
        return runtime

    yield build
    for runtime in opened:
        runtime.close()
        runtime.ops.close()


def edit(root, name, old, new):
    path = root / "data" / "2026-11" / name
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


# --- herramientas de cálculo -------------------------------------------------

def test_calculation_tools():
    assert calc.total([Decimal("0.1"), Decimal("0.2")]) == Decimal("0.3")
    assert calc.to_eur(Decimal("168000"), "USD") == Decimal("154560.00")
    with pytest.raises(ValueError):
        calc.to_eur(Decimal(1), "GBP")
    assert calc.absolute_deviation(Decimal(96), Decimal(120)) == -24
    assert calc.percentage_deviation(Decimal(96), Decimal(120)) == -20
    assert calc.percentage_deviation(Decimal(1), Decimal(0)) is None
    assert calc.is_relevant(Decimal("-5")) and calc.is_relevant(Decimal("5"))
    assert not calc.is_relevant(Decimal("4.99")) and not calc.is_relevant(None)
    assert calc.implied_unit_value(Decimal(26000), Decimal(40)) == 650


@pytest.mark.parametrize(("year", "month", "expected"), [
    (2026, 12, date(2026, 12, 3)),
    (2027, 1, date(2027, 1, 7)),  # 1 y 6 de enero, festivos
    (2026, 8, date(2026, 8, 5)),
])
def test_third_business_day(year, month, expected):
    assert calc.third_business_day(year, month) == expected


def test_schedule_uses_valencia_time():
    assert not calc.close_is_due(datetime(2026, 12, 3, 4, 59, tzinfo=UTC))
    assert calc.close_is_due(datetime(2026, 12, 3, 5, 0, tzinfo=UTC))
    assert calc.closing_month(date(2026, 1, 5)) == "2025-12"


# --- cifras del briefing -----------------------------------------------------

@pytest.mark.parametrize(("item", "actual", "percentage", "relevant"), [
    ("ingresos.seleccion", "312000", "4.0", False),
    ("ingresos.soporte", "168000", "-11.6", True),
    ("ingresos.formacion", "96000", "-20.0", True),
    ("gastos.es.plataforma_busqueda", "28080", "8.0", True),
    ("gastos.es.evaluacion_psicometrica", "11856", "4.0", False),
    ("gastos.es.salas_formacion", "5140.80", "2.0", False),
    ("gastos.es.nomina", "383000", "0.8", False),
    ("gastos.es.alquiler", "18000", "0.0", False),
    ("gastos.es.marketing", "12400", "3.3", False),
    ("gastos.us.telefonia_soporte", "3021", "6.0", True),
    ("gastos.us.nomina", "94000", "-1.1", False),
    ("gastos.us.alquiler", "14000", "0.0", False),
])
def test_briefing_figures(root, item, actual, percentage, relevant):
    close = compute(load(root / "data" / "2026-11"))
    assert close.figures[f"{item}.real"].value == Decimal(actual)
    assert len(close.figures[f"{item}.real"].sources) > 1
    assert close.figures[f"{item}.porcentaje"].value.quantize(Decimal("0.1")) == Decimal(percentage)
    assert next(i for i in close.items if i.id == item).relevant is relevant


def test_every_figure_has_existing_sources_and_runs_are_identical(root):
    data = load(root / "data" / "2026-11")
    known = {e.entry_id for e in data.entries} | {b.ref for b in data.budget} | {ref for _, ref in data.operations.values()}
    first, second = compute(data), compute(load(root / "data" / "2026-11"))
    assert first.figures == second.figures
    assert all(f.sources and set(f.sources) <= known for f in first.figures.values())
    assert first.figures["consolidado.ingresos.real"].value == Decimal("562560.00")
    assert first.figures["consolidado.gastos.real"].value == Decimal("560616.12")
    assert first.figures["consolidado.gastos.presupuesto"].value - first.figures["consolidado.gastos.comparable"].value == 6000


def test_missing_travel_is_declared_not_zero(make):
    report = make().run("2026-11")["report"]
    assert "| Viajes y desplazamientos | 6.000 EUR | — | — | **Sin registros** |" in report
    assert "gastos.es.viajes.real" not in report
    assert "−100" not in report


@pytest.mark.parametrize(("old", "new", "reason"), [
    ("EUR,-7400,", "EUR,,", "importe vacío"),
    ("EUR,-7400,", "EUR,NaN,", "importe vacío"),
    ("EUR,-7400,", "USD,-7400,", "la moneda no corresponde"),
    ("EUR,-7400,", "EUR,7400,", "el signo no corresponde"),
    ("Nómina agregada España · cotizaciones", "Nómina de una persona", "nómina no agregado"),
])
def test_inconsistent_records_are_flagged_and_excluded(root, make, old, new, reason):
    edit(root, "ledger.csv", old, new)
    report = make().run("2026-11")["report"]
    assert reason in report and "Provisional: hay registros dudosos" in report
    if "-7400" in old:
        assert "hay registros dudosos excluidos de esta partida" in report


def test_duplicate_ids_and_missing_file_are_declared(root, make):
    edit(root, "ledger.csv", "L0002,", "L0001,")
    (root / "data" / "2026-11" / "operations.csv").unlink()
    report = make().run("2026-11")["report"]
    assert report.count("`L0001`: entry_id repetido") == 2
    assert "`operations.csv`: no se ha recibido el archivo" in report
    assert "no se sabe la causa" in report


# --- agente ------------------------------------------------------------------

def test_model_answer_is_used_only_when_grounded(make):
    good = {"text": "Los datos apuntan a otra causa ({ingresos.soporte.porcentaje}).", "figures": ["ingresos.soporte.porcentaje"]}
    seen = []

    def model(*, user, tools, **_):
        if "Soporte externalizado" in user:
            seen.extend(tools["get_operational_indicators"].run())
            return good
        if "Formación" in user:
            return {"text": "Cayó un 20 %.", "figures": []}  # número escrito por el modelo
        return {"text": "Culpa de {inventada}", "figures": []}

    runtime = make(model)
    report = runtime.run("2026-11")["report"]
    assert "Los datos apuntan a otra causa (−11,6 %)." in report and seen
    assert "Cayó un" not in report and "Culpa" not in report
    engines = {e["details"].split('"engine": "')[1].split('"')[0] for e in runtime.ops.audit_events() if e["action"] == "deviation_explained"}
    assert engines == {"model", "rules"}


def test_model_naming_a_client_is_rejected(make):
    leak = {"text": "Brightpine Tech pidió menos {ingresos.soporte.porcentaje}", "figures": []}
    assert "Brightpine" not in make(lambda **_: leak).run("2026-11")["report"]


def test_tool_loop_calls_tools_then_finishes_and_is_bounded():
    class Call:
        def __init__(self, name):
            self.id, self.function = "1", type("F", (), {"name": name, "arguments": "{}"})

    class Client:
        def __init__(self, names):
            self.names, self.sent = iter(names), []
            self.chat = self.completions = self

        def create(self, **kwargs):
            self.sent.append(kwargs)
            call = Call(next(self.names))
            message = type("M", (), {"tool_calls": [call], "model_dump": lambda self, **_: {"role": "assistant"}})()
            return type("R", (), {"choices": [type("C", (), {"message": message})]})

    from data.pipelines.agent_ops import Tool
    tools = {"look": Tool("", {}, lambda: {"mail": "ana@example.com"})}
    client = Client(["look", "finish"])
    assert run_tool_agent(system="", user="DNI 12345678Z", tools=tools, finish={}, client=client) == {}
    assert "12345678Z" not in str(client.sent) and "ana@example.com" not in str(client.sent)
    assert run_tool_agent(system="", user="", tools=tools, finish={}, max_calls=2, client=Client(["look"] * 9)) is None


def test_approval_is_required_and_survives_restart(make):
    first = make()
    assert first.run("2026-11")["status"] == "waiting_for_review"
    assert {m["recipient"] for m in first.ops.outbox()} == {TOM}
    second = make()  # otro proceso con el mismo checkpoint
    with pytest.raises(PermissionError):
        second.decide("close-2026-11", email_of("Laura Mendoza"), "approve")
    assert {m["recipient"] for m in second.ops.outbox()} == {TOM}
    assert second.decide("close-2026-11", TOM, "approve")["status"] == "distributed"
    finals = [m["recipient"] for m in second.ops.outbox() if m["dedupe"].split(":")[1] == "final"]
    assert finals == [email_of(name) for name in RECIPIENTS]
    with pytest.raises(ValueError):
        second.decide("close-2026-11", TOM, "approve")


def test_rejection_creates_new_version_using_comments(make):
    runtime = make()
    first = runtime.run("2026-11")
    with pytest.raises(ValueError):
        runtime.decide("close-2026-11", TOM, "reject", " ")
    second = runtime.decide("close-2026-11", TOM, "reject", "Quiero el detalle de Marketing y qué pasó con Brightpine Tech")
    assert second["version"] == 2 and second["status"] == "waiting_for_review"
    assert "Detalle solicitado de Marketing" in second["report"] and "[cliente]" in second["report"]
    assert "Detalle solicitado" not in first["report"]
    assert not [m for m in runtime.ops.outbox() if ":final:" in m["dedupe"]]


def test_no_client_or_sensitive_data_leaves_the_ledger(root, make):
    edit(root, "ledger.csv", "Campañas digitales", "Pago a ES9121000418450200051332 de ana@proveedor.com")
    prompts = []
    runtime = make(lambda **kwargs: prompts.append(kwargs["user"] + str([t.run() for t in kwargs["tools"].values()])))
    runtime.run("2026-11")
    runtime.decide("close-2026-11", TOM, "reject", "IBAN ES9121000418450200051332, marketing")
    traced = [runtime.trace("close-2026-11", fid) for fid in ("ingresos.soporte.real", "gastos.es.marketing.real")]
    runtime.graph.checkpointer.conn.commit()
    stored = b"".join(p.read_bytes() for p in (root / "state").iterdir()).decode("utf-8", "ignore")
    everything = stored + str(prompts) + str(traced)
    assert traced[0]["records"] and prompts
    for secret in (*CLIENTS, "ES9121000418450200051332", "ana@proveedor.com"):
        assert secret not in everything


def test_audit_separates_agent_from_people(make):
    runtime = make()
    runtime.run("2026-11")
    runtime.decide("close-2026-11", TOM, "approve")
    types = {(e["actor"], e["actor_type"]) for e in runtime.ops.audit_events()}
    assert types == {("agent:financial-close", "automated_process"), ("tom.reeves", "person")}


def test_changed_source_data_blocks_the_review(root, make):
    runtime = make()
    runtime.run("2026-11")
    edit(root, "ledger.csv", "-7400", "-7401")
    with pytest.raises(RuntimeError):
        runtime.decide("close-2026-11", TOM, "approve")


def test_redaction():
    text = redact("IBAN ES91 2100 0418 4502 0005 1332, DNI 12345678Z, SSN 123-45-6789, tel. +34 612 345 678, salario 45.000 EUR")
    assert not any(x in text for x in ("1332", "12345678Z", "6789", "612", "45.000"))


# --- API ---------------------------------------------------------------------

def login(client, email, role):
    password = "CloseTests-2026!"
    created = client.post("/users", json={"email": email, "password": password, "name": "x"})
    database.users_table().update({"role": role}, Query().id == created.json()["id"])
    token = client.post("/auth/login", json={"email": email, "password": password}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_api_flow_and_permissions(anonymous_client, make):
    app.dependency_overrides[get_close] = lambda: runtime
    runtime = make()
    base = "/api/financial-close"
    try:
        tom, laura = login(anonymous_client, TOM, "manager"), login(anonymous_client, email_of("Laura Mendoza"), "admin")
        assert anonymous_client.post(f"{base}/2026-11/run").status_code == 401
        assert anonymous_client.post(f"{base}/2026-11/run", headers=laura).status_code == 403
        assert anonymous_client.post(f"{base}/2020-01/run", headers=tom).status_code == 404
        assert anonymous_client.post(f"{base}/2026-11/run", headers=tom).status_code == 202
        run = f"{base}/runs/close-2026-11"
        assert anonymous_client.get(run, headers=laura).status_code == 403
        assert anonymous_client.get(run, headers=tom).json()["status"] == "waiting_for_review"
        assert len(anonymous_client.get(f"{run}/figures/ingresos.soporte.real", headers=tom).json()["records"]) == 4
        assert anonymous_client.post(f"{run}/review", headers=laura, json={"decision": "approve"}).status_code == 403
        assert anonymous_client.post(f"{run}/review", headers=tom, json={"decision": "approve"}).json()["status"] == "distributed"
        assert anonymous_client.get(run, headers=laura).status_code == 200
    finally:
        app.dependency_overrides.pop(get_close)


def test_registered_email_without_manager_role_cannot_review(anonymous_client, make):
    """El registro es abierto: tener el correo de Tom no basta si un administrador no ha dado el rol."""
    app.dependency_overrides[get_close] = lambda: make()
    try:
        fake = login(anonymous_client, TOM, "user")
        assert anonymous_client.post("/api/financial-close/2026-11/run", headers=fake).status_code == 403
    finally:
        app.dependency_overrides.pop(get_close)
