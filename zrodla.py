"""Odjazdy ZTM i pogoda. Wątek w tle pobiera, ekran tylko czyta ostatni wynik."""
import datetime as dt
import json
import threading
import time
import urllib.request

from dane import STREFA, teraz

ODJAZDY = "https://ckan2.multimediagdansk.pl/departures?stopId=%d"
PRZYSTANKI = ("https://ckan.multimediagdansk.pl/dataset/c24aa637-3619-4dc2-a171-a23eec8f2172/resource/"
              "d3e96eb6-25ad-4d6c-8651-b1eb39155945/download/stopsingdansk.json")
POGODA = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s&current=temperature_2m,weather_code"
          "&hourly=weather_code&forecast_days=2&timezone=Europe%%2FWarsaw")


def pobierz_json(url):
    zapytanie = urllib.request.Request(url, headers={"User-Agent": "parapet/1.0"})
    with urllib.request.urlopen(zapytanie, timeout=10) as odp:
        return json.load(odp)


def _czas(tekst):
    return dt.datetime.fromisoformat(tekst.replace("Z", "+00:00")).astimezone(STREFA)


def czytaj_odjazdy(surowe):
    wynik = []
    for o in surowe["departures"]:
        kiedy = o.get("estimatedTime") or o.get("theoreticalTime")
        if not kiedy:
            continue
        na_zywo = o.get("status") == "REALTIME" and o.get("delayInSeconds") is not None
        wynik.append({"linia": str(o["routeShortName"]), "kiedy": _czas(kiedy),
                      "opoznienie": round(o["delayInSeconds"] / 60) if na_zywo else None})
    return {"z": _czas(surowe["lastUpdate"]), "odjazdy": sorted(wynik, key=lambda o: o["kiedy"])}


def rodzaj(kod):
    if kod in (95, 96, 99):
        return "burza"
    if kod in (71, 73, 75, 77, 85, 86):
        return "śnieg"
    if 51 <= kod <= 67 or 80 <= kod <= 82:
        return "deszcz"
    if kod in (45, 48):
        return "mgła"
    return "słonecznie" if kod <= 1 else "pochmurno"


def czytaj_pogode(surowe):
    c = surowe["current"]
    godziny = list(zip(surowe["hourly"]["time"], surowe["hourly"]["weather_code"]))
    return {"temp": round(c["temperature_2m"]), "kod": c["weather_code"], "godziny": godziny}


def opis_pogody(p, chwila):
    """Co jest teraz albo od której godziny dziś zacznie padać."""
    mokro = ("deszcz", "śnieg", "burza")
    obecnie = rodzaj(p["kod"])
    if obecnie not in mokro:
        t, dzis = chwila.strftime("%Y-%m-%dT%H:%M"), chwila.date().isoformat()
        for g, kod in p["godziny"]:
            if g > t and g.startswith(dzis) and kod is not None and rodzaj(kod) in mokro:
                return "%s od %s" % (rodzaj(kod), g[11:16])
    return obecnie


class Zrodla:
    def __init__(self, magazyn):
        self.magazyn = magazyn
        self.odjazdy = None      # {"stopId", "z", "odjazdy"}
        self.pogoda = None       # {"o", "temp", "kod", "godziny"}
        self.pokoj = None        # {"temp", "wilg"}, gdy pojawi się czujnik
        self._przystanki = None
        self._obudz = threading.Event()

    def start(self):
        threading.Thread(target=self._petla, args=(self.odswiez_odjazdy, 30), daemon=True).start()
        threading.Thread(target=self._petla, args=(self.odswiez_pogode, 900), daemon=True).start()

    def _petla(self, funkcja, co_ile):
        while True:
            udane = True
            try:
                funkcja()
            except Exception as e:  # awaria źródła nie może zatrzymać panelu
                udane = False
                print("%s %s: %r" % (teraz().strftime("%H:%M:%S"), funkcja.__name__, e), flush=True)
            czekaj = co_ile if udane else min(co_ile, 300)
            if funkcja == self.odswiez_odjazdy:
                self._obudz.wait(czekaj)
                self._obudz.clear()
            else:
                time.sleep(czekaj)

    def nowy_przystanek(self):
        self._obudz.set()

    def odswiez_odjazdy(self):
        stop = self.magazyn.dane["przystanek"]["stopId"]
        self.odjazdy = dict(czytaj_odjazdy(pobierz_json(ODJAZDY % stop)), stopId=stop)

    def odswiez_pogode(self):
        u = self.magazyn.dane["ustawienia"]
        self.pogoda = dict(czytaj_pogode(pobierz_json(POGODA % (u["lat"], u["lon"]))), o=teraz())

    def stan_odjazdow(self, chwila):
        """Zwraca (awaria, godzina ostatnich danych, odjazdy, na które da się jeszcze dojść)."""
        dojscie = dt.timedelta(minutes=self.magazyn.dane["ustawienia"]["dojscie_od"])
        p, d = self.magazyn.dane["przystanek"], self.odjazdy
        if d is None or d["stopId"] != p["stopId"]:
            return True, None, []
        lista = [o for o in d["odjazdy"] if (not p["linie"] or o["linia"] in p["linie"])
                 and o["kiedy"] - chwila >= dojscie]
        return chwila - d["z"] > dt.timedelta(minutes=4), d["z"], lista[:4]

    def szukaj_przystankow(self, tekst):
        if self._przystanki is None or time.time() - self._przystanki[0] > 86400:
            lista = pobierz_json(PRZYSTANKI)["stops"]
            self._przystanki = (time.time(), lista)
        t = tekst.casefold().strip()
        pasuje = []
        for s in self._przystanki[1]:
            nazwa = "%s %s" % (s.get("stopName") or s.get("stopDesc") or "", s.get("stopCode") or "")
            if t and t in nazwa.casefold():
                pasuje.append({"stopId": s["stopId"], "nazwa": nazwa.strip(), "typ": s.get("type") or ""})
        return sorted(pasuje, key=lambda s: s["nazwa"])[:30]
