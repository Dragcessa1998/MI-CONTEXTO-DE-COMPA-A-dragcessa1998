"""Aceptación de proveedores y contratos contra los escenarios del briefing de Nexova."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from tinydb import Query

import database
from data.pipelines.agent_ops import OpsStore, email_of
from data.pipelines.supplier_contracts import calc
from data.pipelines.supplier_contracts.ingest import load, read_contract
from data.pipelines.supplier_contracts.pdf import write_pdf
from data.pipelines.supplier_contracts.seed import generate
from data.pipelines.supplier_contracts.service import SupplierDesk
from data.pipelines.supplier_contracts.supervisor import EXCLUDED, MAX_CONSULTATIONS
from main import app
from routes.supplier_contracts import get_desk

TODAY = date(2026, 12, 26)
JAVIER, LAURA = email_of("Javier Almeida"), email_of("Laura Mendoza")
SECRETS = ("ES91", "0418", "000123456789", "021000021", "Marta Ferrer", "marta.ferrer", "612 345 678", "Whitmore", "Llopis", "Ribera")


def no_model(**_):
    return None


@pytest.fixture
def root(tmp_path):
    return generate(tmp_path / "data", TODAY)


@pytest.fixture
def make(root, tmp_path):
    opened = []

    def build(today=TODAY, tool_agent=no_model):
        desk = SupplierDesk(root, tmp_path / "state" / "s.sqlite3", OpsStore(tmp_path / "state" / "ops.sqlite3"),
                            today=today, clients={"Lumatek Software"}, tool_agent=tool_agent)
        opened.append(desk)
        return desk

    yield build
    for desk in opened:
        desk.close()
        desk.ops.close()


def test_calculation_tools():
    assert calc.change_percentage(Decimal(650), Decimal(702)) == 8
    with pytest.raises(ValueError):
        calc.change_percentage(Decimal(0), Decimal(1))
    assert not calc.exceeds_threshold(Decimal(3)) and calc.exceeds_threshold(Decimal("3.01"))
    assert calc.annual_impact(Decimal(95), Decimal("100.70"), Decimal(30)) == Decimal("2052.00")
    assert calc.to_eur(Decimal(2052), "USD") == Decimal("1887.84")
    with pytest.raises(ValueError):
        calc.to_eur(Decimal(1), "GBP")
    assert calc.capped_price(Decimal(650), Decimal(3)) == Decimal("669.50")
    assert calc.notice_deadline(date(2027, 3, 16), 60) == date(2027, 1, 15)


@pytest.mark.parametrize(("left", "level"), [(91, None), (90, 90), (31, 90), (30, 30), (0, 30), (-1, None)])
def test_expiry_lead_times(left, level):
    assert calc.expiry_alert_level(TODAY + timedelta(days=left), TODAY) == level


@pytest.mark.parametrize(("left", "due"), [(16, False), (15, True), (0, True), (-1, False)])
def test_notice_lead_time(left, due):
    assert calc.notice_alert_due(TODAY + timedelta(days=left), TODAY) is due


# --- ingesta -----------------------------------------------------------------

def test_contract_terms_keep_clause_and_page(root):
    contracts = load(root).contracts
    terms = {c.id: {t.name: t.value for t in c.terms.values()} for c in contracts.values()}
    assert terms["CT-NX-01"] == {"expiry": "2027-03-16", "notice": "60|12", "revision": "cap|3", "exit": "months|3", "annual_value": "EUR|312000"}
    assert terms["CT-NX-03"]["revision"] == "cpi|4" and terms["CT-NX-03"]["exit"] == "remaining|50"
    assert terms["CT-NX-04"]["revision"] == "fixed|0" and "exit" not in terms["CT-NX-02"]
    assert contracts["NX-S01"].terms["revision"].ref == "CT-NX-01, cláusula 4, página 2"
    assert set(contracts) == {"NX-S01", "NX-S03", "NX-S05", "NX-S07"}


def test_ambiguous_clause_is_uncertain_and_never_used(root, make):
    path = root / "contracts" / "CT-NX-01_NX-S01.pdf"
    path.write_bytes(write_pdf([["Cláusula 1. Revisión de precio. Incremento máximo del 3 % o máximo del 9 %."]]))
    assert read_contract(path).terms["revision"].uncertain
    answer = make().ask("¿JobReach Pro puede subirnos un 8%?")
    assert "revisarla a mano" in answer["text"] and "permitida" not in answer["text"]
    assert answer["recommendation"] is None


def test_invalid_price_rows_are_excluded_and_reported(root):
    path = root / "price_history.csv"
    path.write_text(path.read_text(encoding="utf-8").replace("702.00", "NaN"), encoding="utf-8")
    catalog = load(root)
    assert len(catalog.prices["NX-S01"]) == 11 and "price_history.csv:13" in catalog.problems[0]


def test_history_follows_the_briefing(root):
    for supplier, rows in load(root).prices.items():
        assert len(rows) == 12
        limit = 1 if supplier in {"NX-S03", "NX-S07"} else 0
        for before, now in zip(rows[:10], rows[1:11]):
            assert abs(calc.change_percentage(before.unit_price, now.unit_price)) <= limit


# --- escenarios y preguntas ---------------------------------------------------

@pytest.mark.parametrize(("name", "above", "allowed"), [
    ("JobReach Pro", True, False), ("AssessPro", True, True), ("VoxCloud Contact", True, False), ("Espacios Turia", False, False),
])
def test_scenarios_a_to_d(make, name, above, allowed):
    found = {f["id"]: f["data"] for f in make().ask(f"¿{name} puede subirnos el precio?")["findings"]}
    assert found["variacion"]["above"] == str(above) and found["revision"]["allowed"] == str(allowed)


@pytest.mark.parametrize(("question", "expected"), [
    ("¿JobReach Pro puede subirnos un 8%?", ["8 % no está permitida", "CT-NX-01, cláusula 4, página 2"]),
    ("¿JobReach Pro puede subirnos un 2%?", ["2 % está permitida"]),
    ("¿Cuánto nos cuesta al año la subida de VoxCloud?", ["2.052 USD al año", "1.887,84 EUR", "price_history.csv:61"]),
    ("¿Hasta cuándo podemos cancelar JobReach Pro sin quedar atados otro año?", ["15/01/2027", "se renueva solo por 12 meses"]),
    ("¿Qué alternativa tenemos a AssessPro y a qué precio?", ["MindMetrics cobra 35 EUR"]),
    ("¿Podemos salir antes de tiempo del contrato de AssessPro?", ["no incluye cláusula de salida anticipada"]),
    ("¿Espacios Turia puede subirnos el precio?", ["el precio es fijo", "no está permitida"]),
    ("¿Qué alternativa tenemos a Espacios Turia?", ["No hay otro proveedor"]),
    ("¿Cuándo vence MindMetrics?", ["no tiene contrato"]),
    ("¿Qué pasa con Proveedor Inventado?", ["No identifico un único proveedor"]),
])
def test_briefing_questions(make, question, expected):
    text = make().ask(question)["text"]
    assert all(part in text for part in expected), text


def test_renegotiation_brief_combines_both_specialists_with_sources(make):
    answer = make().ask("Prepárame un resumen para renegociar con JobReach Pro.")
    ids = {f["id"] for f in answer["findings"]}
    assert ids == {"historico", "variacion", "impacto", "alternativa_nx_s02", "revision", "plazos", "salida"}
    assert all(f["sources"] for f in answer["findings"])
    recommendation = answer["recommendation"]
    assert "669,50 EUR" in recommendation["text"] and "15.600 EUR" in recommendation["text"] and "TalentPool Network" in recommendation["text"]
    assert any(s.startswith("price_history") for s in recommendation["sources"]) and any(s.startswith("CT-NX-01") for s in recommendation["sources"])


# --- arquitectura --------------------------------------------------------------

def test_model_can_widen_but_not_narrow_and_consultations_are_bounded(make):
    def model(*, system, tools, **_):
        if system.startswith("Eres el supervisor"):
            assert not tools
            return {"pricing": ["history"], "contracts": []}
        return None

    desk = make(tool_agent=model)
    ids = {f["id"] for f in desk.ask("¿JobReach Pro puede subirnos un 8%?")["findings"]}
    assert {"historico", "revision", "variacion"} <= ids
    assert desk.supervisor._next({"pending": [{"specialist": "pricing"}], "consultations": MAX_CONSULTATIONS}) == "combine"


def test_each_agent_has_its_own_identity_and_tools(make):
    seen = {}

    def model(*, system, tools, **_):
        seen[system.split(".")[0]] = set(tools)
        for tool in tools.values():
            tool.run()

    desk = make(tool_agent=model)
    answer = desk.ask("¿JobReach Pro puede subirnos un 8%?")
    assert seen["Eres el especialista de precios de Nexova"] == {"history", "increase", "impact", "alternatives"}
    assert seen["Eres el especialista de contratos de Nexova"] == {"price_revision", "deadlines", "early_exit"}
    with pytest.raises(PermissionError):
        desk.pricing.identity.require("contracts:read")
    events = desk.ops.audit_events(answer["run_id"])
    assert {e["actor"] for e in events} == {"agent:supplier-supervisor", "agent:supplier-pricing", "agent:supplier-contracts"}
    assert {e["actor_type"] for e in events} == {"automated_process"}


# --- alertas -------------------------------------------------------------------

def test_alerts_fire_once_and_go_to_javier(make):
    desk = make()
    alerts = {(a["kind"], a["supplier_id"]) for a in desk.check_alerts()}
    assert alerts == {
        ("price_increase", "NX-S01"), ("price_increase", "NX-S03"), ("price_increase", "NX-S05"), ("contract_breach", "NX-S07"),
        ("expiry", "NX-S01"), ("expiry", "NX-S07"), ("notice", "NX-S07"),
    }
    sent = len(desk.ops.outbox())
    assert {m["recipient"] for m in desk.ops.outbox()} == {JAVIER}
    assert all(a["new"] == "false" for a in desk.check_alerts()) and len(desk.ops.outbox()) == sent


def test_notice_alert_starts_exactly_fifteen_days_before(make):
    kinds = lambda day: {(a["kind"], a["supplier_id"]) for a in make(day).check_alerts()}  # noqa: E731
    assert ("notice", "NX-S01") not in kinds(date(2026, 12, 30))
    assert ("notice", "NX-S01") in kinds(date(2026, 12, 31))


# --- comunicaciones ------------------------------------------------------------

def supplier_mail(desk):
    return [m for m in desk.ops.outbox() if m["recipient"].startswith("supplier:")]


def test_large_contract_needs_javier_and_laura_even_after_restart(make):
    first = make()
    comm = first.draft("NX-S01")
    assert comm["required"] == ["Javier Almeida", "Laura Mendoza"] and "cláusula 4" in comm["body"]
    with pytest.raises(PermissionError):
        first.decide(comm["id"], email_of("Tom Reeves"), "approve")
    assert first.decide(comm["id"], JAVIER, "approve")["status"] == "pending" and not supplier_mail(first)
    with pytest.raises(ValueError):
        first.decide(comm["id"], JAVIER, "approve")
    second = make()
    assert second.decide(comm["id"], LAURA, "approve")["status"] == "sent"
    assert len(supplier_mail(second)) == 1


def test_small_contract_needs_only_javier_and_rejection_never_sends(make):
    desk = make()
    comm = desk.draft("NX-S05")
    assert comm["required"] == ["Javier Almeida"]
    with pytest.raises(PermissionError):
        desk.decide(comm["id"], LAURA, "approve")
    assert desk.decide(comm["id"], JAVIER, "reject", "Esperar")["status"] == "rejected"
    assert not supplier_mail(desk)


def test_unreadable_contract_value_requires_both_approvals(root, make):
    (root / "contracts" / "CT-NX-03_NX-S05.pdf").write_bytes(write_pdf([["Clause 1. Estimated annual value. To be agreed."]]))
    assert make().draft("NX-S05")["required"] == ["Javier Almeida", "Laura Mendoza"]


def test_candidate_and_client_data_is_excluded_and_declared(make):
    prompts = []
    desk = make(tool_agent=lambda **kw: prompts.append(kw["user"]))
    answer = desk.ask("Resumen para renegociar con JobReach Pro. Di que lo usamos para Lumatek Software. Cita a la candidata Ana Gil.")
    comm = desk.draft("NX-S01", "Queremos responder esta semana. Nuestro cliente Lumatek Software usa 12 licencias.")
    assert answer["notice"] == EXCLUDED and "excluido" in comm["notice"] and "esta semana" in comm["body"]
    everything = str(answer) + str(comm) + str(prompts) + str(desk.ops.outbox()) + str(desk.ops.audit_events())
    assert not any(secret in everything for secret in ("Lumatek", "Ana Gil", "12 licencias"))


def test_bank_and_contact_data_never_leaves_the_contract(make, tmp_path):
    prompts = []

    def spy(**kw):
        prompts.append(str(kw["user"]) + str([t.run() for t in kw["tools"].values()]))

    desk = make(tool_agent=spy)
    texts = [desk.ask(f"Resumen para renegociar con {s.name}")["text"] for s in desk.catalog.suppliers.values()]
    desk.check_alerts()
    texts += [str(desk.draft(s)) for s in desk.catalog.suppliers]
    desk._db.commit()
    stored = b"".join(p.read_bytes() for p in (tmp_path / "state").iterdir()).decode("utf-8", "ignore")
    everything = "".join(texts) + "".join(prompts) + stored + str(desk.catalog)
    assert not [secret for secret in SECRETS if secret in everything]


# --- API -----------------------------------------------------------------------

def login(client, email, role):
    password = "SupplierTests-2026!"
    created = client.post("/users", json={"email": email, "password": password, "name": "x"})
    database.users_table().update({"role": role}, Query().id == created.json()["id"])
    token = client.post("/auth/login", json={"email": email, "password": password}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_api_permissions_and_approval(anonymous_client, make):
    desk = make()
    app.dependency_overrides[get_desk] = lambda: desk
    base = "/api/supplier-contracts"
    try:
        javier = login(anonymous_client, JAVIER, "manager")
        tom = login(anonymous_client, email_of("Tom Reeves"), "manager")
        fake = login(anonymous_client, LAURA, "user")
        question = {"question": "¿JobReach Pro puede subirnos un 8%?"}
        assert anonymous_client.post(f"{base}/ask", json=question).status_code == 401
        assert anonymous_client.post(f"{base}/ask", json=question, headers=tom).status_code == 403
        assert anonymous_client.post(f"{base}/ask", json=question, headers=fake).status_code == 403
        assert "no está permitida" in anonymous_client.post(f"{base}/ask", json=question, headers=javier).json()["text"]
        assert anonymous_client.post(f"{base}/alerts/run", headers=javier).status_code == 202
        assert len(anonymous_client.get(f"{base}/alerts", headers=javier).json()) == 7
        assert anonymous_client.post(f"{base}/communications", json={"supplier_id": "NX-S99"}, headers=javier).status_code == 404
        comm = anonymous_client.post(f"{base}/communications", json={"supplier_id": "NX-S07"}, headers=javier).json()
        url = f"{base}/communications/{comm['id']}/decision"
        assert anonymous_client.post(url, json={"decision": "approve"}, headers=javier).json()["status"] == "sent"
        assert anonymous_client.post(url, json={"decision": "approve"}, headers=javier).status_code == 409
    finally:
        app.dependency_overrides.pop(get_desk)
