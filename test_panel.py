"""Testy: python3 -m unittest"""
import datetime as dt
import http.client
import json
import os
import re
import shutil
import tempfile
import threading
import unittest
from unittest import mock
from urllib.parse import urlencode

import ekran
import panel
import zrodla as zr
from dane import STREFA, Magazyn, ostrzezenie, w_nocy, wolne_do, zajecia
from kolory import odcien, zestaw

TU = os.path.dirname(os.path.abspath(__file__))


def o(*a):
    return dt.datetime(*a, tzinfo=STREFA)


def z(**k):
    return dict(dict(id="t1", dzien=5, od="08:15", do="10:00", typ="W", przedmiot="Test", sala="1", od_daty=None, do_daty=None,
                     co_ile_tygodni=1, niepewne=False, uwaga=None), **k)


def baza(plan=(), drugi=()):
    return {"wersja": 3, "osoby": [{"id": "a", "nazwa": "Ala", "przykladowy": False, "plan": list(plan)},
                                   {"id": "b", "nazwa": "Bo", "przykladowy": False, "plan": list(drugi)}],
            "odwolane": [], "jednorazowe": [], "wolne": [], "notatka": {"tekst": "", "zmieniono": None},
            "przystanek": {"stopId": 1001, "nazwa": "Przystanek 01", "linie": ["10", "11"]}, "kolej": {"nazwa": "Śmieci", "teraz": "a"},
            "ustawienia": dict(ciemny_od="20:00", noc_od="23:00", noc_do="06:00", ostrzegaj_od="20:00", zolte_przed="10:00", czerwone_do="08:15",
                               wietrz_od=60, lat=54.35, lon=18.65, tryb="auto", odcien=200, noc_wlaczona=True, dojscie_od=5, dojscie_do=7)}


def odjazd(linia, kiedy, opoznienie=0, status="REALTIME"):
    return {"routeShortName": linia, "estimatedTime": kiedy.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "delayInSeconds": opoznienie, "status": status}


def surowe(chwila, *lista):
    return {"lastUpdate": chwila.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "departures": list(lista)}


class Tmp:
    def __init__(self, dane):
        self.kat = tempfile.mkdtemp()
        self.plik = os.path.join(self.kat, "dane.json")
        with open(self.plik, "w") as f:
            json.dump(dane, f)
        self.magazyn = Magazyn(self.plik)
        self.zrodla = zr.Zrodla(self.magazyn)

    def zamknij(self):
        shutil.rmtree(self.kat)


