"""Palety w duchu Material 3: z jednego odcienia (0-359) powstaje cały zestaw jasny i ciemny."""
import math

PALETY = [("Malina", 15), ("Pomarańcz", 50), ("Miód", 85), ("Limonka", 125), ("Las", 155), ("Morski", 200),
          ("Niebieski", 255), ("Fiolet", 300), ("Róż", 345)]
UWAGA, NA_UWADZE, ALARM = "#ffc94d", "#2b1d00", "#ff6b5e"


def oklch(l, c, h):
    """OKLCH na #rrggbb. Gdy ekran nie pokaże koloru, zmniejsza nasycenie, a jasność zostawia."""
    a = math.radians(h)
    while True:
        x, y = c * math.cos(a), c * math.sin(a)
        L = (l + .3963377774 * x + .2158037573 * y) ** 3
        M = (l - .1055613458 * x - .0638541728 * y) ** 3
        S = (l - .0894841775 * x - 1.291485548 * y) ** 3
        rgb = (4.0767416621 * L - 3.3077115913 * M + .2309699292 * S,
               -1.2684380046 * L + 2.6097574011 * M - .3413193965 * S,
               -.0041960863 * L - .7034186147 * M + 1.707614701 * S)
        if c <= 0 or all(-.0005 <= v <= 1.0005 for v in rgb):
            break
        c = max(0, c - .004)
    kanaly = []
    for v in rgb:
        v = min(1, max(0, v))
        kanaly.append(round(255 * (12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055)))
    return "#%02x%02x%02x" % tuple(kanaly)


def odcien(hex_):
    """Odcień koloru wybranego w telefonie. Szary nie ma odcienia, wtedy None."""
    r, g, b = [int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in (r, g, b)]
    l = (.4122214708 * r + .5363325363 * g + .0514459929 * b) ** (1 / 3)
    m = (.2119034982 * r + .6806995451 * g + .1073969566 * b) ** (1 / 3)
    s = (.0883024619 * r + .2817188376 * g + .6299787005 * b) ** (1 / 3)
    x, y = 1.9779984951 * l - 2.428592205 * m + .4505937099 * s, .0259040371 * l + .7827717662 * m - .808675766 * s
    return None if math.hypot(x, y) < .02 else round(math.degrees(math.atan2(y, x))) % 360


def zestaw(h, ciemny):
    p, q = h + 60, h + 150
    if ciemny:
        return dict(tlo=oklch(.19, .015, h), tusz=oklch(.92, .02, h), glowny=oklch(.42, .14, h), na_glownym=oklch(.93, .04, h),
                    pogoda=oklch(.41, .08, p), na_pogodzie=oklch(.93, .06, p), pokoj=oklch(.40, .055, q), na_pokoju=oklch(.93, .04, q),
                    wiersz=oklch(.27, .022, h), zakladka=oklch(.33, .028, h), spozniony=UWAGA, linia=oklch(.88, .07, h),
                    na_linii=oklch(.25, .08, h), pierwszy=oklch(.83, .11, h), na_pierwszym=oklch(.24, .07, h), linia1=oklch(.42, .14, h))
    return dict(tlo=oklch(.985, .007, h), tusz=oklch(.22, .03, h), glowny=oklch(.48, .17, h), na_glownym="#ffffff",
                pogoda=oklch(.90, .08, p), na_pogodzie=oklch(.24, .05, p), pokoj=oklch(.90, .05, q), na_pokoju=oklch(.24, .04, q),
                wiersz=oklch(.935, .022, h), zakladka=oklch(.89, .032, h), spozniony="#a01418", linia=oklch(.48, .17, h),
                na_linii="#ffffff", pierwszy=oklch(.83, .11, h), na_pierwszym=oklch(.24, .07, h), linia1=oklch(.42, .14, h))


def nocne(h):
    return oklch(.40, .045, h), oklch(.50, .055, h)


def nocne_jasne(h):
    return oklch(.92, .045, h), oklch(.92, .045, h)
