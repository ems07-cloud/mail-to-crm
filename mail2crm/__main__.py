"""Боевой запуск одного прохода:  python -m mail2crm config.toml  (по расписанию, например раз в 5 минут)."""
import sys

from .config import load
from .crm import AmoCRM
from .db import Store
from .mailbox import ImapMailbox
from .service import run_once

if __name__ == "__main__":
    cfg = load(sys.argv[1] if len(sys.argv) > 1 else "config.toml")
    box = ImapMailbox(**cfg["imap"])
    crm = AmoCRM(cfg["amocrm"]["subdomain"], cfg["amocrm"]["token"])
    print(run_once(box, crm, Store(cfg["database"]["path"]), cfg["rules"]))