class Plan(unittest.TestCase):
    PT = dt.date(2026, 11, 27)

    def ile(self, d, dzien=PT):
        return [x["id"] for x in zajecia(d, "a", dzien)]

    def test_daty_graniczne(self):
        self.assertEqual(self.ile(baza([z(od_daty="2026-11-27")])), ["t1"])
        self.assertEqual(self.ile(baza([z(od_daty="2026-11-28")])), [])
        self.assertEqual(self.ile(baza([z(do_daty="2026-11-27")])), ["t1"])
        self.assertEqual(self.ile(baza([z(do_daty="2026-11-26")])), [])

    def test_co_dwa_tygodnie(self):
        d = baza([z(co_ile_tygodni=2, od_daty="2026-11-11")])  # środa, liczy się tydzień
        self.assertEqual([bool(self.ile(d, dt.date(2026, 11, n))) for n in (13, 20, 27)], [True, False, True])

    def test_odwolane_wolne_jednorazowe(self):
        d = baza([z()])
        d["odwolane"] = [{"zajecia": "t1", "data": "2026-11-27"}]
        self.assertEqual(self.ile(d), [])
        self.assertEqual(self.ile(d, dt.date(2026, 12, 4)), ["t1"])
        d = baza([z()])
        d["wolne"] = [{"od": "2026-11-27", "do": "2026-11-27"}]
        d["jednorazowe"] = [dict(id="j", osoba="a", data="2026-11-27", od="12:00", do="13:00", przedmiot="X", sala="")]
        self.assertEqual(self.ile(d), ["j"])

    def test_dane_przykladowe(self):
        d = Magazyn(os.path.join(TU, "dane.przyklad.json")).dane
        t = Tmp(d)
        self.addCleanup(t.zamknij)
        for os_ in d["osoby"]:
            self.assertIn(os_["nazwa"], ekran.plan(d, os_["id"], o(2026, 11, 26, 12, 0)))
        self.assertIn("Ola, jutro", ekran.tablet(d, t.zrodla, o(2026, 11, 26, 21, 40)))

    def test_ostrzezenie(self):
        d = baza([z()], [z(od="09:15")])
        self.assertIsNone(ostrzezenie(d, o(2026, 11, 26, 19, 59)))
        w = ostrzezenie(d, o(2026, 11, 26, 20, 0))
        self.assertEqual((w["kto"], w["kiedy"], w["alarm"]), ("Ala", "jutro", True))
        self.assertEqual(ostrzezenie(d, o(2026, 11, 27, 0, 30))["kiedy"], "dziś")
        self.assertIsNone(ostrzezenie(d, o(2026, 11, 27, 6, 0)))
        self.assertFalse(ostrzezenie(baza([z(od="08:16")]), o(2026, 11, 26, 20, 0))["alarm"])
        self.assertIsNone(ostrzezenie(baza([z(od="10:00")]), o(2026, 11, 26, 20, 0)))

    def test_tekst_ostrzezenia(self):
        t = Tmp(baza([z()]))
        self.addCleanup(t.zamknij)
        tekst = lambda: re.sub(r"(<[^>]+>)+", " ", ekran.tablet(t.magazyn.dane, t.zrodla, o(2026, 11, 26, 21, 40)))
        self.assertIn("Ala, jutro 08:15", tekst())
        t.magazyn.dane["osoby"][1]["plan"] = [z(id="t2", od="09:15")]
        self.assertIn("Bo: jutro 09:15 Test", tekst())
        t.magazyn.dane["osoby"][0]["plan"][0]["niepewne"] = True
        self.assertIn("Ala, jutro? 08:15", tekst())

    def test_wolne_do(self):
        d = baza([z(dzien=1, od="09:15")])
        ile = lambda *a: wolne_do(d, "a", o(*a))
        self.assertIsNone(ile(2026, 12, 30, 12, 0))  # zwykły tydzień bez przerwy
        d["wolne"] = [{"od": "2026-12-23", "do": "2027-01-01"}]
        self.assertEqual(ile(2026, 12, 19, 12, 0), None)  # w poniedziałek są jeszcze zajęcia
        self.assertEqual(ile(2026, 12, 21, 12, 0), dt.date(2027, 1, 3))  # weekend przed zajęciami też jest wolny
        self.assertEqual(ile(2026, 12, 30, 12, 0), dt.date(2027, 1, 3))
        self.assertIsNone(ile(2027, 1, 3, 12, 0))  # zajęcia są jutro
        d["wolne"][0]["do"] = "2027-02-28"
        self.assertEqual(ile(2026, 12, 30, 12, 0), dt.date(2027, 2, 28))

    def test_wolne_na_ekranie(self):
        t = Tmp(baza([z(dzien=1, od="09:15")], [z(id="t2", dzien=1, od="11:15")]))
        self.addCleanup(t.zamknij)
        t.magazyn.dane["wolne"] = [{"od": "2026-12-23", "do": "2027-01-03"}]
        for godzina in (4, 12, 21):
            tekst = re.sub(r"(<[^>]+>)+", " ", ekran.glowny(t.magazyn.dane, t.zrodla, o(2026, 12, 30, godzina, 19)))
            self.assertIn("Wolne do 3 stycznia", tekst)
            self.assertIn("Bo: wolne", tekst)
            self.assertNotIn(":15", tekst)

    def test_noc(self):
        d = baza()
        self.assertEqual([w_nocy(d, o(2026, 1, 5, h, m)) for h, m in ((22, 59), (23, 0), (5, 59), (6, 0))], [False, True, True, False])
        jasny = ekran.noc(d, mock.Mock(pokoj=None), o(2026, 1, 5, 23, 30))
        d["ustawienia"]["noc_przygaszona"] = True
        self.assertNotEqual(jasny, ekran.noc(d, mock.Mock(pokoj=None), o(2026, 1, 5, 23, 30)))
        d["ustawienia"]["noc_wlaczona"] = False
        self.assertFalse(w_nocy(d, o(2026, 1, 5, 23, 30)))


