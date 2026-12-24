"""Ekran tabletu 1280x800. Tylko HTML i CSS, które rysuje przeglądarka z Androida 4.4."""
import datetime as dt
import math
from html import escape as e

from dane import najblizsze, ostrzezenie, w_nocy, zajecia
from kolory import ALARM, NA_UWADZE, UWAGA, nocne, zestaw
from zrodla import opis_pogody

DNI = "poniedziałek wtorek środa czwartek piątek sobota niedziela".split()
MIESIACE = "stycznia lutego marca kwietnia maja czerwca lipca sierpnia września października listopada grudnia".split()

# Znaki polskie są w osobnym pliku kroju, więc każda grubość to dwie rodziny.
GLOWA = """<!DOCTYPE html>
<html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=1280"><meta name="mobile-web-app-capable" content="yes"><title>Parapet</title><style>
@font-face{font-family:G9;src:url(/font/google-sans-flex-latin-900-normal.woff) format("woff")}
@font-face{font-family:G9e;src:url(/font/google-sans-flex-latin-ext-900-normal.woff) format("woff")}
@font-face{font-family:G6;src:url(/font/google-sans-flex-latin-600-normal.woff) format("woff")}
@font-face{font-family:G6e;src:url(/font/google-sans-flex-latin-ext-600-normal.woff) format("woff")}
html,body{margin:0;padding:0;background:#000}
#e{position:relative;width:1280px;height:800px;overflow:hidden;font-family:G9,G9e,Roboto,sans-serif}
.p{position:absolute;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}.m{font-family:G6,G6e,Roboto,sans-serif}
.c{text-align:center}.r{text-align:right}a{color:inherit;text-decoration:none}
button{border:0;margin:0;font:inherit;color:inherit;text-align:left;-webkit-appearance:none}
#off{display:none;position:fixed;left:0;bottom:0;width:1280px;height:92px;line-height:92px;background:#ffc94d;color:#2b1d00;
font:34px/92px G9,G9e,Roboto,sans-serif;text-align:center}
.off #off{display:block}.off #odj{opacity:.25}
</style></head><body><div id="e">"""

# Podmienia zawartość bez przeładowania strony. Gdy serwer zniknie, zegar idzie dalej, a panel o tym mówi.
SKRYPT = """</div><div id="off"></div><script>
var ADRES="%s",POWROT=%d,stare="",baza=null,ostatnio=new Date().getTime(),start=ostatnio;
function dwa(n){return(n<10?"0":"")+n}
function godz(ms){var s=Math.floor(baza+ms/1000)%%86400;return dwa(Math.floor(s/3600))+":"+dwa(Math.floor(s/60)%%60)}
function tyka(){var z=document.getElementById("zegar"),t;if(baza===null)return;t=godz(new Date().getTime());
if(z&&z.innerHTML!==t)z.innerHTML=t}
function pytaj(){var x=new XMLHttpRequest(),gotowe=false,teraz=new Date().getTime(),wraca=POWROT&&teraz-start>POWROT*1000;
x.open("GET",(wraca?"/tablet":ADRES)+(ADRES.indexOf("?")<0||wraca?"?":"&")+"czesc=1&_="+teraz,true);
x.onreadystatechange=function(){if(x.readyState!==4||gotowe)return;gotowe=true;clearTimeout(limit);
var c=x.status===200&&x.getResponseHeader("X-Czas"),n=new Date().getTime();
if(c){if(wraca){location.replace("/tablet");return}
c=c.split(":");baza=(c[0]*3600+c[1]*60+ +c[2])-n/1000;while(baza<0)baza+=86400*1000;ostatnio=n;document.body.className="";
if(x.responseText!==stare){stare=x.responseText;document.getElementById("e").innerHTML=stare}}
else if(n-ostatnio>60000){document.getElementById("off").innerHTML="Brak połączenia z serwerem"+
(baza===null?"":" od "+godz(ostatnio));document.body.className="off"}
setTimeout(pytaj,POWROT?10000:20000)};
var limit=setTimeout(function(){x.abort()},15000);x.send()}
setInterval(tyka,1000);setTimeout(pytaj,1000);
</script></body></html>"""


def strona(tresc, adres, powrot=0):
    return GLOWA + tresc + SKRYPT % (adres, powrot)


def pole(x, y, w, h, tresc="", klasa="", styl=""):
    return '<div class="p %s" style="left:%dpx;top:%dpx;width:%dpx;height:%dpx;%s">%s</div>' % (klasa, x, y, w, h, styl, tresc)


