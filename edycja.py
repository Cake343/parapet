"""Strona /edit na telefon: formularze i sprawdzanie tego, co przyszło."""
import datetime as dt
import re
import uuid
from html import escape as e

from dane import osoba, zajecia
from ekran import DNI, MIESIACE
from kolory import PALETY, odcien, zestaw


class Blad(Exception):
    """Komunikat dla człowieka: co jest nie tak w formularzu."""


# --- odczyt pól ---

def tekst(f, pole, nazwa, limit, wymagane=True):
    t = " ".join(f.get(pole, "").split())
    if wymagane and not t:
        raise Blad("Uzupełnij pole „%s”." % nazwa)
    if len(t) > limit:
        raise Blad("Pole „%s” może mieć najwyżej %d znaków." % (nazwa, limit))
    return t


def godzina(f, pole, nazwa):
    t = f.get(pole, "").strip()[:5]
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t):
        raise Blad("Podaj godzinę w polu „%s”, np. 08:15." % nazwa)
    return t


def data(f, pole, nazwa, wymagane=True):
    t = f.get(pole, "").strip()
    if not t and not wymagane:
        return None
    try:
        return dt.date.fromisoformat(t).isoformat()
    except ValueError:
        raise Blad("Podaj datę w polu „%s”." % nazwa) from None


def liczba(f, pole, nazwa, od, do):
    t = f.get(pole, "").strip()
    if not re.fullmatch(r"\d{1,6}", t) or not od <= int(t) <= do:
        raise Blad("Pole „%s” to liczba od %d do %d." % (nazwa, od, do))
    return int(t)


def _osoba(dane, f):
    if not osoba(dane, f.get("osoba", "")):
        raise Blad("Wybierz osobę.")
    return f["osoba"]


def _godziny(f):
    od, do = godzina(f, "od", "Od"), godzina(f, "do", "Do")
    if od >= do:
        raise Blad("Zajęcia muszą się kończyć później, niż się zaczynają.")
    return od, do


# --- zmiany: każda dostaje dane, formularz i źródła ---

def notatka(dane, f, _):
    dane["notatka"] = {"tekst": tekst(f, "tekst", "Notatka", 60, False), "zmieniono": dt.datetime.now().isoformat(timespec="minutes")}


def odwolaj(dane, f, _):
    zid, d = f.get("zajecia", ""), data(f, "data", "Data")
    if not any(z["id"] == zid for o in dane["osoby"] for z in o["plan"]):
        raise Blad("Tych zajęć nie ma już w planie.")
    byly = [o for o in dane["odwolane"] if (o["zajecia"], o["data"]) != (zid, d)]
    dane["odwolane"] = byly if len(byly) < len(dane["odwolane"]) else byly + [{"zajecia": zid, "data": d}]


def jednorazowe(dane, f, _):
    od, do = _godziny(f)
    dane["jednorazowe"].append({"id": "j" + uuid.uuid4().hex[:8], "osoba": _osoba(dane, f), "data": data(f, "data", "Data"), "od": od, "do": do,
                                "przedmiot": tekst(f, "przedmiot", "Przedmiot", 60), "sala": tekst(f, "sala", "Sala", 20, False)})


def usun_jednorazowe(dane, f, _):
    dane["jednorazowe"] = [j for j in dane["jednorazowe"] if j["id"] != f.get("id")]


