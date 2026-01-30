"""
Module pour récupérer les données météorologiques via l'API Open-Meteo.

Open-Meteo est une API météo gratuite et open-source qui ne nécessite pas de clé API.
Documentation: https://open-meteo.com/en/docs
"""

import requests
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass


@dataclass
class HourlyWeatherData:
    """Données météo pour une heure spécifique."""
    time: datetime
    temperature: float  # °C
    humidity: float  # %
    cloud_cover: float  # %
    cloud_cover_low: float  # %
    cloud_cover_mid: float  # %
    cloud_cover_high: float  # %
    visibility: float  # mètres
    precipitation: float  # mm
    precipitation_probability: float  # %
    wind_speed: float  # km/h
    wind_gusts: float  # km/h
    pressure: float  # hPa
    dew_point: float  # °C


@dataclass
class DailyWeatherData:
    """Données météo journalières avec heures de lever/coucher de soleil."""
    date: datetime
    sunrise: datetime
    sunset: datetime
    temperature_max: float
    temperature_min: float
    precipitation_sum: float
    precipitation_hours: float
    wind_speed_max: float
    uv_index_max: float


class WeatherAPI:
    """Client pour l'API Open-Meteo."""

    BASE_URL = "https://api.open-meteo.com/v1/forecast"

    # Paramètres horaires à récupérer pour l'analyse des levers de soleil
    HOURLY_PARAMS = [
        "temperature_2m",
        "relative_humidity_2m",
        "dew_point_2m",
        "precipitation",
        "precipitation_probability",
        "cloud_cover",
        "cloud_cover_low",
        "cloud_cover_mid",
        "cloud_cover_high",
        "visibility",
        "wind_speed_10m",
        "wind_gusts_10m",
        "surface_pressure",
    ]

    # Paramètres journaliers
    DAILY_PARAMS = [
        "sunrise",
        "sunset",
        "temperature_2m_max",
        "temperature_2m_min",
        "precipitation_sum",
        "precipitation_hours",
        "wind_speed_10m_max",
        "uv_index_max",
    ]

    def __init__(self, timeout: int = 30):
        """
        Initialise le client API.

        Args:
            timeout: Timeout pour les requêtes HTTP en secondes
        """
        self.timeout = timeout
        self.session = requests.Session()

    def get_forecast(
        self,
        latitude: float,
        longitude: float,
        forecast_days: int = 7,
        timezone: str = "auto"
    ) -> Dict[str, Any]:
        """
        Récupère les prévisions météo pour une localisation.

        Args:
            latitude: Latitude de la localisation
            longitude: Longitude de la localisation
            forecast_days: Nombre de jours de prévision (1-16)
            timezone: Fuseau horaire (auto pour détection automatique)

        Returns:
            Dictionnaire contenant les données météo brutes

        Raises:
            requests.RequestException: En cas d'erreur de requête
            ValueError: Si les coordonnées sont invalides
        """
        if not (-90 <= latitude <= 90):
            raise ValueError(f"Latitude invalide: {latitude}. Doit être entre -90 et 90.")
        if not (-180 <= longitude <= 180):
            raise ValueError(f"Longitude invalide: {longitude}. Doit être entre -180 et 180.")
        if not (1 <= forecast_days <= 16):
            raise ValueError(f"forecast_days invalide: {forecast_days}. Doit être entre 1 et 16.")

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "hourly": ",".join(self.HOURLY_PARAMS),
            "daily": ",".join(self.DAILY_PARAMS),
            "forecast_days": forecast_days,
            "timezone": timezone,
        }

        response = self.session.get(
            self.BASE_URL,
            params=params,
            timeout=self.timeout
        )
        response.raise_for_status()

        return response.json()

    def parse_hourly_data(self, raw_data: Dict[str, Any]) -> List[HourlyWeatherData]:
        """
        Parse les données horaires brutes en objets structurés.

        Args:
            raw_data: Données brutes de l'API

        Returns:
            Liste d'objets HourlyWeatherData
        """
        hourly = raw_data.get("hourly", {})
        times = hourly.get("time", [])

        result = []
        for i, time_str in enumerate(times):
            try:
                data = HourlyWeatherData(
                    time=datetime.fromisoformat(time_str),
                    temperature=hourly.get("temperature_2m", [None])[i] or 0,
                    humidity=hourly.get("relative_humidity_2m", [None])[i] or 0,
                    cloud_cover=hourly.get("cloud_cover", [None])[i] or 0,
                    cloud_cover_low=hourly.get("cloud_cover_low", [None])[i] or 0,
                    cloud_cover_mid=hourly.get("cloud_cover_mid", [None])[i] or 0,
                    cloud_cover_high=hourly.get("cloud_cover_high", [None])[i] or 0,
                    visibility=hourly.get("visibility", [None])[i] or 0,
                    precipitation=hourly.get("precipitation", [None])[i] or 0,
                    precipitation_probability=hourly.get("precipitation_probability", [None])[i] or 0,
                    wind_speed=hourly.get("wind_speed_10m", [None])[i] or 0,
                    wind_gusts=hourly.get("wind_gusts_10m", [None])[i] or 0,
                    pressure=hourly.get("surface_pressure", [None])[i] or 0,
                    dew_point=hourly.get("dew_point_2m", [None])[i] or 0,
                )
                result.append(data)
            except (IndexError, TypeError):
                continue

        return result

    def parse_daily_data(self, raw_data: Dict[str, Any]) -> List[DailyWeatherData]:
        """
        Parse les données journalières brutes en objets structurés.

        Args:
            raw_data: Données brutes de l'API

        Returns:
            Liste d'objets DailyWeatherData
        """
        daily = raw_data.get("daily", {})
        times = daily.get("time", [])

        result = []
        for i, time_str in enumerate(times):
            try:
                sunrise_str = daily.get("sunrise", [None])[i]
                sunset_str = daily.get("sunset", [None])[i]

                data = DailyWeatherData(
                    date=datetime.fromisoformat(time_str),
                    sunrise=datetime.fromisoformat(sunrise_str) if sunrise_str else None,
                    sunset=datetime.fromisoformat(sunset_str) if sunset_str else None,
                    temperature_max=daily.get("temperature_2m_max", [None])[i] or 0,
                    temperature_min=daily.get("temperature_2m_min", [None])[i] or 0,
                    precipitation_sum=daily.get("precipitation_sum", [None])[i] or 0,
                    precipitation_hours=daily.get("precipitation_hours", [None])[i] or 0,
                    wind_speed_max=daily.get("wind_speed_10m_max", [None])[i] or 0,
                    uv_index_max=daily.get("uv_index_max", [None])[i] or 0,
                )
                result.append(data)
            except (IndexError, TypeError):
                continue

        return result

    def get_weather_at_time(
        self,
        hourly_data: List[HourlyWeatherData],
        target_time: datetime
    ) -> Optional[HourlyWeatherData]:
        """
        Trouve les données météo pour une heure spécifique.

        Args:
            hourly_data: Liste des données horaires
            target_time: Heure cible

        Returns:
            Données météo pour l'heure la plus proche, ou None si non trouvé
        """
        if not hourly_data:
            return None

        # Trouve l'heure la plus proche
        closest = min(
            hourly_data,
            key=lambda x: abs((x.time - target_time).total_seconds())
        )

        # Vérifie que l'écart n'est pas trop grand (max 30 minutes)
        if abs((closest.time - target_time).total_seconds()) > 1800:
            return None

        return closest

    def get_sunrise_window_weather(
        self,
        hourly_data: List[HourlyWeatherData],
        sunrise_time: datetime,
        window_hours: float = 1.0
    ) -> List[HourlyWeatherData]:
        """
        Récupère les données météo autour de l'heure du lever de soleil.

        La "golden hour" photographique s'étend généralement de 30 minutes
        avant le lever jusqu'à 30-60 minutes après.

        Args:
            hourly_data: Liste des données horaires
            sunrise_time: Heure du lever de soleil
            window_hours: Fenêtre temporelle en heures (avant et après)

        Returns:
            Liste des données météo dans la fenêtre
        """
        window_start = sunrise_time - timedelta(hours=window_hours)
        window_end = sunrise_time + timedelta(hours=window_hours)

        return [
            data for data in hourly_data
            if window_start <= data.time <= window_end
        ]


def geocode_location(location_name: str) -> Optional[Dict[str, Any]]:
    """
    Convertit un nom de lieu en coordonnées géographiques via Open-Meteo Geocoding API.

    Args:
        location_name: Nom du lieu (ville, adresse, etc.)

    Returns:
        Dictionnaire avec latitude, longitude, nom, pays, etc.
        None si le lieu n'est pas trouvé
    """
    url = "https://geocoding-api.open-meteo.com/v1/search"
    params = {
        "name": location_name,
        "count": 1,
        "language": "fr",
        "format": "json"
    }

    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()

        results = data.get("results", [])
        if results:
            result = results[0]
            return {
                "name": result.get("name"),
                "latitude": result.get("latitude"),
                "longitude": result.get("longitude"),
                "country": result.get("country"),
                "admin1": result.get("admin1"),  # Province/État
                "timezone": result.get("timezone"),
            }
    except requests.RequestException:
        pass

    return None
