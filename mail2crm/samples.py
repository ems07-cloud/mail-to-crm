"""Вымышленные письма для демонстрации и тестов (адреса example.ru, телефоны +7 999 000-..-..)."""
from email.header import Header
from email.message import EmailMessage, Message
from pathlib import Path

TO = "zayavki@example.ru"


def _mail(name, mid, frm, subject, body, date, charset="utf-8", **headers):
    if charset == "utf-8":
        m = EmailMessage()
        m["From"], m["Subject"] = frm, subject
        m.set_content(body, charset=charset)
    else:  # старые кодировки: заголовки и тело кодируем так, как это делали почтовые программы
        m = Message()
        who, addr = frm.rsplit(" <", 1)
        m["From"] = Header(who, charset).encode() + " <" + addr
        m["Subject"] = Header(subject, charset)
        m.set_payload(body, charset)
    m["To"], m["Date"], m["Message-ID"] = TO, date, mid
    for k, v in headers.items():
        m[k.replace("_", "-")] = v
    return name, m


def build() -> list[tuple[str, EmailMessage]]:
    out = []
    out.append(_mail("01-zayavka.eml", "<a1@example.ru>", "Ирина Ветрова <i.vetrova@romashka.example.ru>",
        "Заявка на разработку интернет-магазина",
        "Здравствуйте!\nХотим заказать интернет-магазин на 300 товаров. Подскажите стоимость и сроки.\n\n"
        "С уважением,\nИрина Ветрова\nООО «Ромашка-Опт»\nтел. +7 999 000-12-34",
        "Mon, 30 Nov 2026 09:05:00 +0300"))
    out.append(_mail("02-schet-koi8r.eml", "<a2@example.ru>", "Павел Грибов <p.gribov@example.ru>",
        "Вопрос по счёту 45",
        "Добрый день! Мы оплатили счёт 45 от 12.11, но акт до сих пор не пришёл. Проверьте, пожалуйста, оплату.\n\n"
        "-- \nПавел Грибов\nКомпания: ИП Грибов и сын\n8 (999) 000-45-67",
        "Mon, 30 Nov 2026 09:40:00 +0300", charset="koi8-r"))
    out.append(_mail("03-reklamaciya-cp1251.eml", "<a3@example.ru>", "Светлана Ключникова <s.klyuchnikova@example.ru>",
        "Претензия: форма заявок не работает",
        "Здравствуйте. Форма заявок на нашем сайте перестала работать с понедельника, клиенты жалуются. "
        "Разберитесь срочно.\n\nМеня зовут Светлана Ключникова, ООО «Зелёный двор», +7 999 000-77-88.",
        "Mon, 30 Nov 2026 10:15:00 +0300", charset="windows-1251"))
    n, m = _mail("04-s-vlozheniem.eml", "<a4@example.ru>", "Олег Дроздов <o.drozdov@example.ru>",
        "Техническое задание на бота",
        "Добрый день, прикладываю ТЗ. Нужна цена и срок.\n\nОлег\nАО «Север-Сервис»\n+7 999 000-31-31",
        "Mon, 30 Nov 2026 11:00:00 +0300")
    m.add_attachment(b"%PDF-1.4 demo", maintype="application", subtype="pdf", filename="TZ-bot.pdf")
    out.append((n, m))
    out.append(_mail("05-avtootvet.eml", "<a5@example.ru>", "Служба почты <robot@mail.example.ru>",
        "Автоответ: Я в отпуске", "Я в отпуске до 15 декабря, отвечу позже.",
        "Mon, 30 Nov 2026 11:05:00 +0300", Auto_Submitted="auto-replied"))
    out.append(_mail("06-rassylka.eml", "<a6@example.ru>", "Новости отрасли <news@example.ru>",
        "Дайджест недели: 10 трендов", "Читайте в выпуске...\n\nОтписаться: https://example.ru/unsub",
        "Mon, 30 Nov 2026 11:30:00 +0300", List_Unsubscribe="<https://example.ru/unsub>", Precedence="bulk"))
    out.append(_mail("07-otvet-v-cepochke.eml", "<a7@example.ru>", "Ирина Ветрова <i.vetrova@romashka.example.ru>",
        "Re: Заявка на разработку интернет-магазина",
        "Уточняю: каталог нужен с фильтрами, покупка картой на сайте. Пришлю примеры сайтов вечером.\n\n"
        "Ирина Ветрова\n\n"
        "Пн, 30 ноя 2026 в 09:20, Менеджер <zayavki@example.ru> написал(а):\n"
        "> Добрый день! Уточните, пожалуйста, нужен ли каталог с фильтрами?\n"
        "> -- \n> Менеджер\n",
        "Mon, 30 Nov 2026 14:00:00 +0300", In_Reply_To="<a1@example.ru>", References="<a1@example.ru>"))
    out.append(_mail("08-bez-temy.eml", "<a8@example.ru>", "Игорь Лесной <i.lesnoy@example.ru>",
        "Вопрос", "Подскажите, вы работаете с филиалами в других городах?\n\nИгорь, +7 999 000-90-90",
        "Mon, 30 Nov 2026 15:00:00 +0300"))
    return out


def write_dir(folder: str) -> list[bytes]:
    Path(folder).mkdir(parents=True, exist_ok=True)
    raws = []
    for name, m in build():
        raw = m.as_bytes()
        (Path(folder) / name).write_bytes(raw)
        raws.append(raw)
    return raws
