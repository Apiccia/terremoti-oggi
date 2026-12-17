# Terremoti Oggi

Sito statico con le ultime scosse in Italia, in ora italiana, per regione e provincia.

- Indirizzo: https://apiccia.github.io/terremoti-oggi/
- Le pagine si rifanno da sole ogni ora con GitHub Actions (`.github/workflows/aggiorna.yml`), lanciando `strumenti/genera.py`.
- Dati: [INGV – Istituto Nazionale di Geofisica e Vulcanologia](https://terremoti.ingv.it/), licenza [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.it), rielaborati (ora italiana, province, conteggi).
- Confini delle mappe: [Natural Earth](https://www.naturalearthdata.com/) (pubblico dominio).
- Sito non ufficiale, non collegato all'INGV. In caso di emergenza chiama il 112.

Per scriverci apri una segnalazione nella sezione «Issues» (è pubblica: non scrivere dati personali).

## Provarlo sul proprio computer
```
python -I strumenti/genera.py          # scarica gli ultimi 90 giorni e crea la cartella sito/
python -I strumenti/genera.py --locale # usa l'ultimo file già scaricato in dati/
```