def napis(x, y, w, h, rozmiar, tresc, kolor, klasa=""):
    return pole(x, y, w, h, tresc, klasa, "font-size:%dpx;line-height:%dpx;color:%s" % (rozmiar, h, kolor))


def kafel(x, y, w, h, kolor, rogi):
    return pole(x, y, w, h, styl="background:%s;border-radius:%s" % (kolor, rogi))


def zmiesc(tekst, szerokosc, najwiekszy, najmniejszy=22, znak=.58):
    """Rozmiar pisma, przy którym tekst wejdzie w jedną linię. `znak` to średnia szerokość litery."""
    return max(najmniejszy, min(najwiekszy, int(szerokosc / (znak * max(1, len(tekst))))))


def ciastko(x, y, bok, kolor):
    punkty = []
    for i in range(180):
        k = i * math.pi / 90
        r = bok / 2 / 1.06 * (1 + .06 * math.cos(9 * k))
        punkty.append("%.0f %.0f" % (bok / 2 + r * math.cos(k), bok / 2 + r * math.sin(k)))
    return ('<svg class="p" style="left:%dpx;top:%dpx" width="%d" height="%d"><path fill="%s" d="M%sZ"/></svg>'
            % (x, y, bok, bok, kolor, "L".join(punkty)))


def data_slownie(d):
    return "%s, %d %s" % (DNI[d.weekday()], d.day, MIESIACE[d.month - 1])


def paleta(dane, chwila):
    u, t = dane["ustawienia"], chwila.strftime("%H:%M")
    ciemny = u["tryb"] == "ciemny" or u["tryb"] == "auto" and (t >= u["ciemny_od"] or t < u["noc_do"])
    return zestaw(u["odcien"], ciemny)


def zakladki(dane, k, wybrana):
    lista = [("/tablet", "Teraz", None)] + [("/tablet/plan/" + o["id"], "Plan: " + o["nazwa"], o["id"]) for o in dane["osoby"]]
    w = (1240 - 12 * (len(lista) - 1)) // len(lista)
    html = ""
    for i, (adres, tekst, oid) in enumerate(lista):
        on = oid == wybrana
        styl = "font-size:%dpx;line-height:80px;background:%s;color:%s;border-radius:%dpx" % (
            zmiesc(tekst, w - 40, 34), k["glowny"] if on else k["zakladka"], k["na_glownym"] if on else k["tusz"], 40 if on else 20)
        html += '<a href="%s">%s</a>' % (e(adres), pole(20 + i * (w + 12), 708, w, 80, e(tekst), "c", styl))
    return html


def tlo(k):
    return pole(0, 0, 1280, 800, styl="background:" + k["tlo"])


def noc(dane, zrodla, chwila):
    o = ostrzezenie(dane, chwila)
    slaby, mocny = nocne(dane["ustawienia"]["odcien"])
    b = pole(0, 0, 1280, 800, styl="background:#000")
    b += pole(0, 120, 1280, 380, '<span id="zegar">%s</span>' % chwila.strftime("%H:%M"), "c",
              "font-size:420px;line-height:380px;letter-spacing:-.03em;color:" + slaby)
    if o:
        t = "%s ma %s na %s%s" % (o["kto"], o["kiedy"], o["od"], " (niepewne)" if o["niepewne"] else "")
        b += napis(20, 535, 1240, 66, zmiesc(t, 1200, 54), e(t), mocny, "c")
    if zrodla.pokoj:
        b += napis(20, 615, 1240, 46, 36, "Pokój %s°, wilgotność %d%%" % (liczba(zrodla.pokoj["temp"]), zrodla.pokoj["wilg"]), slaby, "m c")
    # Dotknięcie w nocy pokazuje na minutę zwykły ekran.
    return '<a href="/tablet?pelny=1">%s</a>' % b


def liczba(x):
    return ("%.1f" % x).replace(".", ",")


def opoznienie(o):
    sp = o["opoznienie"]
    return "planowo" if sp is None else "o czasie" if sp == 0 else "%s%d min" % ("+" if sp > 0 else "−", abs(sp))


