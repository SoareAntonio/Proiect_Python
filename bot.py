import datetime
import os
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands, tasks
from dotenv import load_dotenv

from database import Database
from weather_api import WeatherClient, CityNotFoundError, WeatherAPIError

load_dotenv()
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
WEATHER_API_KEY = os.getenv("WEATHER_API_KEY")
GUILD_ID = os.getenv("GUILD_ID")


class WeatherBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents=intents)
        self.weather_client = WeatherClient(WEATHER_API_KEY)
        self.db = Database("weather_bot.db")

    async def setup_hook(self):
        """Rulează o singură dată la pornirea botului, înainte de conectare."""
        await self.weather_client.start()

        # Sincronizăm comenzile slash
        if GUILD_ID:
            guild = discord.Object(id=int(GUILD_ID))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
            print(f"Comenzile slash au fost sincronizate pe serverul de test ({GUILD_ID}).")
        else:
            await self.tree.sync()
            print("Comenzile slash au fost sincronizate global.")

    async def close(self):
        """Curățăm resursele la oprirea botului."""
        await self.weather_client.close()
        await super().close()


bot = WeatherBot()

def resolve_city_and_units(user_id: int, city: Optional[str]) -> tuple[Optional[str], str]:
    """Determină orașul țintă cel dat sau cel implicit și unitățile utilizatorului."""
    settings = bot.db.get_user_settings(user_id)
    target_city = city.strip() if city and city.strip() else settings["default_city"]
    units = settings["units"] or "metric"
    return target_city, units

@bot.event
async def on_ready():
    print(f"Bot conectat cu succes ca: {bot.user} (ID: {bot.user.id})")
    if not daily_weather_task.is_running():
        daily_weather_task.start()

# comanda: /setcity 
@bot.tree.command(name="setcity", description="Setează orașul tău implicit pentru comenzile meteo.")
@app_commands.describe(city="Numele orașului implicit (ex: Iasi, Bucuresti, Londra)")
async def setcity(interaction: discord.Interaction, city: str):
    await interaction.response.defer(ephemeral=True)

    # validăm orașul prin API înainte să îl salvăm în baza de date
    try:
        data = await bot.weather_client.get_current_weather(city)
    except CityNotFoundError:
        await interaction.followup.send(
            f"Nu am găsit orașul **`{city}`**. Verifică ortografia și încearcă din nou.",
            ephemeral=True,
        )
        return
    except WeatherAPIError as e:
        await interaction.followup.send(f"A apărut o problemă la validarea orașului: {e}", ephemeral=True)
        return

    location = data["location"]
    canonical_city = f"{location['name']}, {location['country']}"
    bot.db.set_default_city(interaction.user.id, canonical_city)

    await interaction.followup.send(
        f"Orașul tău implicit a fost setat la **`{canonical_city}`**. "
        f"Acum poți folosi `/weather` și `/forecast` fără să mai scrii orașul.",
        ephemeral=True,
    )


# comanda: /setunits 
@bot.tree.command(name="setunits", description="Setează unitățile de măsură preferate.")
@app_commands.describe(unit="Alege sistemul de unități (metric sau imperial)")
@app_commands.choices(
    unit=[
        app_commands.Choice(name="Metric (°C, km/h, km)", value="metric"),
        app_commands.Choice(name="Imperial (°F, mph, mi)", value="imperial"),
    ]
)
async def setunits(interaction: discord.Interaction, unit: app_commands.Choice[str]):
    bot.db.set_units(interaction.user.id, unit.value)
    await interaction.response.send_message(
        f"Unitățile tale preferate au fost setate la **{unit.name}**.",
        ephemeral=True,
    )

