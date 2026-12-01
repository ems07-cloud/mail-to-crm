"""Демонстрация без аккаунтов: ящик заменён папкой с вымышленными письмами, CRM — «памятью».
Запуск:  python demo.py   →  откроются out/report.html и out/trace.html"""
import sys
import webbrowser
from pathlib import Path

from mail2crm import samples
from mail2crm.crm import MemoryCRM
from mail2crm.db import Store
from mail2crm.mailbox import FakeMailbox
from mail2crm.report import render_index, render_trace
from mail2crm.service import run_once

OUT = Path(__file__).parent / "out"


def main(open_browser: bool = True) -> None:
    OUT.mkdir(exist_ok=True)
    raws = samples.write_dir(str(Path(__file__).parent / "samples"))
    box, crm, store = FakeMailbox(raws), MemoryCRM(), Store()

    crm.down = True
    print("1) CRM недоступна:", run_once(box, crm, store))
    crm.down = False
    print("2) CRM снова работает:", run_once(box, crm, store))
    print("3) Повторный запуск:", run_once(box, crm, store))
    print(f"В CRM: сделок {len(crm.leads)}, примечаний {len(crm.notes)}")

    (OUT / "report.html").write_text(render_index(store.all()), encoding="utf-8")
    (OUT / "trace.html").write_text(render_trace(raws[1]), encoding="utf-8")
    print("Отчёты:", OUT / "report.html", "и", OUT / "trace.html")
    if open_browser:
        webbrowser.open((OUT / "report.html").as_uri())


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
