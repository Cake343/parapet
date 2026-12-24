#!/usr/bin/env python3
"""Parapet: panel na stary tablet. Uruchom: python3 panel.py"""
import hashlib
import hmac
import os
import secrets
import shutil
import socket
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote, urlsplit

import edycja
import ekran
from dane import Magazyn, osoba, teraz
from zrodla import Zrodla

TU = os.path.dirname(os.path.abspath(__file__))
FONTY = {f for f in os.listdir(os.path.join(TU, "font")) if f.endswith(".woff")}


def wczytaj_token(sciezka):
    if os.environ.get("PANEL_TOKEN"):
        return os.environ["PANEL_TOKEN"]
    if not os.path.exists(sciezka):
        with os.fdopen(os.open(sciezka, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
            f.write(secrets.token_urlsafe(9) + "\n")
    with open(sciezka) as f:
        return f.read().strip()


def zrob_serwer(adres, magazyn, zrodla, token):
    ciastko = hashlib.sha256(b"panel:" + token.encode()).hexdigest()

    class Obsluga(BaseHTTPRequestHandler):
        timeout = 20

        def log_message(self, *a):
            pass  # adres może zawierać token, więc nic nie trafia do logu

        def wyslij(self, tresc, kod=200, typ="text/html; charset=utf-8", **naglowki):
            b = tresc if isinstance(tresc, bytes) else tresc.encode("utf-8")
            self.send_response(kod)
            self.send_header("Content-Type", typ)
            self.send_header("Content-Length", str(len(b)))
            naglowki.setdefault("Cache_Control", "no-store")
            for k, v in naglowki.items():
                self.send_header(k.replace("_", "-"), v)
            self.end_headers()
            self.wfile.write(b)

        def przejdz(self, dokad, **naglowki):
            self.wyslij("", 303, Location=dokad, **naglowki)

        def wpuszczony(self):
            for c in self.headers.get("Cookie", "").split(";"):
                k, _, v = c.strip().partition("=")
                if k == "panel" and hmac.compare_digest(v.encode(), ciastko.encode()):
                    return True
            return False

        def wejdz(self, podany):
            if hmac.compare_digest(podany.strip().encode(), token.encode()):
                self.przejdz("/edit", Set_Cookie="panel=%s; Path=/edit; Max-Age=31536000; HttpOnly; SameSite=Strict" % ciastko)
            else:
                time.sleep(1)
                self.wyslij(edycja.wejscie(magazyn.dane, "Ten token nie pasuje."), 403)

        def do_GET(self):
            u = urlsplit(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            dane, chwila, s = magazyn.dane, teraz(), u.path.rstrip("/")
            if s == "":
                return self.przejdz("/tablet")
            if s == "/tablet" or s.startswith("/tablet/plan/"):
                oid = unquote(s[13:]) if s != "/tablet" else None
                if oid is not None and not osoba(dane, oid):
                    return self.wyslij("Nie ma takiej osoby", 404)
                pelny = q.get("pelny") == "1"
                tresc = ekran.plan(dane, oid, chwila) if oid else ekran.tablet(dane, zrodla, chwila, pelny)
                if q.get("czesc") != "1":
                    tresc = ekran.strona(tresc, quote(s) + ("?pelny=1" if pelny else ""), 60 if oid or pelny else 0)
                return self.wyslij(tresc, X_Czas=chwila.strftime("%H:%M:%S"))
            if s.startswith("/font/") and s[6:] in FONTY:
                with open(os.path.join(TU, "font", s[6:]), "rb") as f:
                    return self.wyslij(f.read(), typ="font/woff", Cache_Control="max-age=31536000")
            if s == "/logo.png":
                with open(os.path.join(TU, "logo.png"), "rb") as f:
                    return self.wyslij(f.read(), typ="image/png", Cache_Control="max-age=86400")
            if s == "/edit" or s.startswith("/edit/"):
                if "token" in q:
                    return self.wejdz(q["token"])
                if not self.wpuszczony():
                    return self.wyslij(edycja.wejscie(dane), 401)
                if s == "/edit":
                    return self.wyslij(edycja.glowna(dane, chwila, "Zapisane." if q.get("ok") else ""))
                if s.startswith("/edit/zajecia/"):
                    strona = edycja.strona_zajec(dane, unquote(s[14:]))
                    if strona:
                        return self.wyslij(strona)
                if s == "/edit/przystanek":
                    try:
                        lista = zrodla.szukaj_przystankow(q.get("q", ""))
                    except Exception as e:
                        print("lista przystanków: %r" % e, flush=True)
                        return self.wyslij(edycja.glowna(dane, chwila, "Lista przystanków ZTM nie odpowiada. Spróbuj później."), 502)
                    return self.wyslij(edycja.strona_przystankow(dane, q.get("q", ""), lista))
            self.wyslij("Nie ma takiej strony", 404, "text/plain; charset=utf-8")

        def do_POST(self):
            try:
                ile = int(self.headers.get("Content-Length", ""))
            except ValueError:
                ile = -1
            if not 0 <= ile <= 20000:
                self.close_connection = True
                return self.wyslij("Za duży formularz", 413)
            f = {k: v[0] for k, v in parse_qs(self.rfile.read(ile).decode("utf-8", "replace"), keep_blank_values=True).items()}
            # Formularz musi pochodzić z tego samego adresu, a nie z obcej strony.
            skad = self.headers.get("Origin")
            if skad and skad != "null" and urlsplit(skad).netloc != self.headers.get("Host"):
                return self.wyslij("Obcy formularz", 403)
            if self.path == "/tablet/kolej":
                magazyn.zmien(edycja.nastepny)
                return self.przejdz("/tablet")
            if self.path == "/edit/wejdz":
                return self.wejdz(f.get("token", ""))
            if not self.path.startswith("/edit/"):
                return self.wyslij("Nie ma takiej strony", 404)
            if not self.wpuszczony():
                return self.wyslij(edycja.wejscie(magazyn.dane), 401)
            akcja = edycja.AKCJE.get(self.path[6:])
            if not akcja:
                return self.wyslij("Nie ma takiej strony", 404)
            try:
                magazyn.zmien(lambda d: akcja(d, f, zrodla))
            except edycja.Blad as e:
                return self.wyslij(edycja.glowna(magazyn.dane, teraz(), "Nie zapisałem. " + str(e)), 400)
            if akcja is edycja.przystanek:
                zrodla.nowy_przystanek()
            self.przejdz("/edit?ok=1")

    serwer = ThreadingHTTPServer(adres, Obsluga)
    serwer.daemon_threads = True
    return serwer


def adres_w_sieci():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))  # nic nie wysyła, tylko wybiera kartę sieciową
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def main():
    port = int(os.environ.get("PANEL_PORT", "8080"))
    plik = os.environ.get("PANEL_DANE", os.path.join(TU, "dane.json"))
    if not os.path.exists(plik):
        shutil.copyfile(os.path.join(TU, "dane.przyklad.json"), plik)
    magazyn = Magazyn(plik)
    token = wczytaj_token(os.path.join(os.path.dirname(os.path.abspath(plik)), "token.txt"))
    zrodla = Zrodla(magazyn)
    serwer = zrob_serwer(("0.0.0.0", port), magazyn, zrodla, token)
    zrodla.start()
    a = "http://%s:%d" % (os.environ.get("PANEL_ADRES") or adres_w_sieci(), port)
    # token tylko w terminalu: w usłudze to wyjście trafia do logu systemowego
    jaki = token if sys.stdout.isatty() else "nie wypisuję poza terminalem, zajrzyj do token.txt albo PANEL_TOKEN"
    print("Tablet:  %s/tablet\nTelefon: %s/edit\nToken:   %s\nZatrzymanie: Ctrl+C" % (a, a, jaki), flush=True)
    try:
        serwer.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