def zapisz_zajecia(dane, f, _):
    """Dodaje zajęcia albo poprawia istniejące, gdy formularz ma ich id."""
    od, do = _godziny(f)
    od_daty, do_daty = data(f, "od_daty", "Pierwszy dzień", False), data(f, "do_daty", "Ostatni dzień", False)
    if od_daty and do_daty and od_daty > do_daty:
        raise Blad("Ostatni dzień jest wcześniej niż pierwszy.")
    co = 2 if f.get("co_2") else 1
    niepewne = bool(f.get("niepewne"))
    if co == 2 and not od_daty and not niepewne:
        raise Blad("Przy zajęciach co 2 tygodnie podaj pierwszy dzień.")
    nowe = {"id": f.get("id") or "z" + uuid.uuid4().hex[:8], "dzien": liczba(f, "dzien", "Dzień", 1, 7), "od": od, "do": do,
            "typ": tekst(f, "typ", "Typ", 4, False), "przedmiot": tekst(f, "przedmiot", "Przedmiot", 60),
            "sala": tekst(f, "sala", "Sala", 20, False), "od_daty": od_daty, "do_daty": do_daty, "co_ile_tygodni": co,
            "niepewne": niepewne, "uwaga": tekst(f, "uwaga", "Uwaga", 80, False) or None}
    plan = osoba(dane, _osoba(dane, f))["plan"]
    if not f.get("id"):
        plan.append(nowe)
        return
    for i, z in enumerate(plan):
        if z["id"] == nowe["id"]:
            plan[i] = nowe
            return
    raise Blad("Tych zajęć nie ma już w planie.")


def usun_zajecia(dane, f, _):
    for o in dane["osoby"]:
        o["plan"] = [z for z in o["plan"] if z["id"] != f.get("id")]
    dane["odwolane"] = [o for o in dane["odwolane"] if o["zajecia"] != f.get("id")]


def osoba_zmien(dane, f, _):
    o = osoba(dane, _osoba(dane, f))
    o["nazwa"] = tekst(f, "nazwa", "Imię", 16)
    o["przykladowy"] = bool(f.get("przykladowy"))


def wolne(dane, f, _):
    od, do = data(f, "od", "Od"), data(f, "do", "Do")
    if od > do:
        raise Blad("Koniec wolnego jest wcześniej niż początek.")
    dane["wolne"].append({"od": od, "do": do})


def usun_wolne(dane, f, _):
    dane["wolne"] = [w for w in dane["wolne"] if (w["od"], w["do"]) != (f.get("od"), f.get("do"))]


def kolej(dane, f, _):
    dane["kolej"] = {"nazwa": tekst(f, "nazwa", "Co", 14), "teraz": _osoba(dane, f)}


def nastepny(dane):
    """Dotknięcie na tablecie: kolej przechodzi na następną osobę."""
    ids = [o["id"] for o in dane["osoby"]]
    dane["kolej"]["teraz"] = ids[(ids.index(dane["kolej"]["teraz"]) + 1) % len(ids)] if dane["kolej"]["teraz"] in ids else ids[0]


def przystanek(dane, f, zrodla):
    sid = liczba(f, "stopId", "Przystanek", 1, 999999)
    dane["przystanek"].update(stopId=sid, nazwa=tekst(f, "nazwa", "Nazwa", 40))


def dojazd(dane, f, _):
    linie = [x.upper() for x in re.split(r"[\s,;]+", f.get("linie", "")) if x]
    if len(linie) > 10 or any(not re.fullmatch(r"[0-9A-Z]{1,4}", x) for x in linie):
        raise Blad("Wpisz numery linii po przecinku, np. 6, 11.")
    od, do = liczba(f, "dojscie_od", "Najszybciej", 0, 60), liczba(f, "dojscie_do", "Spokojnie", 0, 60)
    if od > do:
        raise Blad("Szybkie dojście nie może trwać dłużej niż spokojne.")
    dane["przystanek"]["linie"] = linie
    dane["ustawienia"].update(dojscie_od=od, dojscie_do=do)


def wyglad(dane, f, _):
    if f.get("tryb") not in ("auto", "jasny", "ciemny"):
        raise Blad("Wybierz tryb.")
    if f.get("odcien") == "wlasny":
        kolor = f.get("kolor", "")
        h = odcien(kolor) if re.fullmatch(r"#[0-9a-fA-F]{6}", kolor) else None
        if h is None:
            raise Blad("Ten kolor jest szary. Wybierz jakiś z wyraźnym odcieniem.")
    else:
        h = liczba(f, "odcien", "Kolor", 0, 359)
    dane["ustawienia"].update(tryb=f["tryb"], odcien=h)


