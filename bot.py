import os
import json
import hashlib
import requests
from bs4 import BeautifulSoup

# =========================
# CONFIGURACIÓN
# =========================

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]

PATCH_NOTES_URL = "https://www.callofduty.com/patchnotes"
BO7_BLOG_URL = "https://www.callofduty.com/blog/blackops7"

STATE_FILE = "state.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/151.0 Safari/537.36"
    )
}


# =========================
# TELEGRAM
# =========================

def send_telegram(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"

    data = {
        "chat_id": CHAT_ID,
        "text": message,
        "disable_web_page_preview": False
    }

    response = requests.post(url, data=data, timeout=30)
    response.raise_for_status()


# =========================
# ESTADO
# =========================

def load_state():
    if not os.path.exists(STATE_FILE):
        return {
            "patch_notes": [],
            "events": []
        }

    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {
            "patch_notes": [],
            "events": []
        }


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


# =========================
# DESCARGAR PÁGINA
# =========================

def get_page(url):
    response = requests.get(
        url,
        headers=HEADERS,
        timeout=30
    )

    response.raise_for_status()

    return response.text


# =========================
# PATCH NOTES
# =========================

def check_patch_notes(state):
    html = get_page(PATCH_NOTES_URL)
    soup = BeautifulSoup(html, "html.parser")

    found = []

    for link in soup.find_all("a", href=True):

        title = link.get_text(" ", strip=True)
        href = link["href"]

        if "Black Ops 7" not in title:
            continue

        if "Patch Notes" not in title:
            continue

        if href.startswith("/"):
            href = "https://www.callofduty.com" + href

        item_id = hashlib.sha256(
            href.encode("utf-8")
        ).hexdigest()

        found.append({
            "id": item_id,
            "title": title,
            "url": href
        })

    previous = set(state["patch_notes"])

    new_items = [
        item for item in found
        if item["id"] not in previous
    ]

    for item in found:
        if item["id"] not in state["patch_notes"]:
            state["patch_notes"].append(item["id"])

    for item in new_items:
        message = (
            "🚨 NUEVA ACTUALIZACIÓN DE BO7\n\n"
            f"📝 {item['title']}\n\n"
            f"🔗 {item['url']}"
        )

        send_telegram(message)


# =========================
# EVENTOS CON CAMOS
# =========================

def check_camo_events(state):
    html = get_page(BO7_BLOG_URL)
    soup = BeautifulSoup(html, "html.parser")

    found_events = []

    for article in soup.find_all(["article", "a"]):

        text = article.get_text(
            " ",
            strip=True
        )

        if not text:
            continue

        text_lower = text.lower()

        # Debe ser un contenido relacionado con eventos
        if "event" not in text_lower:
            continue

        # Debe mencionar multiplayer
        multiplayer = (
            "multiplayer" in text_lower
            or " mp " in f" {text_lower} "
            or "(mp" in text_lower
        )

        if not multiplayer:
            continue

        # Debe mencionar camo
        camo = (
            "camo" in text_lower
            or "camouflage" in text_lower
            or "weapon camo" in text_lower
        )

        if not camo:
            continue

        # Evitar eventos que sean únicamente de Zombies/Warzone
        if "(zm)" in text_lower and "(mp" not in text_lower:
            continue

        if "(wz)" in text_lower and "(mp" not in text_lower:
            continue

        # Intentar obtener URL
        href = None

        if article.name == "a":
            href = article.get("href")

        else:
            link = article.find("a", href=True)

            if link:
                href = link.get("href")

        if not href:
            continue

        if href.startswith("/"):
            href = "https://www.callofduty.com" + href

        item_id = hashlib.sha256(
            (href + text).encode("utf-8")
        ).hexdigest()

        found_events.append({
            "id": item_id,
            "text": text[:1000],
            "url": href
        })

    # Eliminar duplicados
    unique_events = {}

    for event in found_events:
        unique_events[event["id"]] = event

    new_events = [
        event
        for event in unique_events.values()
        if event["id"] not in state["events"]
    ]

    for event in unique_events.values():

        if event["id"] not in state["events"]:
            state["events"].append(event["id"])

    for event in new_events:

        message = (
            "🎨 NUEVO EVENTO DE BO7 CON CAMO\n\n"
            "🎮 Multiplayer\n"
            "🎨 Incluye recompensa de camuflaje\n"
            "🆓 Evento con recompensa obtenible jugando\n\n"
            f"📋 {event['text']}\n\n"
            f"🔗 {event['url']}"
        )

        send_telegram(message)


# =========================
# EJECUCIÓN
# =========================

def main():

    state = load_state()

    try:
        check_patch_notes(state)
    except Exception as e:
        print("Error revisando Patch Notes:", e)

    try:
        check_camo_events(state)
    except Exception as e:
        print("Error revisando eventos:", e)

    save_state(state)


if __name__ == "__main__":
    main()
