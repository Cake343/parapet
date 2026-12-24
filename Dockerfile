FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PANEL_DANE=/dane/dane.json \
    PANEL_ADRES=ADRES-KOMPUTERA

WORKDIR /app
COPY *.py dane.przyklad.json logo.png ./
COPY font ./font

# Nowy wolumin przejmuje właściciela tego katalogu, więc serwer nie potrzebuje roota.
RUN useradd --uid 1000 --no-create-home panel && install -d -o panel -g panel /dane
USER panel
VOLUME /dane
EXPOSE 8080

# Ctrl+C z terminala: serwer kończy pracę od razu.
STOPSIGNAL SIGINT
HEALTHCHECK --interval=60s --timeout=5s --start-period=5s \
    CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8080/tablet', timeout=4)"]
CMD ["python", "panel.py"]
