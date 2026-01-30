#!/usr/bin/env python3
"""
Sunrise Weather Predictor - Interface en ligne de commande

Application pour prédire les meilleurs levers de soleil basée sur les
conditions météorologiques réelles.

Usage:
    python -m sunrise_predictor "Montreal, Canada"
    python -m sunrise_predictor --lat 45.5017 --lon -73.5673
    python -m sunrise_predictor "Paris, France" --days 7
"""

import argparse
import sys
import locale
from datetime import datetime
from typing import List, Optional

from .weather_api import WeatherAPI, geocode_location, HourlyWeatherData, DailyWeatherData
from .sunrise_scorer import SunriseScorer, SunriseQualityScore, format_score_report
from .moon_phases import get_moon_info, get_moon_emoji


def setup_locale():
    """Configure la locale pour le formatage des dates en français."""
    try:
        locale.setlocale(locale.LC_TIME, 'fr_FR.UTF-8')
    except locale.Error:
        try:
            locale.setlocale(locale.LC_TIME, 'fr_CA.UTF-8')
        except locale.Error:
            pass  # Utilise la locale par défaut


def parse_arguments() -> argparse.Namespace:
    """Parse les arguments de la ligne de commande."""
    parser = argparse.ArgumentParser(
        description="Prédit les meilleurs levers de soleil basés sur les conditions météo réelles.",
        epilog="Exemple: python -m sunrise_predictor 'Montreal, Canada' --days 7"
    )

    # Localisation
    parser.add_argument(
        "location",
        nargs="?",
        help="Nom de la ville ou localisation (ex: 'Montreal, Canada')"
    )
    parser.add_argument(
        "--lat",
        type=float,
        help="Latitude (alternative au nom de lieu)"
    )
    parser.add_argument(
        "--lon",
        type=float,
        help="Longitude (alternative au nom de lieu)"
    )

    # Options
    parser.add_argument(
        "--days",
        type=int,
        default=7,
        choices=range(1, 17),
        metavar="1-16",
        help="Nombre de jours de prévision (défaut: 7)"
    )
    parser.add_argument(
        "--best",
        type=int,
        default=0,
        metavar="N",
        help="Afficher seulement les N meilleurs jours"
    )
    parser.add_argument(
        "--detailed",
        action="store_true",
        help="Afficher les détails de chaque facteur"
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Sortie au format JSON"
    )

    return parser.parse_args()


def get_coordinates(args: argparse.Namespace) -> tuple:
    """
    Obtient les coordonnées géographiques à partir des arguments.

    Returns:
        Tuple (latitude, longitude, nom_du_lieu)
    """
    if args.lat is not None and args.lon is not None:
        return args.lat, args.lon, f"Lat {args.lat}, Lon {args.lon}"

    if not args.location:
        print("Erreur: Vous devez spécifier une localisation ou des coordonnées.")
        print("Exemples:")
        print("  python -m sunrise_predictor 'Montreal, Canada'")
        print("  python -m sunrise_predictor --lat 45.5017 --lon -73.5673")
        sys.exit(1)

    print(f"Recherche de la localisation: {args.location}...")
    geo = geocode_location(args.location)

    if not geo:
        print(f"Erreur: Impossible de trouver la localisation '{args.location}'")
        print("Essayez un nom de ville plus précis (ex: 'Montreal, Quebec, Canada')")
        sys.exit(1)

    location_name = geo["name"]
    if geo.get("admin1"):
        location_name += f", {geo['admin1']}"
    if geo.get("country"):
        location_name += f", {geo['country']}"

    print(f"Localisation trouvée: {location_name}")
    print(f"Coordonnées: {geo['latitude']:.4f}, {geo['longitude']:.4f}")
    print()

    return geo["latitude"], geo["longitude"], location_name


def analyze_sunrise(
    api: WeatherAPI,
    scorer: SunriseScorer,
    latitude: float,
    longitude: float,
    forecast_days: int
) -> List[SunriseQualityScore]:
    """
    Analyse les levers de soleil pour les prochains jours.

    Returns:
        Liste des scores de qualité pour chaque jour
    """
    # Récupérer les données météo
    print(f"Récupération des données météo pour les {forecast_days} prochains jours...")
    raw_data = api.get_forecast(latitude, longitude, forecast_days)

    # Parser les données
    hourly_data = api.parse_hourly_data(raw_data)
    daily_data = api.parse_daily_data(raw_data)

    if not hourly_data or not daily_data:
        print("Erreur: Impossible de récupérer les données météo.")
        sys.exit(1)

    print(f"Données récupérées: {len(hourly_data)} heures, {len(daily_data)} jours")
    print()

    # Calculer le score pour chaque lever de soleil
    scores = []
    for day in daily_data:
        if not day.sunrise:
            continue

        # Trouver les données météo pour l'heure du lever
        sunrise_weather = api.get_weather_at_time(hourly_data, day.sunrise)

        if sunrise_weather:
            score = scorer.calculate_total_score(sunrise_weather, day, day.sunrise)
            scores.append(score)

    return scores


