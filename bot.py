import os
import json
import hashlib
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin


# ============================================================
# CONFIGURACIÓN
# ============================================================

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]

PATCH_NOTES_URL = "https://www.callofduty.com/patchnotes"
BO7_PAGE_URL = "https://www.callofduty.com/blackops7"

STATE_FILE = "state.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/151.0 Safari/537.36"
    )
}


# ============================================================
# TELEGRAM
# ============================================================

def send_telegram(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"

    data = {
        "chat_id": CHAT_ID,
        "text": message,
        "disable_web_page_preview": False
    }

    response = requests.post(
        url,
        data=data,
        timeout=30
    )

    response.raise_for_status()


# ============================================================
# ESTADO
# ============================================================

def empty_state():
    return {
        "initialized": False,
        "patch_notes": [],
        "events": []
    }


def load_state():

    if not os.path.exists(STATE_FILE):
        return empty_state()

    try:

        with open(
            STATE_FILE,
            "r",
            encoding="utf-8"
        ) as file:

            state = json.load(file)

        # Compatibilidad con el estado anterior
        state.setdefault("initialized", False)
        state.setdefault("patch_notes", [])
        state.setdefault("events", [])

        return state

    except Exception:

        return empty_state()


def save_state(state):

    with open(
        STATE_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            state,
            file,
            ensure_ascii=False,
            indent=2
        )


# ============================================================
# DESCARGAR PÁGINA
# ============================================================

def get_page(url):

    response = requests.get(
        url,
        headers=HEADERS,
        timeout=30
    )

    response.raise_for_status()

    return response.text


# ============================================================
# CREAR ID ÚNICO
# ============================================================

def make_id(value):

    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()


# ============================================================
# PATCH NOTES
# ============================================================

def find_patch_notes():

    html = get_page(PATCH_NOTES_URL)

    soup = BeautifulSoup(
        html,
        "html.parser"
    )

    found = []

    for link in soup.find_all(
        "a",
        href=True
    ):

        title = link.get_text(
            " ",
            strip=True
        )

        href = urljoin(
            PATCH_NOTES_URL,
            link["href"]
        )

        title_lower = title.lower()

        # Solo BO7
        if "black ops 7" not in title_lower:
            continue

        # Debe ser Patch Notes
        if "patch notes" not in title_lower:
            continue

        item_id = make_id(href)

        found.append({
            "id": item_id,
            "title": title,
            "url": href
        })

    # Eliminar duplicados
    unique = {}

    for item in found:
        unique[item["id"]] = item

    return list(unique.values())


def check_patch_notes(state):

    notes = find_patch_notes()

    known = set(
        state["patch_notes"]
    )

    # ========================================================
    # PRIMERA EJECUCIÓN
    #
    # IMPORTANTE:
    # Si el bot nunca se ha inicializado, guarda lo que existe
    # pero NO manda alertas históricas.
    # ========================================================

    if not state["initialized"]:

        for note in notes:

            if note["id"] not in known:
                state["patch_notes"].append(
                    note["id"]
                )

        print(
            f"Inicialización: {len(notes)} Patch Notes encontradas."
        )

        return

    # ========================================================
    # EJECUCIONES POSTERIORES
    # ========================================================

    for note in notes:

        if note["id"] in known:
            continue

        message = (
            "🚨 NUEVA ACTUALIZACIÓN DE BO7\n\n"
            f"📝 {note['title']}\n\n"
            "📦 Tamaño: aún no confirmado\n\n"
            f"🔗 {note['url']}"
        )

        send_telegram(message)

        state["patch_notes"].append(
            note["id"]
        )

        print(
            f"Nueva Patch Note detectada: {note['title']}"
        )


# ============================================================
# ANALIZAR SI UNA PUBLICACIÓN TIENE EVENTO CON CAMO
# ============================================================

def is_camo_event(text):

    text_lower = text.lower()

    # --------------------------------------------------------
    # Tiene que hablar de un evento
    # --------------------------------------------------------

    event_keywords = [
        "event",
        "evento",
        "in-game event",
        "event rewards",
        "event reward"
    ]

    has_event = any(
        keyword in text_lower
        for keyword in event_keywords
    )

    if not has_event:
        return False

    # --------------------------------------------------------
    # Tiene que ser Multiplayer
    # --------------------------------------------------------

    multiplayer_keywords = [
        "multiplayer",
        "multijugador",
        "mp"
    ]

    has_multiplayer = any(
        keyword in text_lower
        for keyword in multiplayer_keywords
    )

    if not has_multiplayer:
        return False

    # --------------------------------------------------------
    # Tiene que haber camo
    # --------------------------------------------------------

    camo_keywords = [
        "camo",
        "camouflage",
        "weapon camo",
        "animated camo",
        "animated camouflage"
    ]

    has_camo = any(
        keyword in text_lower
        for keyword in camo_keywords
    )

    if not has_camo:
        return False

    # --------------------------------------------------------
    # Tiene que indicar que se obtiene jugando,
    # completando desafíos o progresión.
    # --------------------------------------------------------

    free_reward_keywords = [
        "earn",
        "earned",
        "unlock",
        "unlocked",
        "reward",
        "rewards",
        "challenge",
        "challenges",
        "complete challenges",
        "complete the challenge",
        "progression",
        "play to earn",
        "earnable",
        "free reward"
    ]

    has_earn_method = any(
        keyword in text_lower
        for keyword in free_reward_keywords
    )

    if not has_earn_method:
        return False

    # --------------------------------------------------------
    # Excluir contenido claramente de pago
    # --------------------------------------------------------

    paid_keywords = [
        "store bundle",
        "bundle",
        "blackcell",
        "black cell",
        "purchase",
        "purchasable",
        "buy now",
        "cod points",
        "call of duty points",
        "store item",
        "shop"
    ]

    # Si habla de pago Y no hay indicación clara
    # de que el camo es una recompensa de evento,
    # no lo consideramos válido.
    paid_hits = sum(
        keyword in text_lower
        for keyword in paid_keywords
    )

    reward_hits = sum(
        keyword in text_lower
        for keyword in [
            "event reward",
            "event rewards",
            "earn",
            "challenge",
            "challenges",
            "unlock"
        ]
    )

    if paid_hits >= 2 and reward_hits < 2:
        return False

    # --------------------------------------------------------
    # Excluir eventos únicamente de Zombies
    # --------------------------------------------------------

    zombie_keywords = [
        "zombies only",
        "zombies-exclusive",
        "zombies exclusive"
    ]

    if any(
        keyword in text_lower
        for keyword in zombie_keywords
    ):

        return False

    # --------------------------------------------------------
    # Excluir eventos únicamente de Warzone
    # --------------------------------------------------------

    warzone_keywords = [
        "warzone only",
        "warzone-exclusive",
        "warzone exclusive"
    ]

    if any(
        keyword in text_lower
        for keyword in warzone_keywords
    ):

        return False

    return True


# ============================================================
# ENCONTRAR PUBLICACIONES DE BO7
# ============================================================

def find_bo7_articles():

    html = get_page(
        BO7_PAGE_URL
    )

    soup = BeautifulSoup(
        html,
        "html.parser"
    )

    articles = []

    for link in soup.find_all(
        "a",
        href=True
    ):

        title = link.get_text(
            " ",
            strip=True
        )

        href = urljoin(
            BO7_PAGE_URL,
            link["href"]
        )

        if not title:
            continue

        href_lower = href.lower()

        # Solo publicaciones relacionadas con BO7
        if "blackops7" not in href_lower:
            continue

        # Evitar enlaces internos irrelevantes
        if "/blog/" not in href_lower:
            continue

        articles.append({
            "title": title,
            "url": href
        })

    # Eliminar duplicados
    unique = {}

    for article in articles:
        unique[article["url"]] = article

    return list(unique.values())


# ============================================================
# REVISAR EVENTOS
# ============================================================

def check_camo_events(state):

    articles = find_bo7_articles()

    known = set(
        state["events"]
    )

    for article in articles:

        try:

            article_html = get_page(
                article["url"]
            )

            soup = BeautifulSoup(
                article_html,
                "html.parser"
            )

            text = soup.get_text(
                " ",
                strip=True
            )

        except Exception as error:

            print(
                f"No se pudo leer {article['url']}: {error}"
            )

            continue

        # No es evento válido
        if not is_camo_event(text):
            continue

        item_id = make_id(
            article["url"]
        )

        # Ya avisado
        if item_id in known:
            continue

        # Detectar animated camo
        text_lower = text.lower()

        animated = (
            "animated camo" in text_lower
            or "animated camouflage" in text_lower
        )

        if animated:
            camo_type = "✨ Animated Camo"
        else:
            camo_type = "🎨 Weapon Camo"

        message = (
            "🎨 NUEVO EVENTO DE BO7\n\n"
            "🎮 Multiplayer\n"
            f"{camo_type}\n"
            "🆓 Recompensa obtenible jugando\n\n"
            f"📝 {article['title']}\n\n"
            f"🔗 {article['url']}"
        )

        send_telegram(message)

        state["events"].append(
            item_id
        )

        print(
            f"Nuevo evento con camo: {article['title']}"
        )


# ============================================================
# MAIN
# ============================================================

def main():

    state = load_state()

    print("===================================")
    print("BO7 Telegram Alerts")
    print("===================================")

    try:

        check_patch_notes(state)

    except Exception as error:

        print(
            f"Error revisando Patch Notes: {error}"
        )

    try:

        check_camo_events(state)

    except Exception as error:

        print(
            f"Error revisando eventos: {error}"
        )

    # La inicialización se marca AL FINAL.
    state["initialized"] = True

    save_state(state)

    print("Proceso terminado.")


if __name__ == "__main__":
    main()
