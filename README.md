# Parapet

Panel na stary tablet, który stoi w pokoju i pokazuje to, czego potrzebujesz w przelocie: godzinę, następne zajęcia, pogodę, odjazdy i krótką notatkę. Dane zmieniasz z telefonu.

*A room dashboard for an old Android tablet: clock, next class, weather and live Gdańsk public transport. Python standard library only. The interface is in Polish.*

![Ekran główny w dzień](zrzuty/dzien.png)

Dane na zrzutach są zmyślone.

## Co potrafi

- **Zegar i następne zajęcia** są największe i mają być czytelne z drugiego końca pokoju.
- **Odjazdy ZTM w Gdańsku** z opóźnieniami zajmują niski pasek. Kursów, na które już nie zdążysz, nie widać. Gdy trzeba wychodzić, pasek rośnie i robi się żółty.
- **Ostrzeżenie wieczorne** mówi, kto ma jutro na rano.
- **Dwa plany zajęć**, Twój i współlokatora, otwierają się dotknięciem. Działają zajęcia co dwa tygodnie, odwołane, jednorazowe i dni wolne.
- **Pogoda** pochodzi z Open-Meteo i nie wymaga klucza.
- **Noc:** zostaje tylko zegar na czarnym tle. Możesz go przygasić w ustawieniach, jeśli tablet nie robi tego sam.
- **Wolne:** w przerwie ekran pokazuje, do kiedy jest wolne, zamiast pierwszych zajęć po niej.
- **Kolory:** 9 palet lub własny kolor, tryb jasny, ciemny albo automatyczny.
- **Awarie widać wprost:** gdy ZTM, pogoda albo sam serwer nie odpowiada, ekran o tym mówi.

| Trzeba wychodzić | Wieczór |
|---|---|
| ![Pasek autobusów urósł i jest żółty](zrzuty/wychodz.png) | ![Ostrzeżenie o porannych zajęciach](zrzuty/wieczor.png) |
| **Noc** | **ZTM nie odpowiada** |
| ![Zegar na czarnym tle](zrzuty/noc.png) | ![Komunikat o awarii i ostatnie znane godziny](zrzuty/awaria.png) |

![Ekran w czasie wolnego](zrzuty/wolne.png)

![Trzy przykładowe palety](zrzuty/kolory.png)

![Tygodniowy plan zajęć](zrzuty/plan.png)

## Uruchomienie w Dockerze

```sh
git clone https://github.com/Cake343/parapet
cd parapet
docker compose up -d --build
docker compose exec panel cat /dane/token.txt
```

Ostatnie polecenie pokazuje token do edycji. Na tablecie otwórz `http://ADRES:8080/tablet`, a na telefonie `http://ADRES:8080/edit`, gdzie `ADRES` to adres komputera z Dockerem. Kontener wstaje sam po restarcie komputera, o ile sam Docker startuje z systemem.

Własny token, port albo adres karty sieciowej ustawisz w `.env`: skopiuj `.env.przyklad` i uruchom ponownie `docker compose up -d`.

**Aktualizacja:** `git pull && docker compose up -d --build`. Dane i token są w woluminie `dane`, poza obrazem, więc zostają. Usuwa je dopiero `docker compose down -v`.

**Przeniesienie danych** z innego komputera, gdy `dane.json` leży w bieżącym katalogu:

```sh
docker compose down
docker compose run --rm -T panel sh -c 'cat > /dane/dane.json' < dane.json
docker compose up -d
```

**Kopia zapasowa:** `docker compose exec -T panel cat /dane/dane.json > kopia.json`

Docker otwiera port z pominięciem reguł `ufw` i `firewalld`. Żeby panel był tylko w jednej sieci, wpisz w `.env` adres komputera w tej sieci jako `PANEL_IP`.

## Uruchomienie bez Dockera

Potrzebujesz Pythona 3.9 lub nowszego. Nie ma nic do instalowania.

1. Pobierz repozytorium i uruchom w nim `python3 panel.py`.
2. Serwer wypisze adres dla tabletu, adres dla telefonu i token. Uruchomiony jako usługa nie wypisuje tokenu, żeby nie trafił do logu: znajdziesz go w `token.txt`. Przy włączonym VPN-ie wypisany adres może być adresem VPN-a. Wtedy wpisz adres komputera w Wi-Fi.
3. Na tablecie otwórz `http://ADRES:8080/tablet`. W Chrome wybierz „Dodaj do ekranu głównego”, żeby zniknął pasek adresu.
4. Na telefonie otwórz `http://ADRES:8080/edit`, wpisz token i ustaw przystanek, plan i kolory.