def godziny(dane, f, _):
    pola = [("ciemny_od", "Ciemny od"), ("noc_od", "Noc od"), ("noc_do", "Noc do"), ("ostrzegaj_od", "Ostrzegaj od"),
            ("zolte_przed", "Ostrzegaj, gdy ktoś zaczyna przed"), ("czerwone_do", "Alarm, gdy zaczyna do")]
    nowe = {p: godzina(f, p, n) for p, n in pola}
    dane["ustawienia"].update(nowe, noc_wlaczona=bool(f.get("noc_wlaczona")), noc_przygaszona=bool(f.get("noc_przygaszona")), wietrz_od=liczba(f, "wietrz_od", "Wilgotność", 30, 100))


AKCJE = {a.__name__: a for a in (notatka, odwolaj, jednorazowe, usun_jednorazowe, zapisz_zajecia, usun_zajecia, osoba_zmien, wolne,
                                 usun_wolne, kolej, przystanek, dojazd, wyglad, godziny)}

# --- strony ---

STYL = """
*{box-sizing:border-box;min-width:0}body{margin:0;background:%(tlo)s;color:%(tusz)s;font:17px/1.45 G6,G6e,Roboto,sans-serif}
main{max-width:640px;margin:0 auto;padding:16px 16px 64px}h1{font:32px/1.1 G9,G9e,sans-serif;margin:8px 4px 16px}
h2{font:22px/1.2 G9,G9e,sans-serif;margin:0 0 12px}h3{font:17px/1.3 G9,G9e,sans-serif;margin:18px 0 6px}
section{background:%(wiersz)s;border-radius:28px;padding:20px;margin:0 0 12px}
input,select{width:100%%;height:52px;font:inherit;color:inherit;background:%(tlo)s;border:2px solid %(zakladka)s;border-radius:16px;padding:0 14px}
input:focus,select:focus,button:focus-visible,a:focus-visible,summary:focus-visible{outline:3px solid %(glowny)s;outline-offset:2px}
input[type=checkbox],input[type=radio]{width:24px;height:24px;flex:none;accent-color:%(linia)s;margin:0}
label{display:block;margin:0 0 12px}label>span{display:block;margin:0 0 4px}.w{display:flex;gap:12px;align-items:center;min-height:44px}
.dwa{display:grid;grid-template-columns:1fr 1fr;gap:0 12px;align-items:end}
button,.guz{display:inline-block;min-height:52px;padding:0 24px;border:0;border-radius:26px;background:%(glowny)s;color:%(na_glownym)s;font:17px/52px G9,G9e,sans-serif;text-decoration:none;cursor:pointer}
.cichy{background:%(zakladka)s;color:%(tusz)s;border-radius:16px;min-height:44px;line-height:44px;padding:0 16px}
.poz{display:flex;gap:12px;align-items:center;justify-content:space-between;padding:10px 0;border-top:2px solid %(zakladka)s}
.poz>:first-child{flex:1;overflow-wrap:anywhere}.poz form,.poz button{flex:none}a{color:inherit}.skr{text-decoration:line-through;opacity:.75}
footer{display:flex;align-items:center;gap:12px;margin:28px 4px 0}
summary{font:17px/44px G9,G9e,sans-serif;cursor:pointer}.kom{border-radius:20px;padding:14px 18px;margin:0 0 12px;background:%(pierwszy)s;color:%(na_pierwszym)s}
.pal{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:0 0 12px}.pal label{margin:0;position:relative;border-radius:20px;overflow:hidden;font-size:15px;text-align:center}
.pal i{display:block;height:44px}.pal input[type=radio]{position:absolute;left:10px;top:10px}.pal label>span{margin:0;line-height:34px;background:%(tlo)s}.pal input[type=color]{height:44px;border:0;border-radius:0;padding:0 0 0 44px;background:none}
"""
KROJE = "".join('@font-face{font-family:G%d%s;src:url(/font/google-sans-flex-latin%s-%d00-normal.woff) format("woff");font-display:swap}'
                % (w, s, d, w) for w in (6, 9) for s, d in (("", ""), ("e", "-ext")))