class Odjazdy(unittest.TestCase):
    T = o(2026, 11, 26, 12, 0)

    def setUp(self):
        self.t = Tmp(baza())
        self.addCleanup(self.t.zamknij)

    def ustaw(self, chwila, *lista):
        self.t.zrodla.odjazdy = dict(zr.czytaj_odjazdy(surowe(chwila, *lista)), stopId=1001)

    def ekran(self, chwila=T):
        return re.sub(r"<[^>]+>", " ", ekran.tablet(self.t.magazyn.dane, self.t.zrodla, chwila))

    def test_za_pozno_i_wychodz(self):
        m = lambda n, s=0: self.T + dt.timedelta(minutes=n, seconds=s)
        self.ustaw(self.T, odjazd("10", m(4, 59)), odjazd("11", m(5)), odjazd("10", m(7, 59), 360), odjazd("11", m(8), 180), odjazd("12", m(9)))
        _, _, lista = self.t.zrodla.stan_odjazdow(self.T)
        self.assertEqual([(x["linia"], x["opoznienie"]) for x in lista], [("11", 0), ("10", 6), ("11", 3)])
        t = self.ekran()
        self.assertEqual(t.count("wychodź"), 1)
        self.assertIn("+3 min", t)

    def test_pasek_rosnie_tylko_przy_wyjsciu(self):
        for minuty, rosnie in ((4, False), (5, True), (7, True), (8, False)):
            self.ustaw(self.T, odjazd("10", self.T + dt.timedelta(minutes=minuty)))
            self.assertEqual("wychodź" in self.ekran(), rosnie, minuty)

    def test_nastepne_zajecia(self):
        self.t.magazyn.dane["osoby"][0]["plan"] = [z(dzien=4, od="12:35", do="14:00", przedmiot="Algebra"), z(id="t2", dzien=4, od="14:15", do="16:00", przedmiot="Fizyka")]
        self.assertRegex(self.ekran(), r"Ala, za 35 min\s+12:35\s+1\s+Algebra")
        self.assertIn("Potem 14:15 Fizyka", self.ekran())
        self.assertIn("Ala, od 15 min", self.ekran(self.T + dt.timedelta(minutes=50)))
        self.assertIn("Ala, za 84 min", self.ekran(self.T + dt.timedelta(minutes=51)))
        self.assertIn("Ala, 3 grudnia", self.ekran(self.T + dt.timedelta(hours=5)))

    def test_awaria(self):
        self.assertIn("Brak ZTM", self.ekran())
        self.ustaw(self.T - dt.timedelta(minutes=5), odjazd("10", self.T + dt.timedelta(minutes=9)))
        t = self.ekran()
        self.assertIn("Brak ZTM od 11:55", t)
        self.assertIn("12:09", t)

    def test_brak_kursow_to_nie_awaria(self):
        self.ustaw(self.T)
        t = self.ekran()
        self.assertIn("Brak odjazdów", t)
        self.assertNotIn("Brak ZTM", t)

    def test_rozklad_bez_gps(self):
        self.ustaw(self.T, odjazd("10", self.T + dt.timedelta(minutes=20), None, "SCHEDULED"))
        self.assertIn("planowo", self.ekran())

    def test_pogoda(self):
        g = ["2026-11-26T%02d:00" % h for h in range(24)]
        p = zr.czytaj_pogode({"current": {"temperature_2m": -0.4, "weather_code": 3}, "hourly": {"time": g, "weather_code": [3] * 15 + [61] * 9}})
        self.assertEqual((p["temp"], zr.opis_pogody(p, self.T)), (0, "deszcz od 15:00"))
        self.t.zrodla.pogoda = dict(p, o=self.T - dt.timedelta(hours=2))
        self.assertIn("brak danych  od 10:00", self.ekran())

    def test_pokoj(self):
        self.assertRegex(self.ekran(), r"w pokoju\s+brak")
        self.t.zrodla.pokoj = {"temp": 22.4, "wilg": 59}
        self.assertNotIn("Wywietrz", self.ekran())
        self.t.zrodla.pokoj = {"temp": 22.4, "wilg": 60}
        self.assertIn("Wywietrz", self.ekran())


