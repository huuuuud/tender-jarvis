import requests
import xml.etree.ElementTree as ET
import os
import html

# === НАСТРОЙКИ ===
BOT_TOKEN = os.environ.get('BOT_TOKEN')
CHAT_ID = os.environ.get('CHAT_ID')

# RSS-ссылка с zakupki.gov.ru
RSS_URL = "https://zakupki.gov.ru/epz/order/extendedsearch/rss.html?searchString=аналитик&morphology=on&search-filter=Дате+размещения&pageNumber=1&sortDirection=false&recordsPerPage=_10&showLotsInfoHidden=false&sortBy=UPDATE_DATE&fz44=on&fz223=on&af=on&ca=on&pc=on&pa=on&priceToGeneral=600000&currencyIdGeneral=-1&gws=Выберите+тип+закупки"

# Ключевые слова для фильтрации
GOOD_KEYWORDS = ["аналитик", "анализ", "данные", "исследование", "обработка", "консалтинг"]
BAD_KEYWORDS = ["строительство", "ремонт", "уборка", "охрана", "продукты", "питание"]

def parse_rss():
    """Парсинг RSS с zakupki.gov.ru + диагностика"""
    tenders = []
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
            "Accept": "application/xml, text/xml, application/rss+xml, */*"
        }
        response = requests.get(RSS_URL, headers=headers, timeout=20)

        # === ДИАГНОСТИКА: что реально вернул сайт ===
        print(f"STATUS: {response.status_code}")
        print(f"CONTENT-TYPE: {response.headers.get('Content-Type', 'нет')}")
        print(f"ДЛИНА ОТВЕТА: {len(response.content)} байт")
        print(f"НАЧАЛО ОТВЕТА:\n{response.text[:600]}")
        # ============================================

        if response.status_code == 200 and response.content.strip().startswith(b'<?xml'):
            root = ET.fromstring(response.content)
            for item in root.findall('.//item'):
                title = html.unescape(item.findtext('title', 'Без названия'))
                link = item.findtext('link', '')
                description = html.unescape(item.findtext('description', 'Описание не указано'))
                pub_date = item.findtext('pubDate', '—')
                notice_number = "—"
                if '(' in title and ')' in title:
                    notice_number = title[title.index('(')+1:title.index(')')]
                tenders.append({
                    "name": title, "link": link,
                    "description": description[:200],
                    "pub_date": pub_date, "notice_number": notice_number
                })
        else:
            print(">>> Ответ НЕ XML-фид — скорее всего блокировка или это HTML-страница")
            return get_mock_tenders()

    except Exception as e:
        print(f">>> ИСКЛЮЧЕНИЕ: {type(e).__name__}: {e}")
        return get_mock_tenders()

    return tenders
    
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; TenderJarvis/1.0)",
            "Accept": "application/xml, text/xml"
        }
        
        response = requests.get(RSS_URL, headers=headers, timeout=15)
        
        if response.status_code == 200:
            # Парсим XML
            root = ET.fromstring(response.content)
            
            # Ищем все item в channel
            for item in root.findall('.//item'):
                title = item.findtext('title', 'Без названия')
                link = item.findtext('link', '')
                description = item.findtext('description', 'Описание не указано')
                pub_date = item.findtext('pubDate', '—')
                
                # Декодируем HTML-сущности
                title = html.unescape(title)
                description = html.unescape(description)
                
                # Извлекаем номер закупки из title (обычно в скобках)
                notice_number = "—"
                if '(' in title and ')' in title:
                    notice_number = title[title.index('(')+1:title.index(')')]
                
                tenders.append({
                    "name": title,
                    "link": link,
                    "description": description[:200],
                    "pub_date": pub_date,
                    "notice_number": notice_number
                })
        else:
            print(f"RSS вернул код {response.status_code}")
            return get_mock_tenders()
            
    except Exception as e:
        print(f"Ошибка при парсинге RSS: {e}")
        return get_mock_tenders()
    
    return tenders

def get_mock_tenders():
    """Заглушка на случай, если RSS недоступен"""
    return [
        {
            "name": "Поставка оборудования для аналитики (тест)",
            "link": "https://zakupki.gov.ru/44fz/public/notice/detail/123456",
            "description": "Поставка серверного оборудования для обработки данных.",
            "pub_date": "2026-12-26",
            "notice_number": "0173200000124000001"
        },
        {
            "name": "Услуги по анализу данных (тест)",
            "link": "https://zakupki.gov.ru/44fz/public/notice/detail/789012",
            "description": "Проведение аналитических исследований рынка.",
            "pub_date": "2026-12-26",
            "notice_number": "0173200000124000002"
        }
    ]

def ai_filter(tender):
    """Фильтр: подходит тендер или нет"""
    name = tender['name'].lower()
    description = tender['description'].lower()
    
    has_good = any(word in name or word in description for word in GOOD_KEYWORDS)
    has_bad = any(word in name or word in description for word in BAD_KEYWORDS)
    
    if has_bad and not has_good:
        return "FAIL", "не подходит по тематике"
    if has_good:
        return "PASS", "подходит по ключевым словам"
    
    return "?", "не удалось определить"

def send_to_telegram(text):
    """Отправка сообщения в Telegram"""
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": text, "parse_mode": "HTML"})

# === ЗАПУСК ===
print("Парсим RSS с zakupki.gov.ru...\n")
tenders = parse_rss()
print(f"Найдено {len(tenders)} тендеров. Анализируем...\n")

passed = []
for t in tenders:
    verdict, reason = ai_filter(t)
    icon = {"PASS":"✅","FAIL":"❌"}.get(verdict,"⚪")
    print(f"{icon} {t['name']} — {reason}")
    if verdict == "PASS":
        passed.append(t)

if passed:
    msg = "🔥 <b>Подходящие тендеры:</b>\n\n"
    for t in passed:
        msg += f"📋 <b>№ {t['notice_number']}</b>\n"
        msg += f"🔹 {t['name']}\n"
        msg += f"📅 {t['pub_date']}\n"
        msg += f"📋 {t['description']}\n"
        msg += f"🔗 {t['link']}\n\n"
    send_to_telegram(msg)
    print(f"\n✅ Отправлено {len(passed)} тендеров в Telegram!")
else:
    send_to_telegram("😔 Сегодня подходящих тендеров не найдено.")
    print("\nНичего не подошло. Сообщение отправлено в Telegram.")