def print_summary(scores: List[SunriseQualityScore], location_name: str):
    """Affiche un résumé des prévisions."""
    print("=" * 70)
    print(f"  PREDICTIONS DES LEVERS DE SOLEIL - {location_name}")
    print("=" * 70)
    print()

    # Tableau récapitulatif
    print(f"{'Date':<20} {'Heure':<8} {'Score':<10} {'Qualité':<12} {'Lune':<20}")
    print("-" * 70)

    for score in scores:
        date_str = score.date.strftime("%a %d %b")
        time_str = score.sunrise_time.strftime("%H:%M") if score.sunrise_time else "N/A"
        score_str = f"{score.total_score:.0f}/100"
        moon_str = ""
        if score.moon_info:
            emoji = get_moon_emoji(score.moon_info.phase)
            moon_str = f"{emoji} {score.moon_info.illumination:.0f}%"

        print(f"{date_str:<20} {time_str:<8} {score_str:<10} {score.quality_rating:<12} {moon_str:<20}")

    print("-" * 70)


def print_best_days(scores: List[SunriseQualityScore], n: int, detailed: bool):
    """Affiche les N meilleurs jours."""
    sorted_scores = sorted(scores, key=lambda x: x.total_score, reverse=True)
    best = sorted_scores[:n]

    print()
    print(f"LES {n} MEILLEURS JOURS POUR UN LEVER DE SOLEIL:")
    print("=" * 70)

    for i, score in enumerate(best, 1):
        print(f"\n#{i} - {score.date.strftime('%A %d %B %Y')}")
        print(format_score_report(score, detailed=detailed))


def print_detailed_forecast(scores: List[SunriseQualityScore], detailed: bool):
    """Affiche les prévisions détaillées pour chaque jour."""
    print()
    print("PREVISIONS DETAILLEES:")
    print("=" * 70)

    for score in scores:
        print()
        print(format_score_report(score, detailed=detailed))


def output_json(scores: List[SunriseQualityScore], location_name: str):
    """Affiche les résultats au format JSON."""
    import json

    output = {
        "location": location_name,
        "generated_at": datetime.now().isoformat(),
        "forecasts": []
    }

    for score in scores:
        forecast = {
            "date": score.date.isoformat(),
            "sunrise_time": score.sunrise_time.isoformat() if score.sunrise_time else None,
            "total_score": round(score.total_score, 1),
            "quality_rating": score.quality_rating,
            "recommendation": score.recommendation,
            "moon": {
                "phase": score.moon_info.phase_name if score.moon_info else None,
                "illumination": round(score.moon_info.illumination, 1) if score.moon_info else None,
            },
            "components": [
                {
                    "name": c.name,
                    "score": round(c.score, 1),
                    "weight": c.weight,
                    "explanation": c.explanation,
                    "raw_value": c.raw_value
                }
                for c in score.components
            ]
        }
        output["forecasts"].append(forecast)

    print(json.dumps(output, ensure_ascii=False, indent=2))


def main():
    """Point d'entrée principal de l'application."""
    setup_locale()
    args = parse_arguments()

    # Obtenir les coordonnées
    latitude, longitude, location_name = get_coordinates(args)

    # Initialiser les composants
    api = WeatherAPI()
    scorer = SunriseScorer()

    try:
        # Analyser les levers de soleil
        scores = analyze_sunrise(api, scorer, latitude, longitude, args.days)

        if not scores:
            print("Erreur: Aucune prévision disponible.")
            sys.exit(1)

        # Afficher les résultats
        if args.json:
            output_json(scores, location_name)
        else:
            print_summary(scores, location_name)

            if args.best > 0:
                print_best_days(scores, min(args.best, len(scores)), args.detailed)
            elif args.detailed:
                print_detailed_forecast(scores, detailed=True)

            # Toujours montrer le meilleur jour
            if not args.best and not args.detailed:
                best_score = max(scores, key=lambda x: x.total_score)
                print()
                print("MEILLEUR JOUR:")
                print(format_score_report(best_score, detailed=True))

    except Exception as e:
        print(f"Erreur: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