class Kolory(unittest.TestCase):
    PARY = [("tusz", "tlo"), ("tusz", "wiersz"), ("tusz", "zakladka"), ("na_glownym", "glowny"), ("na_pogodzie", "pogoda"),
            ("na_pokoju", "pokoj"), ("spozniony", "wiersz"), ("na_linii", "linia"), ("na_pierwszym", "pierwszy")]

    def test_kontrast_kazdego_odcienia(self):
        def jasnosc(c):
            v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            v = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v]
            return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
        for h in range(0, 360, 5):
            for ciemny in (False, True):
                k = zestaw(h, ciemny)
                for a, b in self.PARY:
                    x, y = sorted((jasnosc(k[a]), jasnosc(k[b])))
                    self.assertGreaterEqual((y + .05) / (x + .05), 4.5, (h, ciemny, a, b))

    def test_odcien(self):
        self.assertIsNone(odcien("#808080"))
        self.assertAlmostEqual(odcien(zestaw(255, False)["glowny"]), 255, delta=3)


class Strona(unittest.TestCase):
    def setUp(self):
        self.t = Tmp(baza([z()]))
        self.serwer = panel.zrob_serwer(("127.0.0.1", 0), self.t.magazyn, self.t.zrodla, "tajny")
        threading.Thread(target=self.serwer.serve_forever, daemon=True).start()
        self.addCleanup(self.t.zamknij)
        self.addCleanup(self.serwer.server_close)
        self.addCleanup(self.serwer.shutdown)
        self.ciastko = self.pytaj("POST", "/edit/wejdz", {"token": "tajny"})[1]["Set-Cookie"].split(";")[0]

    def pytaj(self, metoda, adres, dane=None, **nagl):
        c = http.client.HTTPConnection("127.0.0.1", self.serwer.server_port, timeout=10)
        if dane is not None:
            nagl["Content-Type"] = "application/x-www-form-urlencoded"
        c.request(metoda, adres, urlencode(dane) if dane is not None else None, nagl)
        r = c.getresponse()
        wynik = r.status, r.headers, r.read().decode("utf-8", "replace")
        c.close()
        return wynik

    def zapisz(self, akcja, **dane):
        return self.pytaj("POST", "/edit/" + akcja, dane, Cookie=self.ciastko)

    def test_token(self):
        for a in ("/edit", "/edit/zajecia/t1", "/edit/przystanek?q=a"):
            self.assertEqual(self.pytaj("GET", a)[0], 401)
        self.assertEqual(self.pytaj("POST", "/edit/notatka", {"tekst": "x"})[0], 401)
        with mock.patch("panel.time.sleep"):
            self.assertEqual(self.pytaj("POST", "/edit/wejdz", {"token": "zły"})[0], 403)
        self.assertEqual(self.pytaj("GET", "/edit?token=tajny")[0], 303)
        self.assertEqual(self.pytaj("GET", "/edit", Cookie=self.ciastko)[0], 200)
        self.assertEqual(self.pytaj("POST", "/edit/notatka", {"tekst": "x"}, Cookie=self.ciastko, Origin="http://obcy.pl")[0], 403)
        self.assertEqual(self.t.magazyn.dane["notatka"]["tekst"], "")

    def test_notatka_na_tablecie_i_w_pliku(self):
        self.assertEqual(self.zapisz("notatka", tekst="<b>pranie</b> ąę")[0], 303)
        with mock.patch("panel.teraz", return_value=o(2026, 11, 26, 12, 0)):
            self.assertIn("&lt;b&gt;pranie&lt;/b&gt; ąę", self.pytaj("GET", "/tablet?czesc=1")[2])
        self.assertEqual(Magazyn(self.t.plik).dane["notatka"]["tekst"], "<b>pranie</b> ąę")

    def test_bledy_nic_nie_psuja(self):
        przed = json.dumps(self.t.magazyn.dane)
        dobre = dict(osoba="a", dzien="1", od="10:00", do="12:00", przedmiot="X", sala="", typ="")
        for zle in (dict(do="09:00"), dict(od="25:00"), dict(przedmiot=" "), dict(dzien="8"), dict(osoba="q"), dict(od_daty="2026-13-01"),
                    dict(od_daty="2026-12-02", do_daty="2026-12-01"), dict(co_2="1"), dict(id="nie-ma")):
            kod, _, t = self.zapisz("zapisz_zajecia", **dict(dobre, **zle))
            self.assertEqual(kod, 400, zle)
            self.assertIn("Nie zapisałem", t)
        self.assertEqual(self.zapisz("wyglad", tryb="auto", odcien="wlasny", kolor="#777777")[0], 400)
        self.assertEqual(self.zapisz("dojazd", linie="10", dojscie_od="8", dojscie_do="7")[0], 400)
        self.assertEqual(json.dumps(self.t.magazyn.dane), przed)

    def test_wszystkie_formularze(self):
        d = lambda: self.t.magazyn.dane
        self.zapisz("zapisz_zajecia", osoba="b", dzien="1", od="10:00", do="12:00", przedmiot="Nowe", co_2="1", od_daty="2026-12-01")
        nowe = d()["osoby"][1]["plan"][0]
        self.assertEqual((nowe["przedmiot"], nowe["co_ile_tygodni"]), ("Nowe", 2))
        self.zapisz("zapisz_zajecia", id="t1", osoba="a", dzien="2", od="09:15", do="12:00", przedmiot="Zmienione")
        self.assertEqual(d()["osoby"][0]["plan"][0]["dzien"], 2)
        self.zapisz("odwolaj", zajecia="t1", data="2026-12-01")
        self.assertEqual(len(d()["odwolane"]), 1)
        self.zapisz("odwolaj", zajecia="t1", data="2026-12-01")
        self.assertEqual(d()["odwolane"], [])
        self.zapisz("jednorazowe", osoba="a", data="2026-12-01", od="10:00", do="11:00", przedmiot="J")
        self.zapisz("usun_jednorazowe", id=d()["jednorazowe"][0]["id"])
        self.assertEqual(d()["jednorazowe"], [])
        self.zapisz("wolne", od="2026-12-23", do="2027-01-06")
        self.assertEqual(self.pytaj("GET", "/edit", Cookie=self.ciastko)[0], 200)
        self.zapisz("usun_wolne", od="2026-12-23", do="2027-01-06")
        self.assertEqual(d()["wolne"], [])
        self.zapisz("usun_zajecia", id="t1")
        self.assertEqual(d()["osoby"][0]["plan"], [])
        self.zapisz("osoba_zmien", osoba="b", nazwa="Nowe imię")
        self.zapisz("kolej", nazwa="Pranie", osoba="b")
        self.zapisz("dojazd", linie="12 n3", dojscie_od="3", dojscie_do="9")
        self.zapisz("przystanek", stopId="2002", nazwa="Testowa 01")
        self.assertEqual(d()["przystanek"], {"stopId": 2002, "nazwa": "Testowa 01", "linie": ["12", "N3"]})
        self.zapisz("wyglad", tryb="ciemny", odcien="wlasny", kolor="#0055ff")
        self.assertEqual(d()["ustawienia"]["tryb"], "ciemny")
        g = dict(ciemny_od="19:00", noc_od="22:00", noc_do="07:00", ostrzegaj_od="18:00", zolte_przed="11:00", czerwone_do="09:00", wietrz_od="65")
        self.assertEqual(self.zapisz("godziny", **g)[0], 303)
        self.assertFalse(d()["ustawienia"]["noc_wlaczona"])

    def test_kolej_z_tabletu(self):
        self.pytaj("POST", "/tablet/kolej", {})
        self.assertEqual(self.t.magazyn.dane["kolej"]["teraz"], "b")
        self.pytaj("POST", "/tablet/kolej", {})
        self.assertEqual(self.t.magazyn.dane["kolej"]["teraz"], "a")

    def test_adresy(self):
        for a, kod in (("/", 303), ("/tablet", 200), ("/tablet/plan/a", 200), ("/tablet/plan/x", 404), ("/font/../panel.py", 404),
                       ("/token.txt", 404), ("/logo.png", 200), ("/dane.json", 404), ("/font/google-sans-flex-latin-900-normal.woff", 200)):
            self.assertEqual(self.pytaj("GET", a)[0], kod, a)

    def test_lista_przystankow(self):
        lista = {"stops": [{"stopId": 2002, "stopName": "Testowa", "stopCode": "01", "type": "TRAM"}]}
        with mock.patch("zrodla.pobierz_json", return_value=lista):
            self.assertIn("Testowa 01", self.pytaj("GET", "/edit/przystanek?q=test", Cookie=self.ciastko)[2])
        self.t.zrodla._przystanki = None
        with mock.patch("zrodla.pobierz_json", side_effect=OSError):
            self.assertEqual(self.pytaj("GET", "/edit/przystanek?q=test", Cookie=self.ciastko)[0], 502)


if __name__ == "__main__":
    unittest.main()
