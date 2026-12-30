"""Dane panelu: plik JSON i pytania o plan zajęć."""
import datetime as dt
import json
import os
import shutil
import threading
from zoneinfo import ZoneInfo

STREFA = ZoneInfo("Europe/Warsaw")
blokada = threading.RLock()


def teraz():
    return dt.datetime.now(STREFA)


class Magazyn:
    """Czyta i zapisuje dane.json. Poprzednia wersja zostaje w dane.json.bak."""

    def __init__(self, sciezka):
        self.sciezka = sciezka
        with open(sciezka, encoding="utf-8") as f:
            self.dane = json.load(f)

    def zmien(self, funkcja):
        """Wykonuje zmianę na kopii i zapisuje ją w całości albo wcale."""
        with blokada:
            nowe = json.loads(json.dumps(self.dane))
            funkcja(nowe)
            tmp = self.sciezka + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(nowe, f, ensure_ascii=False, indent=2)
                f.write("\n")
                f.flush()
                os.fsync(f.fileno())
            shutil.copyfile(self.sciezka, self.sciezka + ".bak")
            os.replace(tmp, self.sciezka)
            self.dane = nowe


def osoba(dane, oid):
    return next((o for o in dane["osoby"] if o["id"] == oid), None)


def _odbywa_sie(z, dzien):
    x = dzien.isoformat()
    if z["dzien"] != dzien.isoweekday():
        return False
    if z["od_daty"] and x < z["od_daty"] or z["do_daty"] and x > z["do_daty"]:
        return False
    if z["co_ile_tygodni"] > 1 and z["od_daty"]:
        start = dt.date.fromisoformat(z["od_daty"])
        poniedzialki = (dzien - dt.timedelta(dzien.weekday())) - (start - dt.timedelta(start.weekday()))
        return poniedzialki.days // 7 % z["co_ile_tygodni"] == 0
    return True


def zajecia(dane, oid, dzien, z_odwolanymi=False):
    """Zajęcia jednej osoby w danym dniu, od najwcześniejszych."""
    x = dzien.isoformat()
    wynik = []
    if not any(w["od"] <= x <= w["do"] for w in dane["wolne"]):
        odwolane = {o["zajecia"] for o in dane["odwolane"] if o["data"] == x}
        for z in osoba(dane, oid)["plan"]:
            if _odbywa_sie(z, dzien) and (z_odwolanymi or z["id"] not in odwolane):
                wynik.append(dict(z, odwolane=z["id"] in odwolane))
    for j in dane["jednorazowe"]:
        if j["osoba"] == oid and j["data"] == x:
            wynik.append(dict(j, typ="", niepewne=False, odwolane=False, jednorazowe=True))
    return sorted(wynik, key=lambda z: (z["od"], z["do"]))


def w_nocy(dane, chwila):
    u, t = dane["ustawienia"], chwila.strftime("%H:%M")
    if not u["noc_wlaczona"]:
        return False
    if u["noc_od"] > u["noc_do"]:
        return t >= u["noc_od"] or t < u["noc_do"]
    return u["noc_od"] <= t < u["noc_do"]


def ostrzezenie(dane, chwila):
    """Kto ma na rano. Wieczorem patrzy na jutro, a po północy na dziś."""
    u, t = dane["ustawienia"], chwila.strftime("%H:%M")
    if t >= u["ostrzegaj_od"]:
        dzien, kiedy = chwila.date() + dt.timedelta(1), "jutro"
    elif t < u["noc_do"]:
        dzien, kiedy = chwila.date(), "dziś"
    else:
        return None
    ranne = []
    for o in dane["osoby"]:
        plan = zajecia(dane, o["id"], dzien)
        if plan and plan[0]["od"] < u["zolte_przed"]:
            # Pewne zajęcia o tej samej godzinie są ważniejsze niż niepewne.
            pewne = any(z["od"] == plan[0]["od"] and not z["niepewne"] for z in plan)
            ranne.append({"id": o["id"], "od": plan[0]["od"], "kto": o["nazwa"], "kiedy": kiedy, "niepewne": not pewne})
    if not ranne:
        return None
    ranne.sort(key=lambda r: r["od"])
    return dict(ranne[0], alarm=ranne[0]["od"] <= u["czerwone_do"])


def najblizsze(dane, oid, chwila):
    """Najbliższy dzień z zajęciami: (dzień, zajęcia). Trwające znikają kwadrans po rozpoczęciu."""
    prog = (chwila - dt.timedelta(minutes=15)).strftime("%H:%M") if chwila.strftime("%H:%M") >= "00:15" else "00:00"
    for i in range(15):
        dzien = chwila.date() + dt.timedelta(i)
        lista = [z for z in zajecia(dane, oid, dzien) if i or z["od"] >= prog]
        if lista:
            return dzien, lista
    return None, []


def wolne_do(dane, oid, chwila):
    """Ostatni wolny dzień, gdy przed następnymi zajęciami jest przerwa. None, gdy zajęcia są dziś lub jutro."""
    dzis = chwila.date()
    dzien, lista = najblizsze(dane, oid, chwila)
    if lista and dzien <= dzis + dt.timedelta(1):
        return None
    ostatni = dzien - dt.timedelta(1) if lista else dzis + dt.timedelta(14)
    przerwy = [w["do"] for w in dane["wolne"] if w["od"] <= ostatni.isoformat() and w["do"] >= dzis.isoformat()]
    if not przerwy:
        return None
    return ostatni if lista else dt.date.fromisoformat(max(przerwy))