Wszystkie urządzenia muszą być w tej samej sieci. Jeśli zapora blokuje port, na Fedorze otworzysz go poleceniem `sudo firewall-cmd --add-port=8080/tcp`.

Przy pierwszym uruchomieniu powstaje `dane.json` z przykładowymi danymi z `dane.przyklad.json`.

<img src="zrzuty/edycja.png" alt="Strona edycji na telefonie" width="300">

### Ustawienia serwera

| Zmienna | Domyślnie | Znaczenie |
|---|---|---|
| `PANEL_PORT` | `8080` | Port serwera. W Dockerze: port na komputerze. |
| `PANEL_DANE` | `dane.json` obok kodu | Plik z danymi. |
| `PANEL_TOKEN` | losowy, w `token.txt` obok danych | Token do `/edit`. |
| `PANEL_ADRES` | adres komputera w sieci | Adres wypisywany przy starcie. |

## Bezpieczeństwo

- Panel jest pomyślany do sieci domowej i używa zwykłego HTTP. Nie wystawiaj go do internetu.
- Każdy w sieci zobaczy `/tablet` i przełączy „Czyja kolej”. Reszta zmian wymaga tokenu.
- `dane.json`, `token.txt` i `.env` są w `.gitignore` i nie trafiają do obrazu Dockera.
- Kontener działa bez roota, a zapisywać może tylko w `/dane`.

## Dane

Wszystko, co zmieniasz, jest w jednym pliku `dane.json`. Poprzednia wersja zostaje w `dane.json.bak`. Zanim zmienisz plik ręcznie, zatrzymaj serwer.

| Pole | Znaczenie |
|---|---|
| `osoby[]` | `id`, `nazwa`, `przykladowy` (czy plan jest zmyślony) i `plan`. |
| `osoby[].plan[]` | `dzien` (1 = poniedziałek), `od`, `do`, `typ`, `przedmiot`, `sala`. |
| `od_daty`, `do_daty` | Pierwszy i ostatni dzień zajęć, włącznie. `null` oznacza brak granicy. |
| `co_ile_tygodni` | `1` albo `2`. Przy `2` tygodnie liczą się od `od_daty`. |
| `niepewne`, `uwaga` | Zajęcia z nieustalonym terminem i dopisek do nich. |
| `odwolane[]` | `zajecia` (id) i `data`. |
| `jednorazowe[]` | `osoba`, `data`, `od`, `do`, `przedmiot`, `sala`. |
| `wolne[]` | Przerwy bez zajęć: `od` i `do`. |
| `notatka` | `tekst` i `zmieniono`. |
| `przystanek` | `stopId` z listy ZTM, `nazwa` i `linie`. Pusta lista oznacza wszystkie linie. |
| `kolej` | `nazwa` i `teraz` (id osoby). |
| `ustawienia` | Godziny, progi, czas dojścia na przystanek, kolory i współrzędne dla pogody. |

Współrzędne `lat` i `lon` zmienisz na razie tylko w pliku.

## Pliki

| Plik | Co robi |
|---|---|
| `panel.py` | Serwer, adresy i token. |
| `ekran.py` | Ekran tabletu, zaprojektowany na 1280×800. |
| `edycja.py` | Strona na telefon. |
| `zrodla.py` | Odjazdy ZTM i pogoda. |
| `kolory.py` | Palety liczone z jednego odcienia. |
| `dane.py` | Plan zajęć, ostrzeżenia i zapis pliku. |
| `Dockerfile`, `compose.yaml` | Obraz i uruchamianie w Dockerze. |
| `test_panel.py` | Testy, uruchamiane przez `python3 -m unittest`. |

## Stary tablet

Ekran używa tylko prostego HTML, CSS i JavaScriptu z myślą o Androidzie 4.4. Działa na Samsungu Galaxy Tab E (SM-T560) z Androidem 7.1.2. Na Androidzie 4.4 nie był sprawdzony.

## W planach

- temperatura i wilgotność pokoju z Arduino po USB (miejsce na ekranie już jest)
- alerty z Zabbixa

## Źródła i licencje

- Odjazdy i lista przystanków: [Otwarte dane ZTM w Gdańsku](https://ckan.multimediagdansk.pl/dataset/tristar)
- Pogoda: [Open-Meteo](https://open-meteo.com/)
- Krój: Google Sans Flex na licencji SIL OFL, jej treść jest w `font/`
- Wygląd nawiązuje do Material 3 Expressive

---

<img src="logo.png" alt="Logo Oakloud" width="48" height="48">

An Oakloud thing.