def szkielet(dane, tresc, tytul="Parapet", kom=""):
    css = KROJE + STYL % zestaw(dane["ustawienia"]["odcien"], dane["ustawienia"]["tryb"] == "ciemny")
    return ('<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="referrer" content="same-origin"><title>%s</title><style>%s</style></head><body><main>%s%s<footer><img src="/logo.png" alt="" width="48" height="48">An Oakloud thing.</footer></main></body></html>'
            % (e(tytul), css, '<div class="kom" role="status">%s</div>' % e(kom) if kom else "", tresc))


def wejscie(dane, kom=""):
    return szkielet(dane, '<h1>Parapet</h1><section><form method="post" action="/edit/wejdz"><label><span>Token</span>'
                    '<input name="token" type="password" autocomplete="current-password" required></label><button>Wejdź</button></form></section>', "Wejście", kom)


def pole(nazwa, etykieta, wartosc="", typ="text", dod=""):
    return '<label><span>%s</span><input name="%s" type="%s" value="%s" %s></label>' % (etykieta, nazwa, typ, e(str(wartosc if wartosc is not None else "")), dod)


def haczyk(nazwa, etykieta, on):
    return '<label class="w"><input type="checkbox" name="%s" value="1"%s> %s</label>' % (nazwa, " checked" if on else "", etykieta)


def wybor(nazwa, etykieta, opcje, teraz):
    return '<label><span>%s</span><select name="%s">%s</select></label>' % (etykieta, nazwa, "".join(
        '<option value="%s"%s>%s</option>' % (e(str(v)), " selected" if v == teraz else "", e(t)) for v, t in opcje))


def formularz(akcja, tresc, guzik="Zapisz", klasa="", ukryte=None):
    u = "".join('<input type="hidden" name="%s" value="%s">' % (k, e(str(v))) for k, v in (ukryte or {}).items())
    return '<form method="post" action="/edit/%s">%s%s<button class="%s">%s</button></form>' % (akcja, u, tresc, klasa, guzik)


def osoby(dane):
    return [(o["id"], o["nazwa"]) for o in dane["osoby"]]


def dzien_krotko(d):
    return "%s %d %s" % (DNI[d.weekday()], d.day, MIESIACE[d.month - 1])


def pola_zajec(dane, z, oid):
    return (wybor("dzien", "Dzień", [(i + 1, d) for i, d in enumerate(DNI)], z.get("dzien", 1))
            + '<div class="dwa">' + pole("od", "Od", z.get("od", ""), "time", "required") + pole("do", "Do", z.get("do", ""), "time", "required") + "</div>"
            + pole("przedmiot", "Przedmiot", z.get("przedmiot", ""), dod='required maxlength="60"')
            + '<div class="dwa">' + pole("sala", "Sala", z.get("sala", ""), dod='maxlength="20"') + pole("typ", "Typ (W, C, L, P)", z.get("typ", ""), dod='maxlength="4"') + "</div>"
            + '<div class="dwa">' + pole("od_daty", "Pierwszy dzień", z.get("od_daty"), "date") + pole("do_daty", "Ostatni dzień", z.get("do_daty"), "date") + "</div>"
            + haczyk("co_2", "Co 2 tygodnie, licząc od pierwszego dnia", z.get("co_ile_tygodni", 1) == 2)
            + haczyk("niepewne", "Termin niepewny", z.get("niepewne")) + pole("uwaga", "Uwaga", z.get("uwaga"), dod='maxlength="80"')
            + '<input type="hidden" name="osoba" value="%s">' % e(oid))


