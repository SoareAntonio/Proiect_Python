import os
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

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


@bot.event
async def on_ready():
    print(f"Bot conectat cu succes ca: {bot.user} (ID: {bot.user.id})")


# comanda1: /weather 
@bot.tree.command(name="weather", description="Afișează vremea curentă pentru un oraș.")
@app_commands.describe(city="Numele orașului (ex: London, Bucharest, Iasi)")
async def weather(interaction: discord.Interaction, city: str):
    await interaction.response.defer()

    try:
        data = await bot.weather_client.get_current_weather(city)
    except CityNotFoundError:
        await interaction.followup.send(
            f"Nu am găsit orașul **`{city}`**. Verifică ortografia și încearcă din nou.",
            ephemeral=True,
        )
        return
    except WeatherAPIError as e:
        await interaction.followup.send(f"A apărut o problemă: {e}", ephemeral=True)
        return

    location = data["location"]
    current = data["current"]
    condition = current["condition"]

    embed = discord.Embed(
        title=f"Vremea curentă în {location['name']}, {location['country']}",
        description=f"**{condition['text']}**",
        color=discord.Color.blue(),
    )

    # pentru iconița "
    icon_url = condition.get("icon", "")
    if icon_url:
        embed.set_thumbnail(url=f"https:{icon_url}")

    embed.add_field(name="Temperatură", value=f"{current['temp_c']} °C", inline=True)
    embed.add_field(name="Resimțită", value=f"{current['feelslike_c']} °C", inline=True)
    embed.add_field(name="Umiditate", value=f"{current['humidity']}%", inline=True)
    embed.add_field(
        name="Vânt",
        value=f"{current['wind_kph']} km/h",
        inline=True,
    )
    embed.add_field(name="Presiune", value=f"{current['pressure_mb']} mb", inline=True)
    embed.add_field(name="Vizibilitate", value=f"{current['vis_km']} km", inline=True)

    embed.set_footer(text=f"Ora locală: {location['localtime']} - Sursa: WeatherAPI")

    await interaction.followup.send(embed=embed)


# comanda 2: /forecast 
@bot.tree.command(name="forecast", description="Afișează prognoza meteo pe următoarele 3 zile.")
@app_commands.describe(city="Numele orașului (ex: Londra, Bucuresti, Iasi)")
async def forecast(interaction: discord.Interaction, city: str):
    await interaction.response.defer()

    try:
        data = await bot.weather_client.get_forecast(city, days=3)
    except CityNotFoundError:
        await interaction.followup.send(
            f"Nu am găsit orașul **`{city}`**. Verifică ortografia și încearcă din nou.",
            ephemeral=True,
        )
        return
    except WeatherAPIError as e:
        await interaction.followup.send(f"A apărut o problemă: {e}", ephemeral=True)
        return

    location = data["location"]
    forecast_days = data["forecast"]["forecastday"]

    embed = discord.Embed(
        title=f"Prognoza pe 3 zile — {location['name']}, {location['country']}",
        color=discord.Color.teal(),
    )

    for day_entry in forecast_days:
        date_str = day_entry["date"]
        day = day_entry["day"]
        condition_text = day["condition"]["text"]

        field_value = (
            f"**Condiții:** {condition_text}\n"
            f"**Min / Max:** {day['mintemp_c']} °C / {day['maxtemp_c']} °C\n"
            f"**Șanse ploaie:** {day['daily_chance_of_rain']}% | "
            f"**Vânt max:** {day['maxwind_kph']} km/h"
        )
        embed.add_field(name=f"📅 {date_str}", value=field_value, inline=False)

    embed.set_footer(text="Sursa: WeatherAPI")

    await interaction.followup.send(embed=embed)


if __name__ == "__main__":
    if not DISCORD_TOKEN or not WEATHER_API_KEY:
        raise RuntimeError("Lipsesc DISCORD_TOKEN sau WEATHER_API_KEY din fișierul .env")
    bot.run(DISCORD_TOKEN)