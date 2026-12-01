"""Источник писем: настоящий IMAP или имитация из списка/папки .eml."""
import imaplib
from pathlib import Path


class ImapMailbox:
    def __init__(self, host: str, user: str, password: str, folder: str = "INBOX", limit: int = 200):
        self.host, self.user, self.password, self.folder, self.limit = host, user, password, folder, limit

    def fetch_all(self) -> list[bytes]:
        box = imaplib.IMAP4_SSL(self.host)
        try:
            box.login(self.user, self.password)
            box.select(self.folder, readonly=True)  # письма не помечаются прочитанными
            _, data = box.search(None, "ALL")
            out = []
            for num in data[0].split()[-self.limit:]:
                _, msg = box.fetch(num, "(BODY.PEEK[])")
                out.append(msg[0][1])
            return out
        finally:
            try:
                box.logout()
            except imaplib.IMAP4.error:
                pass


class FakeMailbox:
    """Имитация ящика: письма берутся из списка байтов или из папки с .eml."""

    def __init__(self, raws: list[bytes]):
        self.raws = list(raws)

    @classmethod
    def from_dir(cls, folder: str) -> "FakeMailbox":
        return cls([p.read_bytes() for p in sorted(Path(folder).glob("*.eml"))])

    def fetch_all(self) -> list[bytes]:
        return list(self.raws)
