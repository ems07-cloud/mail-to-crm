"""Отчёты в виде обычных HTML-страниц: сводка по ящику и разбор одного письма."""
import email
import json
from email import policy
from html import escape as e

from .crm import lead_payload
from .parser import body_text, parse

STATUS = {"created": ("Создана сделка", "ok"), "noted": ("Примечание к сделке", "note"),
          "skipped": ("Отброшено", "skip"), "pending": ("В очереди", "wait")}

CSS = """
:root{--bg:#f4f6f9;--card:#fff;--ink:#1c2430;--mute:#667085;--line:#dfe4ec;--ok:#157f3b;--note:#1d5fd1;--skip:#8a5a00;--wait:#b42318}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.45 "Segoe UI",Arial,sans-serif;padding:24px}
h1{font-size:26px;margin:0 0 4px}.sub{color:var(--mute);margin-bottom:18px}
.tiles{display:flex;gap:14px;margin-bottom:18px;flex-wrap:wrap}.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 20px;min-width:150px}
.tile b{font-size:32px;display:block}.tile span{color:var(--mute);font-size:15px}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden}
th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line);vertical-align:top}th{background:#eef1f6;font-size:15px;color:var(--mute)}
.b{display:inline-block;padding:2px 10px;border-radius:99px;font-size:15px;font-weight:600;white-space:nowrap}
.ok{background:#e3f5ea;color:var(--ok)}.note{background:#e3edfd;color:var(--note)}.skip{background:#fdf1d8;color:var(--skip)}.wait{background:#fde7e5;color:var(--wait)}
small{color:var(--mute)}
.cols{display:grid;grid-template-columns:.85fr .75fr 1.7fr;gap:14px;align-items:start}
.col{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}.col h2{font-size:18px;margin:0 0 10px}
pre{margin:0;white-space:pre-wrap;word-break:break-word;font:15px/1.45 Consolas,monospace}.cut{color:#98a2b3;text-decoration:line-through}
dl{margin:0;display:grid;grid-template-columns:auto 1fr;gap:6px 12px}dt{color:var(--mute)}dd{margin:0;font-weight:600}
"""


def _page(title: str, body: str) -> str:
    return f"<!doctype html><html lang='ru'><meta charset='utf-8'><title>{e(title)}</title><style>{CSS}</style><body>{body}</body></html>"


def render_index(rows, title: str = "Заявки из почты в CRM") -> str:
    count = {k: sum(1 for r in rows if r["status"] == k) for k in STATUS}
    tiles = [("Писем в ящике", len(rows)), ("Создано сделок", count["created"]),
             ("Добавлено в сделки", count["noted"]), ("Отброшено", count["skipped"]), ("В очереди", count["pending"])]
    out = [f"<h1>{e(title)}</h1><div class='sub'>Что пришло, что создано в CRM и что отброшено — и почему</div><div class='tiles'>"]
    out += [f"<div class='tile'><b>{n}</b><span>{e(t)}</span></div>" for t, n in tiles]
    out.append("</div><table><tr><th>Получено</th><th>От кого</th><th>Тема</th><th>Тип</th><th>Результат</th><th>Пояснение</th></tr>")
    for r in rows:
        label, cls = STATUS[r["status"]]
        more = r["reason"] or ""
        if r["lead_id"]:
            more = (more + " " if more else "") + f"Сделка №{r['lead_id']}"
        out.append(f"<tr><td>{e(r['received'] or '')}</td><td>{e(r['sender'] or '')}</td><td>{e(r['subject'] or '')}</td>"
                   f"<td>{e(r['kind'] or '—')}</td><td><span class='b {cls}'>{label}</span></td><td><small>{e(more)}</small></td></tr>")
    out.append("</table>")
    return _page(title, "".join(out))


def _fmt(obj, pad: int = 0) -> str:
    """JSON с короткими кусками в одну строку, чтобы запрос читался целиком."""
    flat = json.dumps(obj, ensure_ascii=False)
    if len(flat) <= 70 or not isinstance(obj, (dict, list)):
        return flat
    sp = " " * (pad + 2)
    end = "\n" + " " * pad
    if isinstance(obj, dict):
        items = [sp + json.dumps(k, ensure_ascii=False) + ": " + _fmt(v, pad + 2) for k, v in obj.items()]
        return "{\n" + ",\n".join(items) + end + "}"
    return "[\n" + ",\n".join(sp + _fmt(v, pad + 2) for v in obj) + end + "]"


def render_trace(raw: bytes, rules: dict | None = None) -> str:
    """Письмо → что из него извлечено → какой запрос уйдёт в CRM."""
    p = parse(raw, rules)
    msg = email.message_from_bytes(raw, policy=policy.default)
    text = body_text(msg).strip()
    own = p.text
    head = (f"От: {msg['From']}\nТема: {p.subject}\nДата: {msg['Date']}\n"
            f"Кодировка текста: {msg.get_content_charset() or 'utf-8'}\n\n")
    shown = e(own) + f"<span class='cut'>{e(text[len(own):])}</span>" if text.startswith(own) else e(text)
    fields = [("Имя", p.name), ("Телефон", p.phone), ("Компания", p.company or "—"), ("Почта", p.sender),
              ("Тип", p.kind), ("Вложения", ", ".join(p.attachments) or "нет")]
    dl = "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in fields)
    payload = _fmt(lead_payload(p))
    body = ("<h1>Одно письмо: от текста до запроса в CRM</h1><div class='sub'>Зачёркнуто то, что сервис отбросил (подпись и цитаты)</div>"
            f"<div class='cols'><div class='col'><h2>1. Письмо</h2><pre>{e(head)}{shown}</pre></div>"
            f"<div class='col'><h2>2. Что извлечено</h2><dl>{dl}</dl></div>"
            f"<div class='col'><h2>3. Запрос в amoCRM</h2><small>POST /api/v4/leads/complex</small><pre>{e(payload)}</pre></div></div>")
    return _page("Разбор письма", body)
