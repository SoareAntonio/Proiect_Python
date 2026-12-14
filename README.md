# Discord Weather Bot

Bot de Discord dezvoltat în Python pentru interogarea datelor meteo în timp real, gestionarea preferințelor per utilizator, logarea istoricului de căutări și trimiterea de notificări zilnice automate.

## Funcționalități

- **Vreme curentă și prognoză:** afișarea condițiilor meteo actuale și a prognozei pe 3 zile sub formă de carduri (`Embed`).
- **Preferințe persistente (SQLite):** fiecare utilizator își poate salva un oraș implicit și sistemul de unități preferat (`metric` sau `imperial`).
- **Informații meteo extinse:** indicele de calitate a aerului (AQI), alertele meteo severe active și ora locală cu fusul orar.
- **Istoric și notificări zilnice:** salvarea căutărilor în baza de date, afișarea istoricului personal și abonare la actualizări meteo zilnice (ora 08:00).
- **Tratare completă a erorilor:** mesaje clare pentru orașe invalide, lipsa alertelor active sau erori de conexiune/API.

## Tehnologii utilizate

- **Python 3.10+**
- **`discord.py`** — integrare Discord, slash commands (`app_commands`) și sarcini programate (`ext.tasks`)
- **`aiohttp`** — cereri HTTP asincrone către API fără blocarea event loop-ului
- **`sqlite3`** — stocare locală pentru preferințe, istoric și abonări
- **`python-dotenv`** — încărcarea cheilor secrete din `.env`
- **WeatherAPI** — sursa datelor meteo

## Structura proiectului

```text
discord-weather-bot/
├── bot.py              # Inițializarea botului, comenzile slash și task-ul zilnic
├── weather_api.py      # Clientul asincron pentru WeatherAPI și tratarea erorilor
├── database.py         # Gestionarea bazei de date SQLite (users, query_history, subscriptions)
├── requirements.txt    # Dependențele Python
├── .gitignore          # Exclude fișierele sensibile (.env, venv/, *.db)
└── .env                # Variabilele de mediu (nu este inclus pe GitHub)
```

## Comenzi disponibile

| Comandă | Parametri | Descriere |
| :--- | :--- | :--- |
| `/weather` | `city` *(opțional)* | Afișează vremea curentă pentru orașul specificat sau cel implicit. |
| `/forecast` | `city` *(opțional)* | Afișează prognoza meteo pe următoarele 3 zile. |
| `/setcity` | `city` *(obligatoriu)* | Validează și salvează orașul implicit al utilizatorului. |
| `/setunits` | `unit` (`metric` / `imperial`) | Setează unitățile de măsură preferate (°C, km/h sau °F, mph). |
| `/air` | `city` *(opțional)* | Afișează indicele de calitate a aerului (US-EPA) și poluanții principali. |
| `/alerts` | `city` *(opțional)* | Afișează alertele meteo severe active pentru orașul ales. |
| `/time` | `city` *(opțional)* | Afișează data, ora locală curentă și fusul orar. |
| `/history` | — | Afișează ultimele 10 căutări meteo ale utilizatorului. |
| `/subscribe` | — | Activează notificările zilnice pe canalul curent pentru orașul implicit. |
| `/unsubscribe` | — | Dezactivează notificările meteo zilnice. |

## Instalare și rulare

1. **Clonează repository-ul:**
   ```bash
   git clone [https://github.com/SoareAntonio/Proiect_Python.git](https://github.com/SoareAntonio/Proiect_Python.git)
   cd Proiect_Python
   ```

2. **Creează și activează mediul virtual:**
   ```bash
   python -m venv venv
   # Windows (PowerShell):
   .\venv\Scripts\Activate.ps1
   # Linux / macOS:
   source venv/bin/activate
   ```

3. **Instalează dependențele:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configurează variabilele de mediu:**
   Creează un fișier `.env` în folderul principal cu următorul conținut:
   ```env
   DISCORD_TOKEN=tokenul_botului_discord
   WEATHER_API_KEY=cheia_ta_weatherapi
   GUILD_ID=id_server_test_optional
   ```

5. **Pornește botul:**
   ```bash
   python bot.py
   ```
   Baza de date `weather_bot.db` se creează automat la prima rulare.