# comanda1: /weather 
@bot.tree.command(name="weather", description="Afișează vremea curentă pentru un oraș.")
@app_commands.describe(city="Numele orașului (opțional dacă ai setat un oraș cu /setcity)")
async def weather(interaction: discord.Interaction, city: Optional[str] = None):
    target_city, units = resolve_city_and_units(interaction.user.id, city)

    if not target_city:
        await interaction.response.send_message(
            "Nu ai specificat niciun oraș și nu ai un oraș implicit setat. "
            "Folosește `/weather city:<oraș>` sau setează unul cu `/setcity`.",
            ephemeral=True,
        )
        return
    
    await interaction.response.defer()

    try:
        data = await bot.weather_client.get_current_weather(target_city)
    except CityNotFoundError:
        await interaction.followup.send(
            f"Nu am găsit orașul **`{target_city}`**. Verifică ortografia și încearcă din nou.",
            ephemeral=True,
        )
        return
    except WeatherAPIError as e:
        await interaction.followup.send(f"A apărut o problemă: {e}", ephemeral=True)
        return

    location = data["location"]
    bot.db.log_query(interaction.user.id, "/weather", f"{location['name']}, {location['country']}")

    current = data["current"]
    condition = current["condition"]

    if units == "imperial":
        temp_str = f"{current['temp_f']} °F"
        feels_str = f"{current['feelslike_f']} °F"
        wind_str = f"{current['wind_mph']} mph"
        pressure_str = f"{current['pressure_in']} inHg"
        vis_str = f"{current['vis_miles']} mi"
    else:
        temp_str = f"{current['temp_c']} °C"
        feels_str = f"{current['feelslike_c']} °C"
        wind_str = f"{current['wind_kph']} km/h"
        pressure_str = f"{current['pressure_mb']} mb"
        vis_str = f"{current['vis_km']} km"
    
    embed = discord.Embed(
        title=f"Vremea curentă în {location['name']}, {location['country']}",
        description=f"**{condition['text']}**",
        color=discord.Color.blue(),
    )

    # pentru iconița
    icon_url = condition.get("icon", "")
    if icon_url:
        embed.set_thumbnail(url=f"https:{icon_url}")

    embed.add_field(name="Temperatură", value=temp_str, inline=True)
    embed.add_field(name="Resimțită", value=feels_str, inline=True)
    embed.add_field(name="Umiditate", value=f"{current['humidity']}%", inline=True)
    embed.add_field(name="Vânt", value=wind_str, inline=True)
    embed.add_field(name="Presiune", value=pressure_str, inline=True)
    embed.add_field(name="Vizibilitate", value=vis_str, inline=True)

    embed.set_footer(text=f"Ora locală: {location['localtime']} - Unități: {units} - Sursa: WeatherAPI")

    await interaction.followup.send(embed=embed)


# comanda 2: /forecast 
@bot.tree.command(name="forecast", description="Afișează prognoza meteo pe următoarele 3 zile pentru un oraș sau cel implicit.")
@app_commands.describe(city="Numele orașului (opțional dacă ai setat un oraș cu /setcity)")
async def forecast(interaction: discord.Interaction, city: Optional[str] = None):
    target_city, units = resolve_city_and_units(interaction.user.id, city)

    if not target_city:
        await interaction.response.send_message(
            "Nu ai specificat niciun oraș și nu ai un oraș implicit setat. "
            "Folosește `/forecast city:<oraș>` sau setează unul cu `/setcity`.",
            ephemeral=True,
        )
        return
    
    await interaction.response.defer()

    try:
        data = await bot.weather_client.get_forecast(target_city, days=3)
    except CityNotFoundError:
        await interaction.followup.send(
            f"Nu am găsit orașul **`{target_city}`**. Verifică ortografia și încearcă din nou.",
            ephemeral=True,
        )
        return
    except WeatherAPIError as e:
        await interaction.followup.send(f"A apărut o problemă: {e}", ephemeral=True)
        return

    location = data["location"]
    bot.db.log_query(interaction.user.id, "/forecast", f"{location['name']}, {location['country']}")

    forecast_days = data["forecast"]["forecastday"]

    embed = discord.Embed(
        title=f"Prognoza pe 3 zile — {location['name']}, {location['country']}",
        color=discord.Color.teal(),
    )

    for day_entry in forecast_days:
        date_str = day_entry["date"]
        day = day_entry["day"]
        condition_text = day["condition"]["text"]

        if units == "imperial":
            min_max_str = f"{day['mintemp_f']} °F / {day['maxtemp_f']} °F"
            wind_str = f"{day['maxwind_mph']} mph"
        else:
            min_max_str = f"{day['mintemp_c']} °C / {day['maxtemp_c']} °C"
            wind_str = f"{day['maxwind_kph']} km/h"

        field_value = (
            f"**Condiții:** {condition_text}\n"
            f"**Min / Max:** {min_max_str}\n"
            f"**Șanse ploaie:** {day['daily_chance_of_rain']}%  "
            f"**Vânt max:** {wind_str}"
        )
        embed.add_field(name=f"{date_str}", value=field_value, inline=False)

    embed.set_footer(text=f"Unități: {units} - Sursa: WeatherAPI")

    await interaction.followup.send(embed=embed)

