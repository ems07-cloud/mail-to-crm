import json

import httpx
import pytest

from mail2crm import samples
from mail2crm.crm import AmoCRM, CRMError, MemoryCRM, lead_payload
from mail2crm.db import Store
from mail2crm.mailbox import FakeMailbox
from mail2crm.parser import classify, parse, split_text
from mail2crm.report import render_index, render_trace
from mail2crm.service import run_once

MAILS = {name: m.as_bytes() for name, m in samples.build()}


def P(name):
    return parse(MAILS[name])


# ---------- разбор письма ----------
def test_koi8r_decoded():
    p = P("02-schet-koi8r.eml")
    assert p.subject == "Вопрос по счёту 45" and "оплатили счёт" in p.text and p.name == "Павел Грибов"


def test_cp1251_decoded():
    p = P("03-reklamaciya-cp1251.eml")
    assert p.subject.startswith("Претензия") and "Форма заявок" in p.text


def test_phone_company_name_from_signature():
    p = P("01-zayavka.eml")
    assert (p.phone, p.company, p.name) == ("+79990001234", "ООО «Ромашка-Опт»", "Ирина Ветрова")
    assert P("02-schet-koi8r.eml").phone == "+79990004567"  # формат «8 (999) …»


def test_signature_cut_from_text_but_used_for_fields():
    p = P("01-zayavka.eml")
    assert "С уважением" not in p.text and "Ромашка" in p.signature


def test_quote_removed_in_reply():
    p = P("07-otvet-v-cepochke.eml")
    assert "каталог нужен с фильтрами" in p.text and "Уточните" not in p.text and p.refs == ["<a1@example.ru>"]


def test_attachment_listed():
    assert P("04-s-vlozheniem.eml").attachments == ["TZ-bot.pdf"]


@pytest.mark.parametrize("name,part", [("05-avtootvet.eml", "автоответ"), ("06-rassylka.eml", "рассылка")],
                         ids=["avtootvet", "rassylka"])
def test_auto_and_bulk_skipped(name, part):
    assert part in P(name).skip_reason


def test_classify_by_rules_and_order():
    rules = {"рекламация": ["брак"], "заявка": ["заказ"]}
    assert classify("Брак при заказе", "", rules) == "рекламация"  # порядок правил важен
    assert classify("Привет", "ничего", rules) == "прочее"
    assert P("03-reklamaciya-cp1251.eml").kind == "рекламация"


def test_split_text_strips_gt_lines():
    own, _ = split_text("Ответ\n> старое\n> ещё")
    assert own == "Ответ"


# ---------- сервис ----------
def run(crm=None, store=None):
    crm, store = crm or MemoryCRM(), store or Store()
    return crm, store, run_once(FakeMailbox(list(MAILS.values())), crm, store)


def test_full_run_counts():
    crm, store, st = run()
    assert (st["created"], st["noted"], st["skipped"], st["pending"]) == (5, 1, 2, 0)
    assert len(crm.leads) == 5 and len(crm.notes) == 1


def test_reply_becomes_note_not_new_lead():
    crm, store, _ = run()
    lead_id, text = crm.notes[0]
    assert store.get("<a1@example.ru>")["lead_id"] == lead_id and "фильтрами" in text


def test_rerun_creates_no_duplicates():
    crm, store, _ = run()
    again = run_once(FakeMailbox(list(MAILS.values())), crm, store)
    assert again["new"] == 0 and len(crm.leads) == 5 and len(crm.notes) == 1


def test_crm_failure_keeps_mail_in_queue_then_recovers():
    crm = MemoryCRM()
    crm.down = True
    _, store, st = run(crm)
    assert st["pending"] == 6 and not crm.leads  # включая ответ в цепочке: он ждёт первое письмо
    crm.down = False
    st2 = run_once(FakeMailbox(list(MAILS.values())), crm, store)
    assert (st2["created"], st2["noted"]) == (5, 1) and len(crm.leads) == 5


def test_mail_without_message_id_gets_stable_key():
    raw = b"From: a@example.ru\nSubject: x\n\nhi"
    assert parse(raw).message_id == parse(raw).message_id.strip() and parse(raw).message_id.startswith("<sha-")


# ---------- amoCRM ----------
def test_amo_payload_format():
    body = lead_payload(P("01-zayavka.eml"))[0]
    contact = body["_embedded"]["contacts"][0]
    assert contact["custom_fields_values"][0] == {"field_code": "PHONE", "values": [{"value": "+79990001234", "enum_code": "WORK"}]}
    assert body["_embedded"]["companies"] == [{"name": "ООО «Ромашка-Опт»"}] and body["request_id"] == "<a1@example.ru>"


def test_amo_http_calls_and_errors():
    seen = []

    def handler(req: httpx.Request):
        seen.append((req.method, req.url.path, req.headers["authorization"], json.loads(req.content)))
        if req.url.path.endswith("/complex"):
            return httpx.Response(200, json=[{"id": 777, "contact_id": 5, "company_id": 6, "merged": False}])
        return httpx.Response(401 if len(seen) > 2 else 200, json={})

    crm = AmoCRM("demo", "tok", httpx.Client(transport=httpx.MockTransport(handler)))
    p = P("01-zayavka.eml")
    assert crm.create_lead(p) == 777
    crm.add_note(777, p)
    assert seen[0][:3] == ("POST", "/api/v4/leads/complex", "Bearer tok")
    assert seen[1][1] == "/api/v4/leads/777/notes" and seen[1][3][0]["note_type"] == "common"
    with pytest.raises(CRMError):
        crm.add_note(777, p)


# ---------- отчёт ----------
def test_reports_render():
    _, store, _ = run()
    html = render_index(store.all())
    assert "Автоответ" in html and "Создана сделка" in html and "Сделка №" in html
    trace = render_trace(MAILS["02-schet-koi8r.eml"])
    assert "+79990004567" in trace and "leads/complex" in trace
