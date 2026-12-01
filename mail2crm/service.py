"""Один проход: письма из ящика → сделки и примечания в CRM."""
from dataclasses import asdict

from .crm import CRMError, lead_payload
from .parser import parse


def run_once(mailbox, crm, store, rules: dict | None = None) -> dict:
    """Обрабатывает ящик. Уже обработанные письма пропускает без следа; сбой CRM оставляет письмо в очереди."""
    parsed = [parse(raw, rules) for raw in mailbox.fetch_all()]
    parsed.sort(key=lambda p: p.received)  # сначала старые: родитель цепочки раньше ответа
    stats = {"seen": len(parsed), "new": 0, "created": 0, "noted": 0, "skipped": 0, "pending": 0}
    for p in parsed:
        if store.is_done(p.message_id):
            continue
        stats["new"] += 1
        if p.skip_reason:
            store.save(p, "skipped", p.skip_reason)
            stats["skipped"] += 1
            continue
        extracted = {k: v for k, v in asdict(p).items() if k not in ("text", "signature", "refs")}
        try:
            lead_id, waiting = store.lead_for_thread(p.refs)
            if waiting:
                raise CRMError("ждёт письмо, с которого начиналась цепочка")
            if lead_id:
                crm.add_note(lead_id, p)
                store.save(p, "noted", "ответ в цепочке: добавлено примечание", lead_id, None, extracted, p.text)
                stats["noted"] += 1
            else:
                lead_id = crm.create_lead(p)
                store.save(p, "created", "", lead_id, lead_payload(p), extracted, p.text)
                stats["created"] += 1
        except CRMError as e:
            store.save(p, "pending", str(e), None, lead_payload(p), extracted, p.text)
            stats["pending"] += 1
    return stats