# /air 
@bot.tree.command(name="air", description="Afișează indicele de calitate a aerului (AQI) pentru un oraș.")
@app_commands.describe(city="Numele orașului (opțional dacă ai setat un oraș cu /setcity)")
async def air(interaction: discord.Interaction, city: Optional[str] = None):
    target_city, _ = resolve_city_and_units(interaction.user.id, city)

    if not target_city:
        await interaction.response.send_message(
            "Nu ai specificat niciun oraș și nu ai un oraș implicit setat. "
            "Folosește `/air city:<oraș>` sau `/setcity`.",
            ephemeral=True,
        )
        return

    await interaction.response.defer()

    try:
        data = await bot.weather_client.get_air_quality(target_city)
    except CityNotFoundError:
        await interaction.followup.send(f"Nu am găsit orașul **`{target_city}`**.")
        return
    except WeatherAPIError as e:
        await interaction.followup.send(f"A apărut o problemă: {e}")
        return

    location = data["location"]
    bot.db.log_query(interaction.user.id, "/air", f"{location['name']}, {location['country']}")

    aqi = data.get("current", {}).get("air_quality")

    if not aqi:
        await interaction.followup.send(f"Nu există date despre calitatea aerului pentru **{location['name']}**.")
        return

    embed = discord.Embed(
        title=f"Calitatea aerului — {location['name']}, {location['country']}",
        color=discord.Color.green(),
    )
    embed.add_field(name="Indice US-EPA (1-6)", value=str(aqi.get("us-epa-index", "N/A")), inline=True)
    embed.add_field(name="PM2.5", value=f"{aqi.get('pm2_5', 'N/A')} µg/m³", inline=True)
    embed.add_field(name="PM10", value=f"{aqi.get('pm10', 'N/A')} µg/m³", inline=True)
    embed.add_field(name="Ozon (O3)", value=f"{aqi.get('o3', 'N/A')} µg/m³", inline=True)
    embed.add_field(name="NO2", value=f"{aqi.get('no2', 'N/A')} µg/m³", inline=True)
    embed.add_field(name="CO", value=f"{aqi.get('co', 'N/A')} µg/m³", inline=True)
    embed.set_footer(text="Sursa: WeatherAPI")

    await interaction.followup.send(embed=embed)


# /alerts 
@bot.tree.command(name="alerts", description="Afișează alertele meteo severe active pentru un oraș.")
@app_commands.describe(city="Numele orașului (opțional dacă ai setat un oraș cu /setcity)")
async def alerts(interaction: discord.Interaction, city: Optional[str] = None):
    target_city, _ = resolve_city_and_units(interaction.user.id, city)

    if not target_city:
        await interaction.response.send_message(
            "Nu ai specificat niciun oraș și nu ai un oraș implicit setat. "
            "Folosește `/alerts city:<oraș>` sau `/setcity`.",
            ephemeral=True,
        )
        return

    await interaction.response.defer()

    try:
        data = await bot.weather_client.get_alerts(target_city)
    except CityNotFoundError:
        await interaction.followup.send(f"Nu am găsit orașul **`{target_city}`**.")
        return
    except WeatherAPIError as e:
        await interaction.followup.send(f"A apărut o problemă: {e}")
        return

    location = data["location"]
    bot.db.log_query(interaction.user.id, "/alerts", f"{location['name']}, {location['country']}")

    alert_list = data.get("alerts", {}).get("alert", [])

    if not alert_list:
        embed = discord.Embed(
            title=f"Alerte meteo — {location['name']}, {location['country']}",
            description="Nu există alerte meteo severe active în acest moment.",
            color=discord.Color.green(),
        )
        await interaction.followup.send(embed=embed)
        return

    embed = discord.Embed(
        title=f"Alerte meteo — {location['name']}, {location['country']}",
        color=discord.Color.red(),
    )

    for item in alert_list[:3]:
        titlu = item.get("event") or item.get("headline") or "Alertă meteo"
        descriere = item.get("desc") or "Fără descriere."

        embed.add_field(name=titlu[:250], value=descriere[:500], inline=False)

    embed.set_footer(text="Sursa: WeatherAPI")
    await interaction.followup.send(embed=embed)


