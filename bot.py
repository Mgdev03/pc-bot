import json, os, re, sys, time
import requests
from bs4 import BeautifulSoup

SUCHBEGRIFFE = ["gaming-pc", "pc"]
MIN_PREIS, MAX_PREIS = 500, 1001
GESUCHT = re.compile(r"(?<!\d)4070(?!\d)")
BASIS = "https://www.kleinanzeigen.de"
DATEI = "gesehen.json"
KOPF = {"User-Agent": "Mozilla/5.0 (privater Suchbot)", "Accept-Language": "de-DE"}

def laden(url):
    time.sleep(4)
    r = requests.get(url, headers=KOPF, timeout=30)
    if r.status_code in (403, 429):
        sys.exit(f"Kleinanzeigen blockiert den Abruf ({r.status_code}). Abbruch.")
    r.raise_for_status()
    return BeautifulSoup(r.text, "html.parser")

def preis_zahl(text):
    m = re.search(r"(\d[\d.]*)\s*€", text)
    return int(m.group(1).replace(".", "")) if m else None

def text_von(seite, wahl):
    e = seite.select_one(wahl)
    return e.get_text(" ", strip=True) if e else ""

def senden(nachricht):
    r = requests.post(f"https://ntfy.sh/{os.environ['NTFY_THEMA']}",
                      data=nachricht.encode("utf-8"), timeout=30)
    if not r.ok:
        sys.exit(f"ntfy-Fehler {r.status_code}: Themennamen prüfen.")

def main():
    try:
        with open(DATEI) as f:
            gesehen = json.load(f)
    except FileNotFoundError:
        gesehen = []
    bekannt = set(gesehen)
    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
        senden("Test: Dein Bot kann dich erreichen.")
        print("Testnachricht gesendet")

    for begriff in SUCHBEGRIFFE:
        url = f"{BASIS}/s-anzeige:angebote/preis:{MIN_PREIS}:{MAX_PREIS}/{begriff}/k0"
        anzeigen = laden(url).select("[data-adid][data-href]")
        print(begriff, "-", len(anzeigen), "Anzeigen gefunden")
        if not anzeigen:
            sys.exit("Keine Anzeigen erkannt. Seite geändert oder blockiert?")

        for a in anzeigen:
            nr = a["data-adid"]
            if nr in bekannt:
                continue
            link = BASIS + a["data-href"]
            beschreibung = ""
            titel = text_von(a, "h2")
            preis = preis_zahl(text_von(a, "[class*='price-shipping--price']"))
            fundort = "Titel" if GESUCHT.search(titel) else None

            if not fundort or preis is None:
                seite = laden(link)
                titel = text_von(seite, "#viewad-title") or titel
                preis = preis or preis_zahl(text_von(seite, "#viewad-price"))
                beschreibung = text_von(seite, "#viewad-description-text")
                if not fundort and GESUCHT.search(beschreibung):
                    fundort = "Beschreibung"

            gelesen = "" if fundort == "Titel" else f", Beschreibung {len(beschreibung)} Zeichen"
            print(f"{nr}: Preis {preis}, 4070: {fundort or 'nein'}{gelesen}")

            if fundort and preis and MIN_PREIS <= preis <= MAX_PREIS:
                senden(f"4070 im {fundort}!\n{titel}\n{preis} €\n{link}")

            bekannt.add(nr)
            gesehen.append(nr)
            with open(DATEI, "w") as f:
                json.dump(gesehen[-3000:], f)

if __name__ == "__main__":
    main()
