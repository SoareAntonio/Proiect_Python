import aiohttp

BASE_URL = "https://api.weatherapi.com/v1"


class WeatherAPIError(Exception):
    """Eroare generală la comunicarea cu API-ul meteo."""
    pass


class CityNotFoundError(WeatherAPIError):
    """Aruncată când orașul introdus nu este găsit de API."""
    pass


class WeatherClient:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.session: aiohttp.ClientSession | None = None

    async def start(self):
        """Pornește sesiunea HTTP asincronă."""
        if self.session is None or self.session.closed:
            timeout = aiohttp.ClientTimeout(total=10)
            self.session = aiohttp.ClientSession(timeout=timeout)

    async def close(self):
        """Închide sesiunea HTTP la oprirea botului."""
        if self.session and not self.session.closed:
            await self.session.close()

    async def _request(self, endpoint: str, params: dict) -> dict:
        """Trimite cererea către WeatherAPI și tratează erorile HTTP/rețea."""
        if self.session is None or self.session.closed:
            await self.start()

        full_params = {"key": self.api_key, **params}
        url = f"{BASE_URL}/{endpoint}"

        try:
            async with self.session.get(url, params=full_params) as response:
                data = await response.json()

                if response.status != 200:
                    error_info = data.get("error", {})
                    error_code = error_info.get("code")
                    error_msg = error_info.get("message", "Eroare necunoscută de la API.")

                    if error_code == 1006:
                        raise CityNotFoundError(f"Orașul nu a fost găsit: {params.get('q')}")
                    if error_code in (1002, 2006, 2007, 2008):
                        raise WeatherAPIError("Cheia API este invalidă sau limita a fost depășită.")

                    raise WeatherAPIError(f"Eroare API ({response.status}): {error_msg}")

                return data

        except (CityNotFoundError, WeatherAPIError):
            raise
        except aiohttp.ClientError:
            raise WeatherAPIError("Nu s-a putut stabili conexiunea cu serverul meteo.")
        except TimeoutError:
            raise WeatherAPIError("Serverul meteo a răspuns prea greu (timeout). Încearcă din nou.")

    async def get_current_weather(self, city: str) -> dict:
        """Returnează datele meteo curente pentru un oraș."""
        return await self._request("current.json", {"q": city, "aqi": "no"})

    async def get_forecast(self, city: str, days: int = 3) -> dict:
        """Returnează prognoza meteo pe următoarele `days` zile."""
        return await self._request(
            "forecast.json",
            {"q": city, "days": days, "aqi": "no", "alerts": "no"},
        )

    async def get_air_quality(self, city: str) -> dict:
        return await self._request("current.json", {"q": city, "aqi": "yes"})

    async def get_alerts(self, city: str) -> dict:
        return await self._request(
            "forecast.json",
            {"q": city, "days": 1, "aqi": "no", "alerts": "yes"},
        )

    async def get_local_time(self, city: str) -> dict:
        return await self._request("timezone.json", {"q": city})