# /time 
@bot.tree.command(name="time", description="Afișează ora locală curentă pentru un oraș.")
@app_commands.describe(city="Numele orașului (opțional dacă ai setat un oraș cu /setcity)")
async def local_time(interaction: discord.Interaction, city: Optional[str] = None):
    target_city, _ = resolve_city_and_units(interaction.user.id, city)

    if not target_city:
        await interaction.response.send_message(
            "Nu ai specificat niciun oraș și nu ai un oraș implicit setat. "
            "Folosește `/time city:<oraș>` sau `/setcity`.",
            ephemeral=True,
        )
        return

    await interaction.response.defer()

    try:
        data = await bot.weather_client.get_local_time(target_city)
    except CityNotFoundError:
        await interaction.followup.send(f"Nu am găsit orașul **`{target_city}`**.")
        return
    except WeatherAPIError as e:
        await interaction.followup.send(f"A apărut o problemă: {e}")
        return

    location = data["location"]
    bot.db.log_query(interaction.user.id, "/time", f"{location['name']}, {location['country']}")

    embed = discord.Embed(
        title=f"Ora locală — {location['name']}, {location['country']}",
        color=discord.Color.blue(),
    )
    embed.add_field(name="Data și ora", value=location.get("localtime", "N/A"), inline=True)
    embed.add_field(name="Fus orar", value=location.get("tz_id", "N/A"), inline=True)
    embed.set_footer(text="Sursa: WeatherAPI")

    await interaction.followup.send(embed=embed)

# /history 
@bot.tree.command(name="history", description="Afișează istoricul ultimelor tale căutări meteo.")
async def history(interaction: discord.Interaction):
    entries = bot.db.get_user_history(interaction.user.id, limit=10)

    if not entries:
        await interaction.response.send_message(
            "Nu ai încă nicio căutare salvată în istoric.",
            ephemeral=True,
        )
        return

    lines = [
        f"**{i}.** `{item['command']}` — **{item['city']}** ({item['queried_at']})"
        for i, item in enumerate(entries, start=1)
    ]

    embed = discord.Embed(
        title="Istoricul căutărilor tale (ultimele 10)",
        description="\n".join(lines),
        color=discord.Color.blue(),
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)


# /subscribe 
@bot.tree.command(name="subscribe", description="Abonează-te la notificări meteo zilnice pentru orașul tău implicit.")
async def subscribe(interaction: discord.Interaction):
    settings = bot.db.get_user_settings(interaction.user.id)

    if not settings["default_city"]:
        await interaction.response.send_message(
            "Trebuie să setezi mai întâi un oraș implicit cu `/setcity` înainte să te abonezi.",
            ephemeral=True,
        )
        return

    bot.db.add_subscription(interaction.user.id, interaction.channel_id)
    await interaction.response.send_message(
        f"Te-ai abonat la notificările zilnice la ora 08:00 pentru **`{settings['default_city']}`** pe acest canal.",
        ephemeral=True,
    )

# /unsubscribe 
@bot.tree.command(name="unsubscribe", description="Oprește notificările meteo zilnice.")
async def unsubscribe(interaction: discord.Interaction):
    removed = bot.db.remove_subscription(interaction.user.id)

    if removed:
        await interaction.response.send_message(
            "Te-ai dezabonat de la notificările meteo zilnice.",
            ephemeral=True,
        )
    else:
        await interaction.response.send_message(
            "Nu erai abonat la notificările zilnice.",
            ephemeral=True,
        )


LOCAL_TZ = datetime.datetime.now().astimezone().tzinfo

@tasks.loop(time=datetime.time(hour=8, minute=0, tzinfo=LOCAL_TZ))
async def daily_weather_task():
    subscribers = bot.db.get_all_subscribers()

    for sub in subscribers:
        channel = bot.get_channel(sub["channel_id"])
        if channel is None:
            try:
                channel = await bot.fetch_channel(sub["channel_id"])
            except discord.DiscordException:
                continue

        try:
            data = await bot.weather_client.get_current_weather(sub["default_city"])
        except WeatherAPIError:
            continue

        location = data["location"]
        current = data["current"]
        condition = current["condition"]

        if sub["units"] == "imperial":
            temp_str = f"{current['temp_f']} °F"
            wind_str = f"{current['wind_mph']} mph"
        else:
            temp_str = f"{current['temp_c']} °C"
            wind_str = f"{current['wind_kph']} km/h"

        embed = discord.Embed(
            title=f"Vremea zilnică — {location['name']}, {location['country']}",
            description=f"**{condition['text']}**",
            color=discord.Color.gold(),
        )
        embed.add_field(name="Temperatură", value=temp_str, inline=True)
        embed.add_field(name="Umiditate", value=f"{current['humidity']}%", inline=True)
        embed.add_field(name="Vânt", value=wind_str, inline=True)
        embed.set_footer(text="Folosește /unsubscribe pentru a opri notificările • WeatherAPI")

        try:
            await channel.send(content=f"<@{sub['user_id']}>", embed=embed)
        except discord.DiscordException:
            continue

if __name__ == "__main__":
    if not DISCORD_TOKEN or not WEATHER_API_KEY:
        raise RuntimeError("Lipsesc DISCORD_TOKEN sau WEATHER_API_KEY din fișierul .env")
    bot.run(DISCORD_TOKEN)