"""Адаптеры CRM: настоящая amoCRM (REST v4) и «в память» для демо и тестов."""
import httpx

from .parser import Parsed


class CRMError(Exception):
    pass


def note_text(p: Parsed) -> str:
    lines = [f"Письмо от {p.sender}", f"Тема: {p.subject}", "", p.text or "(текст пустой)"]
    if p.attachments:
        lines += ["", "Вложения (в CRM не загружены): " + ", ".join(p.attachments)]
    return "\n".join(lines)


def lead_payload(p: Parsed) -> list[dict]:
    """Тело запроса POST /api/v4/leads/complex: сделка + контакт + компания + метка за один вызов."""
    contact_fields = []
    if p.phone:
        contact_fields.append({"field_code": "PHONE", "values": [{"value": p.phone, "enum_code": "WORK"}]})
    if p.sender:
        contact_fields.append({"field_code": "EMAIL", "values": [{"value": p.sender, "enum_code": "WORK"}]})
    embedded = {
        "contacts": [{"name": p.name, "custom_fields_values": contact_fields}],
        "tags": [{"name": p.kind}, {"name": "из почты"}],
    }
    if p.company:
        embedded["companies"] = [{"name": p.company}]
    return [{"name": f"{p.kind}: {p.subject}"[:250], "request_id": p.message_id, "_embedded": embedded}]


class AmoCRM:
    def __init__(self, subdomain: str, token: str, client: httpx.Client | None = None):
        self.base = f"https://{subdomain}.amocrm.ru/api/v4"
        self.http = client or httpx.Client(timeout=20)
        self.headers = {"Authorization": f"Bearer {token}"}

    def _post(self, path: str, body: list) -> list:
        try:
            r = self.http.post(self.base + path, json=body, headers=self.headers)
        except httpx.HTTPError as e:
            raise CRMError(f"нет связи с amoCRM: {e}") from e
        if r.status_code >= 400:
            raise CRMError(f"amoCRM ответила {r.status_code}: {r.text[:200]}")
        return r.json()

    def create_lead(self, p: Parsed) -> int:
        return int(self._post("/leads/complex", lead_payload(p))[0]["id"])

    def add_note(self, lead_id: int, p: Parsed) -> None:
        self._post(f"/leads/{lead_id}/notes", [{"note_type": "common", "params": {"text": note_text(p)}}])


class MemoryCRM:
    def __init__(self):
        self.leads: dict[int, dict] = {}
        self.notes: list[tuple[int, str]] = []
        self.down = False
        self._next = 1001

    def create_lead(self, p: Parsed) -> int:
        if self.down:
            raise CRMError("CRM недоступна (имитация сбоя)")
        lid, self._next = self._next, self._next + 1
        self.leads[lid] = lead_payload(p)[0]
        return lid

    def add_note(self, lead_id: int, p: Parsed) -> None:
        if self.down:
            raise CRMError("CRM недоступна (имитация сбоя)")
        self.notes.append((lead_id, note_text(p)))
