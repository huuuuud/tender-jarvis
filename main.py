import requests
import os

# === НАСТРОЙКИ ===
BOT_TOKEN = os.environ.get('BOT_TOKEN')
CHAT_ID = os.environ.get('CHAT_ID')

def get_tenders():
    """Парсинг zakupki.gov.ru — открытое API, без ключей"""
    result = {"found": 0, "items": []}
    
    try:
        url = "https://zakupki.gov.ru/44fz/public/api/v1/search/notice"
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; TenderJarvis/1.0)",
            "Accept": "application/json"
        }
        params_api = {
            "searchString": "аналитик",
            "page": 1,
            "pageSize": 10,
            "sort": "date",
            "order": "desc"
        }
        
        response = requests.get(url, params=params_api, headers=headers, timeout=15)
        
        if response.status_code == 200:
            data = response.json()
            notices = data.get("data", {}).get("notices", [])
            result["found"] = len(notices)
            
            for notice in notices[:10]:
                title = notice.get("title", "Без названия")
                number = notice.get("noticeNumber", "—")
                price = notice.get("initialPrice", None)
                region = notice.get("regions", [{}])[0].get("name", "Неизвестно") if notice.get("regions") else "Неизвестно"
                publish_date = notice.get("publishDateInEIS", "—")
                link = f"https://zakupki.gov.ru/44fz/public/notice/detail/{notice.get('id', '')}"
                description = notice.get("description", "Требования не указаны")[:200]
                
                result["items"].append({
                    "name": title,
                    "alternate_url": link,
                    "area": {"name": region},
                    "salary": {
                        "from": int(float(price)) if price else None,
                        "to": None,
                        "currency": "RUR"
                    },
                    "snippet": {"requirement": description},
                    "source": "zakupki.gov.ru",
                    "notice_number": number,
                    "publish_date": publish_date
                })
        else:
            print(f"zakupki.gov.ru вернул код {response.status_code}")
            return get_mock_tenders()
            
    except Exception as e:
        print(f"Ошибка при запросе к zakupki.gov.ru: {e}")
        return get_mock_tenders()
    
    return result

def get_mock_tenders():
    """Заглушка на случай, если API недоступен"""
    return {
        "found": 2,
        "items": [
            {
                "name": "Поставка оборудования для аналитики (тест)",
                "alternate_url": "https://zakupki.gov.ru/44fz/public/notice/detail/123456",
                "area": {"name": "Омская область"},
                "salary": {"from": 500000, "to": None, "currency": "RUR"},
                "snippet": {"requirement": "Поставка серверного оборудования для обработки данных."},
                "source": "Заглушка (API недоступен)",
                "notice_number": "0173200000124000001",
                "publish_date": "2026-12-26"
            },
            {
                "name": "Услуги по анализу данных (тест)",
                "alternate_url": "https://zakupki.gov.ru/44fz/public/notice/detail/789012",
                "area": {"name": "Красноярский край"},
                "salary": {"from": 300000, "to": None, "currency": "RUR"},
                "snippet": {"requirement": "Проведение аналитических исследований рынка."},
                "source": "Заглушка (API недоступен)",
                "notice_number": "0173200000124000002",
                "publish_date": "2026-12-26"
            }
        ]
    }

def ai_filter(tender):
    """Фильтр: подходит тендер или нет"""
    name = tender['name'].lower()
    description = tender['snippet']['requirement'].lower()
    
    good_keywords = ["аналитик", "анализ", "данные", "исследование", "обработка"]
    bad_keywords = ["строительство", "ремонт", "уборка", "охрана", "продукты"]
    
    has_good = any(word in name or word in description for word in good_keywords)
    has_bad = any(word in name or word in description for word in bad_keywords)
    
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
data = get_tenders()
print(f"Найдено {data['found']} тендеров. Анализируем...\n")

passed = []
for t in data['items']:
    verdict, reason = ai_filter(t)
    icon = {"PASS":"✅","FAIL":"❌"}.get(verdict,"⚪")
    print(f"{icon} {t['name']} — {reason}")
    if verdict == "PASS":
        passed.append(t)

if passed:
    msg = "🔥 <b>Подходящие тендеры:</b>\n\n"
    for t in passed:
        s = t['salary']
        price = f"{s['from']} руб." if s['from'] else "Цена не указана"
        msg += f"📋 <b>№ {t.get('notice_number', '—')}</b>\n"
        msg += f"🔹 {t['name']}\n"
        msg += f"📍 {t['area']['name']} | 💰 {price}\n"
        msg += f"📅 {t.get('publish_date', '—')}\n"
        msg += f"📋 {t['snippet']['requirement']}\n"
        msg += f"🔗 {t['alternate_url']}\n\n"
    send_to_telegram(msg)
    print(f"\n✅ Отправлено {len(passed)} тендеров в Telegram!")
else:
    send_to_telegram("😔 Сегодня подходящих тендеров не найдено.")
    print("\nНичего не подошло. Сообщение отправлено в Telegram.")