def glowna(dane, chwila, kom=""):
    u, dzis = dane["ustawienia"], chwila.date()
    s = "<h1>Parapet</h1>"
    s += "<section><h2>Notatka</h2>" + formularz("notatka", pole("tekst", "Tekst na dole ekranu", dane["notatka"]["tekst"], dod='maxlength="60"')) + "</section>"

    s += "<section><h2>Najbliższe zajęcia</h2>"
    for oid, nazwa in osoby(dane):
        s += "<details><summary>%s: odwołaj lub przywróć</summary>" % e(nazwa)
        jest = False
        for i in range(8):
            d = dzis + dt.timedelta(i)
            for z in zajecia(dane, oid, d, True):
                jest = True
                opis = "%s, %s<br>%s" % (dzien_krotko(d), z["od"], e(z["przedmiot"] + (", " + z["typ"] if z["typ"] else "")))
                if z.get("jednorazowe"):
                    guz = formularz("usun_jednorazowe", "", "Usuń", "cichy", {"id": z["id"]})
                else:
                    guz = formularz("odwolaj", "", "Przywróć" if z["odwolane"] else "Odwołaj", "cichy", {"zajecia": z["id"], "data": d.isoformat()})
                s += '<div class="poz"><div class="%s">%s</div>%s</div>' % ("skr" if z["odwolane"] else "", opis, guz)
        s += ("" if jest else "<p>Nic przez najbliższe 8 dni.</p>") + "</details>"
    s += "<details><summary>Dodaj jednorazowe</summary>" + formularz("jednorazowe", wybor("osoba", "Kto", osoby(dane), "") + pole("data", "Data", dzis.isoformat(), "date", "required")
         + '<div class="dwa">' + pole("od", "Od", "", "time", "required") + pole("do", "Do", "", "time", "required") + "</div>"
         + pole("przedmiot", "Przedmiot", dod='required maxlength="60"') + pole("sala", "Sala", dod='maxlength="20"'), "Dodaj") + "</details></section>"

    for o in dane["osoby"]:
        s += "<section><h2>Plan: %s</h2><details><summary>Pokaż i zmień (%d)</summary>" % (e(o["nazwa"]), len(o["plan"]))
        for z in sorted(o["plan"], key=lambda z: (z["dzien"], z["od"])):
            daty = " ".join(t for t in ("od " + z["od_daty"] if z["od_daty"] else "", "do " + z["do_daty"] if z["do_daty"] else "", "co 2 tygodnie" if z["co_ile_tygodni"] == 2 else "", "(niepewne)" if z["niepewne"] else "") if t)
            s += '<div class="poz"><div>%s, %s–%s<br>%s%s</div><a class="guz cichy" href="/edit/zajecia/%s">Zmień</a></div>' % (
                DNI[z["dzien"] - 1], z["od"], z["do"], e(z["przedmiot"] + (", " + z["typ"] if z["typ"] else "")), "<br>" + daty if daty else "", e(z["id"]))
        s += "</details><details><summary>Dodaj zajęcia</summary>" + formularz("zapisz_zajecia", pola_zajec(dane, {}, o["id"]), "Dodaj") + "</details>"
        s += "<details><summary>Imię</summary>" + formularz("osoba_zmien", pole("nazwa", "Imię na ekranie", o["nazwa"], dod='required maxlength="16"')
             + haczyk("przykladowy", "To jest plan przykładowy", o["przykladowy"]), ukryte={"osoba": o["id"]}) + "</details></section>"

    s += "<section><h2>Wolne</h2>"
    for w in dane["wolne"]:
        s += '<div class="poz"><div>%s – %s</div>%s</div>' % (w["od"], w["do"], formularz("usun_wolne", "", "Usuń", "cichy", w))
    s += formularz("wolne", '<div class="dwa">' + pole("od", "Pierwszy wolny dzień", "", "date", "required") + pole("do", "Ostatni wolny dzień", "", "date", "required") + "</div>", "Dodaj wolne") + "</section>"

    s += "<section><h2>Czyja kolej</h2>" + formularz("kolej", '<div class="dwa">' + pole("nazwa", "Co", dane["kolej"]["nazwa"], dod='required maxlength="14"') + wybor("osoba", "Kto", osoby(dane), dane["kolej"]["teraz"]) + "</div>") + "</section>"

    p = dane["przystanek"]
    s += "<section><h2>Przystanek: %s</h2>" % e(p["nazwa"])
    s += formularz("dojazd", pole("linie", "Linie (puste pole pokazuje wszystkie)", ", ".join(p["linie"])) + '<div class="dwa">'
                   + pole("dojscie_od", "Najszybciej dojdę w (min)", u["dojscie_od"], "number", 'min="0" max="60" required') + pole("dojscie_do", "Spokojnie dojdę w (min)", u["dojscie_do"], "number", 'min="0" max="60" required') + "</div>")
    s += '<h3>Zmień przystanek</h3><form action="/edit/przystanek">' + pole("q", "Nazwa, np. Dworzec", dod="required") + '<button class="cichy">Szukaj</button></form></section>'

    s += "<section><h2>Kolory i tryb</h2>"
    gotowe = [h for _, h in PALETY]
    pal = ""
    for nazwa, h in PALETY:
        k = zestaw(h, False)
        pal += '<label><i style="background:linear-gradient(90deg,%s 34%%,%s 34%% 67%%,%s 67%%)"></i><input type="radio" name="odcien" value="%d"%s><span>%s</span></label>' % (
            k["glowny"], k["pogoda"], k["pokoj"], h, " checked" if h == u["odcien"] else "", nazwa)
    wlasny = u["odcien"] not in gotowe
    pal += '<label><input type="radio" name="odcien" value="wlasny"%s><input type="color" name="kolor" aria-label="Własny kolor" value="%s"><span>Własny</span></label>' % (
        " checked" if wlasny else "", zestaw(u["odcien"], False)["glowny"])
    s += formularz("wyglad", '<div class="pal">%s</div>' % pal + wybor("tryb", "Tryb", [("auto", "Automatyczny: jasny w dzień, ciemny wieczorem"), ("jasny", "Zawsze jasny"), ("ciemny", "Zawsze ciemny")], u["tryb"])) + "</section>"

    s += "<section><h2>Godziny i progi</h2>" + formularz("godziny", pole("ciemny_od", "Tryb automatyczny: ciemny od", u["ciemny_od"], "time", "required")
         + haczyk("noc_wlaczona", "W nocy tylko zegar", u["noc_wlaczona"]) + haczyk("noc_przygaszona", "Przygaś zegar w nocy", u.get("noc_przygaszona")) + '<div class="dwa">' + pole("noc_od", "Noc od", u["noc_od"], "time", "required") + pole("noc_do", "Noc do", u["noc_do"], "time", "required") + "</div>"
         + pole("ostrzegaj_od", "Ostrzegaj o jutrzejszym poranku od", u["ostrzegaj_od"], "time", "required") + pole("zolte_przed", "Ostrzegaj, gdy ktoś zaczyna przed", u["zolte_przed"], "time", "required")
         + pole("czerwone_do", "Czerwony alarm, gdy zaczyna najpóźniej o", u["czerwone_do"], "time", "required") + pole("wietrz_od", "„Wywietrz” od wilgotności (%)", u["wietrz_od"], "number", 'min="30" max="100" required')) + "</section>"
    return szkielet(dane, s, "Parapet, edycja", kom)


def strona_zajec(dane, zid):
    for o in dane["osoby"]:
        for z in o["plan"]:
            if z["id"] == zid:
                return szkielet(dane, "<h1>%s</h1><section>%s</section><section>%s</section><a class=\"guz cichy\" href=\"/edit\">Wróć</a>" % (
                    e(z["przedmiot"]), formularz("zapisz_zajecia", pola_zajec(dane, z, o["id"]), ukryte={"id": zid}),
                    formularz("usun_zajecia", "", "Usuń te zajęcia z planu", "cichy", {"id": zid})), "Zmień zajęcia")
    return None


def strona_przystankow(dane, q, lista):
    s = "<h1>Przystanki: %s</h1><section>" % e(q)
    for p in lista:
        s += '<div class="poz"><div>%s<br>%s</div>%s</div>' % (e(p["nazwa"]), {"BUS": "autobus", "TRAM": "tramwaj"}.get(p["typ"], ""), formularz("przystanek", "", "Wybierz", "cichy", {"stopId": p["stopId"], "nazwa": p["nazwa"]}))
    s += "" if lista else "<p>Lista ZTM nie ma takiego przystanku.</p>"
    return szkielet(dane, s + '</section><a class="guz cichy" href="/edit">Wróć</a>', "Przystanki")
