import tomllib

DEFAULT_RULES = {
    "рекламация": ["рекламац", "претензи", "брак", "сломал", "не работает"],
    "вопрос по счёту": ["счёт", "счет", "оплат", "акт сверки", "накладн"],
    "заявка": ["заявк", "заказ", "стоимост", "цена", "коммерческ", "хотим", "хочу"],
}
DEFAULT_KIND = "прочее"


def load(path: str) -> dict:
    with open(path, "rb") as f:
        cfg = tomllib.load(f)
    cfg.setdefault("rules", DEFAULT_RULES)
    cfg.setdefault("database", {"path": "mail2crm.sqlite3"})
    return cfg