def kurs(x, y, w, h, o, chwila, k, awaria=False):
    """Jeden odjazd w spokojnym pasku: linia, minuty i opóźnienie."""
    b = pole(x, y + (h - 60) // 2, 104, 60, e(o["linia"]), "c", "background:%s;color:%s;border-radius:30px;font-size:%dpx;line-height:60px" % (
        k["linia"], k["na_linii"], zmiesc(o["linia"], 92, 44)))
    minut = int((o["kiedy"] - chwila).total_seconds() // 60)
    czas = o["kiedy"].strftime("%H:%M") if awaria or minut > 99 else "%d min" % minut
    b += napis(x + 116, y, 176, h, 46, czas, k["tusz"])
    if not awaria:
        b += napis(x + 288, y, w - 288, h, 26, opoznienie(o), k["spozniony"] if (o["opoznienie"] or 0) > 0 else k["tusz"], "m")
    return b


def trzeba_wychodzic(dane, zrodla, chwila):
    awaria, _, lista = zrodla.stan_odjazdow(chwila)
    return bool(lista) and not awaria and int((lista[0]["kiedy"] - chwila).total_seconds() // 60) <= dane["ustawienia"]["dojscie_do"]


def autobusy(dane, zrodla, chwila, k):
    """Na co dzień niski pasek. Rośnie, gdy trzeba wychodzić na najbliższy kurs."""
    awaria, z, lista = zrodla.stan_odjazdow(chwila)
    if trzeba_wychodzic(dane, zrodla, chwila):
        o = lista[0]
        b = kafel(20, 452, 640, 158, UWAGA, "48px" if len(lista) == 1 else "48px 12px 12px 48px")
        b += pole(48, 487, 190, 88, e(o["linia"]), "c", "background:%s;color:#ffffff;border-radius:44px;font-size:%dpx;line-height:88px" % (NA_UWADZE, zmiesc(o["linia"], 170, 74)))
        b += napis(256, 452, 190, 158, 40, "wychodź", NA_UWADZE)
        minut = int((o["kiedy"] - chwila).total_seconds() // 60)
        b += napis(446, 452, 188, 158, 104 if minut < 10 else 72, '%d<span class="m" style="font-size:42px"> min</span>' % minut, NA_UWADZE, "r")
        if len(lista) > 1:
            b += kafel(666, 452, 594, 158, k["wiersz"], "12px 48px 48px 12px")
            h = 146 // len(lista[1:3])
            for i, o in enumerate(lista[1:3]):
                b += kurs(700, 458 + i * h, 540, h, o, chwila, k)
        return b
    b = kafel(20, 510, 1240, 100, k["wiersz"], "48px")
    if awaria:
        t = "ZTM nie odpowiada. " + ("Dane z %s" % z.strftime("%H:%M") if z else "Nie mam jeszcze danych")
        b += pole(20, 510, 600, 100, t, "m", "background:%s;color:%s;border-radius:48px;font-size:32px;line-height:100px;text-indent:36px" % (UWAGA, NA_UWADZE))
        for i, o in enumerate(lista[:2]):
            b += kurs(652 + i * 300, 510, 290, 100, o, chwila, k, True)
    elif not lista:
        linie = dane["przystanek"]["linie"]
        b += napis(56, 510, 1170, 100, 36, "Brak odjazdów, na które zdążysz" + (" (%s)" % e(", ".join(linie)[:24]) if linie else ""), k["tusz"], "m")
    for i, o in enumerate([] if awaria else lista[:3]):
        b += kurs(44 + i * 400, 510, 398, 100, o, chwila, k)
    return b


def kiedy(dzien, chwila):
    n = (dzien - chwila.date()).days
    return "" if n == 0 else "jutro" if n == 1 else DNI[dzien.weekday()] if n < 7 else "%d %s" % (dzien.day, MIESIACE[dzien.month - 1])


def za_ile(od, chwila):
    m = int(od[:2]) * 60 + int(od[3:]) - chwila.hour * 60 - chwila.minute
    if m < 0:
        return "trwają od %d min" % -m
    return "zaraz" if m == 0 else "za %d min" % m if m < 90 else "za %d h %02d min" % divmod(m, 60)


def nastepne(dane, chwila, k):
    """Duży kafel z najbliższymi zajęciami. Wieczorem zmienia się w ostrzeżenie o poranku."""
    alarm = ostrzezenie(dane, chwila)
    os = next(o for o in dane["osoby"] if o["id"] == alarm["id"]) if alarm else dane["osoby"][0]
    dzien, lista = najblizsze(dane, os["id"], chwila)
    tlo_, kolor = (ALARM if alarm["alarm"] else UWAGA, NA_UWADZE) if alarm else (k["pierwszy"], k["na_pierwszym"])
    b = kafel(650, 20, 610, 300, tlo_, "48px")
    if not lista:
        return b + napis(690, 90, 530, 90, 64, "Brak zajęć", kolor) + napis(690, 180, 530, 50, 36, "przez najbliższe 2 tygodnie", kolor, "m"), os, []
    z = lista[0]
    if alarm:
        gora = "%s %s %s na rano" % (os["nazwa"], "może mieć" if z["niepewne"] else "ma", alarm["kiedy"])
    else:
        gora = "%s, %s%s" % (os["nazwa"], kiedy(dzien, chwila) or za_ile(z["od"], chwila), ", niepewne" if z["niepewne"] else "")
    if os["przykladowy"]:
        gora += " (przykład)"
    b += napis(690, 36, 540, 50, zmiesc(gora, 535, 38), e(gora), kolor, "m") + napis(684, 88, 400, 140, 136, z["od"], kolor)
    sala = z["sala"].split(" ", 1)
    for i, t in enumerate(sala):
        b += napis(1056, 160 - 28 * len(sala) + 56 * i, 176, 56, zmiesc(t, 172, 52, znak=.7), e(t), kolor, "r")
    b += napis(690, 236, 540, 60, zmiesc(z["przedmiot"], 535, 48), e(z["przedmiot"]), kolor)
    return b, os, lista[1:]


def glowny(dane, zrodla, chwila):
    k = paleta(dane, chwila)
    b = tlo(k) + kafel(20, 20, 618, 300, k["glowny"], "48px")
    b += pole(20, 34, 618, 206, '<span id="zegar">%s</span>' % chwila.strftime("%H:%M"), "c",
              "font-size:216px;line-height:206px;letter-spacing:-.04em;color:" + k["na_glownym"])
    d = data_slownie(chwila.date())
    b += napis(20, 244, 618, 54, zmiesc(d, 580, 42), d, k["na_glownym"], "m c")
    kafel_zajec, os, potem = nastepne(dane, chwila, k)
    b += kafel_zajec

    # Środkowy rząd oddaje miejsce autobusom, gdy trzeba wychodzić.
    h = 108 if trzeba_wychodzic(dane, zrodla, chwila) else 166
    y, c, rozmiar = 332, h * 9 // 10, h * 42 // 100
    p = zrodla.pogoda
    if not p:
        gora, dol = "pogoda:", "brak danych"
    elif chwila - p["o"] > dt.timedelta(hours=1):
        gora, dol = "brak danych", "od " + p["o"].strftime("%H:%M")
    else:
        gora, _, dol = opis_pogody(p, chwila).partition(" ")
    g, tx, tw = y + (h - c) // 2, 20 + c + 14, 304 - c - 20
    podpis = lambda *teksty: min(zmiesc(t, tw, 30, 18, .56) for t in teksty)
    b += ciastko(20, g, c, k["pogoda"]) + napis(20, g, c, c, rozmiar, "%d°" % p["temp"] if p else "–", k["na_pogodzie"], "c")
    dol = dol or "na dworze"
    b += napis(tx, y + h // 2 - 38, tw, 38, podpis(gora, dol), gora, k["tusz"], "m") + napis(tx, y + h // 2, tw, 38, podpis(gora, dol), dol, k["tusz"], "m")

    s = zrodla.pokoj
    wietrz = bool(s) and s["wilg"] >= dane["ustawienia"]["wietrz_od"]
    b += kafel(334, g, c, c, UWAGA if wietrz else k["pokoj"], "%dpx" % (c * 3 // 10))
    b += napis(334, g, c, c, rozmiar, "%d°" % round(s["temp"]) if s else "–", NA_UWADZE if wietrz else k["na_pokoju"], "c")
    gora, dol = "Wywietrz" if wietrz else "w pokoju", "wilg. %d%%" % s["wilg"] if s else "niedostępny"
    tx += 314
    b += napis(tx, y + h // 2 - 38, tw, 38, podpis(gora + " " * wietrz, dol), gora, k["tusz"], "" if wietrz else "m") + napis(tx, y + h // 2, tw, 38, podpis(gora + " " * wietrz, dol), dol, k["tusz"], "m")

    b += kafel(650, y, 610, h, k["wiersz"], "48px")
    wiersze = ["Potem %s %s%s" % (potem[0]["od"], potem[0]["przedmiot"], ", " + potem[0]["sala"] if potem[0]["sala"] else "") if potem else "Potem już wolne"]
    for inna in dane["osoby"]:
        if inna is not os:
            dzien, lista = najblizsze(dane, inna["id"], chwila)
            t = " ".join(v for v in (kiedy(dzien, chwila), lista[0]["od"], lista[0]["przedmiot"]) if v) if lista else "bez zajęć"
            wiersze.append("%s: %s" % (inna["nazwa"], t))
    lh = (h - 16) // len(wiersze)
    for i, t in enumerate(wiersze):
        b += napis(684, y + 8 + i * lh, 545, lh, zmiesc(t, 540, min(34, lh - 8), znak=.53), e(t), k["tusz"], "m")

    b += '<div id="odj">%s</div>' % autobusy(dane, zrodla, chwila, k)

    kto = next((x["nazwa"] for x in dane["osoby"] if x["id"] == dane["kolej"]["teraz"]), "?")
    t = "%s: %s" % (dane["kolej"]["nazwa"], kto)
    b += '<form method="post" action="/tablet/kolej"><button class="p m" style="left:20px;top:622px;width:450px;height:72px;padding:0 28px;' \
         'border-radius:36px;background:%s;color:%s;font-size:%dpx">%s</button></form>' % (k["wiersz"], k["tusz"], zmiesc(t, 395, 34), e(t))
    n, stop = dane["notatka"]["tekst"], dane["przystanek"]["nazwa"]
    b += kafel(490, 622, 770, 72, k["wiersz"], "36px") + napis(518, 622, 500, 72, zmiesc(n, 495, 36, 24), e(n), k["tusz"], "m")
    b += napis(1030, 622, 202, 72, zmiesc(stop, 200, 30, 18), e(stop), k["tusz"], "m r")
    return b + zakladki(dane, k, None)


def plan(dane, oid, chwila):
    """Bieżący tydzień jednej osoby, a w weekend bez zajęć następny."""
    k, dzis = paleta(dane, chwila), chwila.date()
    os = next(o for o in dane["osoby"] if o["id"] == oid)
    pon = dzis - dt.timedelta(dzis.weekday())
    if dzis.weekday() > 4 and not any(zajecia(dane, oid, pon + dt.timedelta(i)) for i in range(dzis.weekday(), 7)):
        pon += dt.timedelta(7)
    dni = [pon + dt.timedelta(i) for i in range(7)]
    listy = {d: zajecia(dane, oid, d, True) for d in dni}
    dni = [d for d in dni if d.weekday() < 5 or listy[d]]
    t = "%s%s, od %d %s" % (os["nazwa"], " (plan przykładowy)" if os["przykladowy"] else "", pon.day, MIESIACE[pon.month - 1])
    b = tlo(k) + napis(36, 14, 880, 60, zmiesc(t, 870, 40), e(t), k["tusz"])
    b += napis(930, 14, 262, 60, 24, "An Oakloud thing.", k["tusz"], "m r") + '<img class="p" src="/logo.png" alt="" style="left:1208px;top:20px;width:48px;height:48px">'
    w = (1240 - 8 * (len(dni) - 1)) // len(dni)
    for i, d in enumerate(dni):
        x, jest = 20 + i * (w + 8), d == dzis
        b += pole(x, 82, w, 46, "%s %d.%02d" % (DNI[d.weekday()], d.day, d.month), "m c", "font-size:24px;line-height:46px;border-radius:23px;background:%s;color:%s" % (
            k["glowny"] if jest else k["zakladka"], k["na_glownym"] if jest else k["tusz"]))
        h = min(100, 562 // max(1, len(listy[d])) - 4)
        for j, z in enumerate(listy[d]):
            y, m = 134 + j * (h + 4), z["odwolane"] or z["niepewne"]
            g, r = "28px" if j == 0 else "10px", "28px" if j == len(listy[d]) - 1 else "10px"
            b += pole(x, y, w, h, styl="background:%s;border-radius:%s %s %s %s;%s" % (k["wiersz"], g, g, r, r, "opacity:.6" if m else ""))
            dop = " odwołane" if z["odwolane"] else " ?" if z["niepewne"] else ""
            linia = h // 3 - 2
            b += napis(x + 14, y + 3, w - 20, linia, min(24, linia - 2), "%s–%s%s" % (z["od"], z["do"], dop), k["tusz"])
            b += napis(x + 14, y + 3 + linia, w - 22, linia, zmiesc(z["przedmiot"], w - 22, min(21, linia - 3), 16), e(z["przedmiot"]), k["tusz"], "m")
            b += napis(x + 14, y + 3 + 2 * linia, w - 22, linia, min(20, linia - 4), e(", ".join(v for v in (z["typ"], z["sala"]) if v)), k["tusz"], "m")
    if not any(listy.values()):
        b += napis(36, 300, 1200, 70, 50, "Brak zajęć w tym tygodniu", k["tusz"], "c")
    return b + zakladki(dane, k, oid)


def tablet(dane, zrodla, chwila, pelny=False):
    return noc(dane, zrodla, chwila) if w_nocy(dane, chwila) and not pelny else glowny(dane, zrodla, chwila)
