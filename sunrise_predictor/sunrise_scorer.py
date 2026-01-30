"""
Module principal pour calculer le score de qualité des levers de soleil.

Ce module combine tous les paramètres météorologiques et astronomiques pour
prédire la qualité d'un lever de soleil. L'algorithme est basé sur des
critères scientifiques et photographiques reconnus.

Facteurs considérés:
1. Couverture nuageuse (type et quantité)
2. Humidité relative
3. Visibilité
4. Précipitations
5. Vent
6. Pression atmosphérique
7. Phase lunaire
8. Saison

Références scientifiques:
- Les nuages hauts (cirrus, altocumulus) réfléchissent mieux les couleurs
- Une humidité modérée permet une bonne diffusion de la lumière
- La diffusion de Rayleigh et Mie explique les couleurs du lever de soleil
"""

from datetime import datetime, date
from typing import List, Optional, Tuple, Dict
from dataclasses import dataclass, field

from .weather_api import HourlyWeatherData, DailyWeatherData
from .moon_phases import get_moon_info, calculate_moon_score_for_sunrise, MoonInfo


@dataclass
class ScoreComponent:
    """Composante individuelle du score avec explication."""
    name: str
    score: float  # 0-100
    weight: float  # Poids dans le calcul final
    explanation: str
    raw_value: Optional[float] = None  # Valeur brute du paramètre


@dataclass
class SunriseQualityScore:
    """Score de qualité complet pour un lever de soleil."""
    date: datetime
    sunrise_time: datetime
    total_score: float  # Score final pondéré (0-100)
    quality_rating: str  # Excellent, Bon, Moyen, Faible
    components: List[ScoreComponent] = field(default_factory=list)
    moon_info: Optional[MoonInfo] = None
    recommendation: str = ""


class SunriseScorer:
    """
    Calculateur de score de qualité pour les levers de soleil.

    L'algorithme utilise des pondérations basées sur l'importance relative
    de chaque facteur pour la qualité visuelle d'un lever de soleil.
    """

    # Pondérations des différents facteurs (total = 100%)
    WEIGHTS = {
        "cloud_cover": 0.25,      # Couverture nuageuse totale
        "cloud_type": 0.15,       # Type de nuages (hauts vs bas)
        "humidity": 0.12,         # Humidité relative
        "visibility": 0.15,       # Visibilité
        "precipitation": 0.12,    # Précipitations
        "wind": 0.06,             # Vent
        "pressure": 0.05,         # Pression atmosphérique
        "moon": 0.05,             # Phase lunaire
        "season": 0.05,           # Saison de l'année
    }

    def __init__(self):
        """Initialise le calculateur de score."""
        # Vérifie que les poids totalisent 100%
        total_weight = sum(self.WEIGHTS.values())
        assert abs(total_weight - 1.0) < 0.001, f"Les poids doivent totaliser 1.0, got {total_weight}"

    def calculate_cloud_cover_score(self, cloud_cover: float) -> Tuple[float, str]:
        """
        Calcule le score basé sur la couverture nuageuse totale.

        Les meilleurs levers de soleil ont une couverture nuageuse partielle
        (30-70%) qui permet aux nuages de réfléchir les couleurs du soleil
        sans bloquer complètement la lumière.

        Args:
            cloud_cover: Pourcentage de couverture nuageuse (0-100)

        Returns:
            Tuple (score, explication)
        """
        if 30 <= cloud_cover <= 70:
            # Zone idéale
            # Score maximal au centre de la zone (50%)
            distance_from_ideal = abs(cloud_cover - 50)
            score = 100 - (distance_from_ideal * 1.5)
            explanation = f"Couverture nuageuse idéale ({cloud_cover:.0f}%) - parfait pour réfléchir les couleurs"
        elif 20 <= cloud_cover < 30:
            score = 70 + (cloud_cover - 20) * 2
            explanation = f"Couverture légère ({cloud_cover:.0f}%) - quelques nuages pour les couleurs"
        elif 70 < cloud_cover <= 80:
            score = 90 - (cloud_cover - 70) * 3
            explanation = f"Couverture importante ({cloud_cover:.0f}%) - risque de blocage partiel"
        elif cloud_cover < 20:
            score = 40 + cloud_cover * 1.5
            explanation = f"Peu de nuages ({cloud_cover:.0f}%) - manque de surface pour réfléchir les couleurs"
        elif 80 < cloud_cover <= 90:
            score = 60 - (cloud_cover - 80) * 4
            explanation = f"Ciel très couvert ({cloud_cover:.0f}%) - lumière probablement bloquée"
        else:  # > 90%
            score = max(5, 20 - (cloud_cover - 90) * 1.5)
            explanation = f"Ciel complètement couvert ({cloud_cover:.0f}%) - lever probablement invisible"

        return max(0, min(100, score)), explanation

    def calculate_cloud_type_score(
        self,
        cloud_low: float,
        cloud_mid: float,
        cloud_high: float
    ) -> Tuple[float, str]:
        """
        Calcule le score basé sur le type de nuages (altitude).

        Les nuages hauts (cirrus, cirrocumulus) et moyens (altocumulus) sont
        préférables car ils:
        - Réfléchissent mieux les couleurs du lever
        - Ne bloquent pas le soleil à l'horizon
        - Créent des motifs visuels intéressants

        Les nuages bas (stratus, stratocumulus) sont moins favorables car ils
        peuvent bloquer la vue du soleil.

        Args:
            cloud_low: Pourcentage de nuages bas (0-100)
            cloud_mid: Pourcentage de nuages moyens (0-100)
            cloud_high: Pourcentage de nuages hauts (0-100)

        Returns:
            Tuple (score, explication)
        """
        # Pondération: nuages hauts > moyens > bas
        high_weight = 1.0    # Les nuages hauts sont les meilleurs
        mid_weight = 0.7     # Les nuages moyens sont bons
        low_weight = -0.5    # Les nuages bas pénalisent (sauf si légers)

        # Score de base
        base_score = 50

        # Bonus pour nuages hauts et moyens (idéalement entre 20-60%)
        high_bonus = 0
        if 20 <= cloud_high <= 60:
            high_bonus = 30
        elif cloud_high > 0:
            high_bonus = min(25, cloud_high * 0.5)

        mid_bonus = 0
        if 20 <= cloud_mid <= 60:
            mid_bonus = 20
        elif cloud_mid > 0:
            mid_bonus = min(15, cloud_mid * 0.4)

        # Pénalité pour nuages bas
        low_penalty = 0
        if cloud_low > 50:
            low_penalty = (cloud_low - 50) * 0.8
        elif cloud_low > 20:
            low_penalty = (cloud_low - 20) * 0.3

        score = base_score + high_bonus + mid_bonus - low_penalty

        # Génération de l'explication
        if cloud_high > 30 and cloud_low < 30:
            explanation = "Nuages hauts dominants - excellent pour les couleurs"
        elif cloud_mid > 30 and cloud_low < 30:
            explanation = "Nuages moyens présents - bonne réflexion des couleurs"
        elif cloud_low > 50:
            explanation = f"Nuages bas importants ({cloud_low:.0f}%) - risque de bloquer l'horizon"
        elif cloud_high < 10 and cloud_mid < 10:
            explanation = "Peu de nuages en altitude - couleurs limitées"
        else:
            explanation = "Mélange de nuages - résultat variable"

        return max(0, min(100, score)), explanation

    def calculate_humidity_score(self, humidity: float) -> Tuple[float, str]:
        """
        Calcule le score basé sur l'humidité relative.

        Une humidité modérée (40-70%) est idéale car:
        - Assez de particules d'eau pour diffuser la lumière
        - Pas trop pour créer de la brume ou du brouillard

        Args:
            humidity: Humidité relative en pourcentage (0-100)

        Returns:
            Tuple (score, explication)
        """
        if 40 <= humidity <= 70:
            # Zone idéale
            distance_from_center = abs(humidity - 55)
            score = 100 - distance_from_center
            explanation = f"Humidité idéale ({humidity:.0f}%) - bonne diffusion de la lumière"
        elif 30 <= humidity < 40:
            score = 70 + (humidity - 30) * 2
            explanation = f"Air légèrement sec ({humidity:.0f}%) - diffusion correcte"
        elif 70 < humidity <= 85:
            score = 85 - (humidity - 70) * 2
            explanation = f"Humidité élevée ({humidity:.0f}%) - risque léger de brume"
        elif humidity < 30:
            score = 40 + humidity
            explanation = f"Air très sec ({humidity:.0f}%) - moins de particules pour diffuser la lumière"
        else:  # > 85%
            score = max(10, 55 - (humidity - 85) * 3)
            explanation = f"Humidité très élevée ({humidity:.0f}%) - brume ou brouillard probable"

        return max(0, min(100, score)), explanation

    def calculate_visibility_score(self, visibility: float) -> Tuple[float, str]:
        """
        Calcule le score basé sur la visibilité.

        Une bonne visibilité (>15km) est essentielle pour voir le lever de soleil.
        La visibilité est affectée par la brume, le brouillard, la pollution, etc.

        Args:
            visibility: Visibilité en mètres

        Returns:
            Tuple (score, explication)
        """
        visibility_km = visibility / 1000

        if visibility_km >= 20:
            score = 100
            explanation = f"Excellente visibilité ({visibility_km:.1f} km) - vue dégagée"
        elif visibility_km >= 15:
            score = 90 + (visibility_km - 15) * 2
            explanation = f"Très bonne visibilité ({visibility_km:.1f} km)"
        elif visibility_km >= 10:
            score = 70 + (visibility_km - 10) * 4
            explanation = f"Bonne visibilité ({visibility_km:.1f} km)"
        elif visibility_km >= 5:
            score = 40 + (visibility_km - 5) * 6
            explanation = f"Visibilité moyenne ({visibility_km:.1f} km) - brume légère possible"
        elif visibility_km >= 2:
            score = 15 + (visibility_km - 2) * 8
            explanation = f"Visibilité réduite ({visibility_km:.1f} km) - brume ou brouillard"
        else:
            score = max(5, visibility_km * 7)
            explanation = f"Très faible visibilité ({visibility_km:.1f} km) - brouillard dense"

        return max(0, min(100, score)), explanation

    def calculate_precipitation_score(
        self,
        precipitation: float,
        precipitation_probability: float
    ) -> Tuple[float, str]:
        """
        Calcule le score basé sur les précipitations.

        Aucune précipitation est idéale. Une légère pluie récente peut
        avoir nettoyé l'air, mais des précipitations actives ruinent la vue.

        Args:
            precipitation: Précipitation en mm
            precipitation_probability: Probabilité de précipitation (0-100)

        Returns:
            Tuple (score, explication)
        """
        # Pénalité pour précipitations actuelles
        if precipitation > 5:
            score = 5
            explanation = f"Fortes précipitations ({precipitation:.1f} mm) - lever invisible"
        elif precipitation > 2:
            score = 20
            explanation = f"Précipitations modérées ({precipitation:.1f} mm) - vue très compromise"
        elif precipitation > 0.5:
            score = 40
            explanation = f"Légères précipitations ({precipitation:.1f} mm) - vue partiellement compromise"
        elif precipitation > 0:
            score = 60
            explanation = f"Traces de précipitation ({precipitation:.1f} mm) - impact minimal"
        else:
            # Pas de précipitation, utiliser la probabilité
            if precipitation_probability > 80:
                score = 50
                explanation = f"Forte probabilité de pluie ({precipitation_probability:.0f}%)"
            elif precipitation_probability > 50:
                score = 70
                explanation = f"Probabilité de pluie modérée ({precipitation_probability:.0f}%)"
            elif precipitation_probability > 20:
                score = 85
                explanation = f"Faible probabilité de pluie ({precipitation_probability:.0f}%)"
            else:
                score = 100
                explanation = "Temps sec attendu - conditions idéales"

        return max(0, min(100, score)), explanation

    def calculate_wind_score(self, wind_speed: float, wind_gusts: float) -> Tuple[float, str]:
        """
        Calcule le score basé sur le vent.

        Un vent léger à modéré (5-25 km/h) peut créer des formations nuageuses
        intéressantes. Un vent trop fort disperse les nuages trop rapidement.

        Args:
            wind_speed: Vitesse du vent en km/h
            wind_gusts: Rafales en km/h

        Returns:
            Tuple (score, explication)
        """
        # Utiliser la valeur maximale entre vitesse et rafales pour l'évaluation
        effective_wind = max(wind_speed, wind_gusts * 0.7)

        if 5 <= effective_wind <= 20:
            score = 100 - abs(effective_wind - 12.5) * 2
            explanation = f"Vent idéal ({wind_speed:.0f} km/h) - formations nuageuses intéressantes possibles"
        elif effective_wind < 5:
            score = 70 + effective_wind * 6
            explanation = f"Vent calme ({wind_speed:.0f} km/h) - nuages stables"
        elif effective_wind <= 35:
            score = 85 - (effective_wind - 20) * 3
            explanation = f"Vent modéré ({wind_speed:.0f} km/h) - nuages en mouvement"
        elif effective_wind <= 50:
            score = 50 - (effective_wind - 35) * 2
            explanation = f"Vent fort ({wind_speed:.0f} km/h) - conditions changeantes"
        else:
            score = max(10, 20 - (effective_wind - 50) * 0.5)
            explanation = f"Vent très fort ({wind_speed:.0f} km/h) - conditions difficiles"

        return max(0, min(100, score)), explanation

    def calculate_pressure_score(self, pressure: float) -> Tuple[float, str]:
        """
        Calcule le score basé sur la pression atmosphérique.

        Une haute pression est généralement associée à un temps plus clair
        et plus stable, favorable aux beaux levers de soleil.

        Pression normale au niveau de la mer: ~1013 hPa

        Args:
            pressure: Pression en hPa

        Returns:
            Tuple (score, explication)
        """
        # Pression de référence au niveau de la mer
        reference_pressure = 1013.25

        if pressure >= 1025:
            score = 95
            explanation = f"Haute pression ({pressure:.0f} hPa) - temps stable et clair"
        elif pressure >= 1015:
            score = 80 + (pressure - 1015) * 1.5
            explanation = f"Pression normale-haute ({pressure:.0f} hPa) - conditions favorables"
        elif pressure >= 1005:
            score = 60 + (pressure - 1005) * 2
            explanation = f"Pression normale ({pressure:.0f} hPa)"
        elif pressure >= 995:
            score = 40 + (pressure - 995) * 2
            explanation = f"Basse pression ({pressure:.0f} hPa) - temps possiblement instable"
        else:
            score = max(20, 40 - (995 - pressure) * 1.5)
            explanation = f"Très basse pression ({pressure:.0f} hPa) - système dépressionnaire"

        return max(0, min(100, score)), explanation

    def calculate_season_score(self, target_date: datetime) -> Tuple[float, str]:
        """
        Calcule le score basé sur la saison.

        L'automne et l'hiver offrent souvent de meilleurs levers de soleil car:
        - L'air est généralement plus sec
        - Moins de brume matinale qu'en été
        - Angle du soleil plus bas = plus de couleurs

        Args:
            target_date: Date cible

        Returns:
            Tuple (score, explication)
        """
        month = target_date.month

        # Scores par mois (hémisphère nord)
        month_scores = {
            1: (85, "Hiver - air sec, couleurs vives possibles"),
            2: (85, "Hiver - conditions souvent favorables"),
            3: (75, "Début du printemps - conditions variables"),
            4: (70, "Printemps - humidité en augmentation"),
            5: (65, "Fin du printemps - risque de brume matinale"),
            6: (60, "Été - brume fréquente le matin"),
            7: (55, "Été - humidité élevée, brume possible"),
            8: (60, "Fin d'été - légère amélioration"),
            9: (75, "Début automne - air plus sec, couleurs vives"),
            10: (90, "Automne - conditions idéales, couleurs spectaculaires"),
            11: (85, "Automne - excellentes conditions"),
            12: (80, "Hiver - air sec, belles couleurs"),
        }

        return month_scores.get(month, (70, "Conditions saisonnières moyennes"))

    def calculate_total_score(
        self,
        weather_data: HourlyWeatherData,
        daily_data: DailyWeatherData,
        target_date: datetime
    ) -> SunriseQualityScore:
        """
        Calcule le score total de qualité du lever de soleil.

        Combine tous les facteurs individuels avec leurs pondérations respectives.

        Args:
            weather_data: Données météo horaires pour l'heure du lever
            daily_data: Données météo journalières
            target_date: Date du lever de soleil

        Returns:
            Objet SunriseQualityScore complet
        """
        components = []

        # 1. Score de couverture nuageuse
        cloud_score, cloud_exp = self.calculate_cloud_cover_score(weather_data.cloud_cover)
        components.append(ScoreComponent(
            name="Couverture nuageuse",
            score=cloud_score,
            weight=self.WEIGHTS["cloud_cover"],
            explanation=cloud_exp,
            raw_value=weather_data.cloud_cover
        ))

        # 2. Score de type de nuages
        cloud_type_score, cloud_type_exp = self.calculate_cloud_type_score(
            weather_data.cloud_cover_low,
            weather_data.cloud_cover_mid,
            weather_data.cloud_cover_high
        )
        components.append(ScoreComponent(
            name="Type de nuages",
            score=cloud_type_score,
            weight=self.WEIGHTS["cloud_type"],
            explanation=cloud_type_exp,
            raw_value=None
        ))

        # 3. Score d'humidité
        humidity_score, humidity_exp = self.calculate_humidity_score(weather_data.humidity)
        components.append(ScoreComponent(
            name="Humidité",
            score=humidity_score,
            weight=self.WEIGHTS["humidity"],
            explanation=humidity_exp,
            raw_value=weather_data.humidity
        ))

        # 4. Score de visibilité
        visibility_score, visibility_exp = self.calculate_visibility_score(weather_data.visibility)
        components.append(ScoreComponent(
            name="Visibilité",
            score=visibility_score,
            weight=self.WEIGHTS["visibility"],
            explanation=visibility_exp,
            raw_value=weather_data.visibility
        ))

        # 5. Score de précipitation
        precip_score, precip_exp = self.calculate_precipitation_score(
            weather_data.precipitation,
            weather_data.precipitation_probability
        )
        components.append(ScoreComponent(
            name="Précipitations",
            score=precip_score,
            weight=self.WEIGHTS["precipitation"],
            explanation=precip_exp,
            raw_value=weather_data.precipitation
        ))

        # 6. Score de vent
        wind_score, wind_exp = self.calculate_wind_score(
            weather_data.wind_speed,
            weather_data.wind_gusts
        )
        components.append(ScoreComponent(
            name="Vent",
            score=wind_score,
            weight=self.WEIGHTS["wind"],
            explanation=wind_exp,
            raw_value=weather_data.wind_speed
        ))

        # 7. Score de pression
        pressure_score, pressure_exp = self.calculate_pressure_score(weather_data.pressure)
        components.append(ScoreComponent(
            name="Pression",
            score=pressure_score,
            weight=self.WEIGHTS["pressure"],
            explanation=pressure_exp,
            raw_value=weather_data.pressure
        ))

        # 8. Score de phase lunaire
        moon_info = get_moon_info(target_date)
        moon_score, moon_exp = calculate_moon_score_for_sunrise(moon_info)
        components.append(ScoreComponent(
            name="Phase lunaire",
            score=moon_score,
            weight=self.WEIGHTS["moon"],
            explanation=moon_exp,
            raw_value=moon_info.illumination
        ))

        # 9. Score saisonnier
        season_score, season_exp = self.calculate_season_score(target_date)
        components.append(ScoreComponent(
            name="Saison",
            score=season_score,
            weight=self.WEIGHTS["season"],
            explanation=season_exp,
            raw_value=target_date.month
        ))

        # Calcul du score total pondéré
        total_score = sum(c.score * c.weight for c in components)

        # Détermination de la qualité
        if total_score >= 85:
            quality_rating = "Excellent"
            recommendation = "Conditions exceptionnelles! Un lever de soleil spectaculaire est probable."
        elif total_score >= 70:
            quality_rating = "Bon"
            recommendation = "Bonnes conditions pour un beau lever de soleil."
        elif total_score >= 55:
            quality_rating = "Moyen"
            recommendation = "Conditions acceptables, le lever pourrait être intéressant."
        elif total_score >= 40:
            quality_rating = "Faible"
            recommendation = "Conditions peu favorables, le lever sera probablement ordinaire."
        else:
            quality_rating = "Mauvais"
            recommendation = "Conditions défavorables, peu de chances d'un beau lever."

        return SunriseQualityScore(
            date=target_date,
            sunrise_time=daily_data.sunrise,
            total_score=total_score,
            quality_rating=quality_rating,
            components=components,
            moon_info=moon_info,
            recommendation=recommendation
        )


def format_score_report(score: SunriseQualityScore, detailed: bool = True) -> str:
    """
    Formate un rapport lisible du score de qualité.

    Args:
        score: Score de qualité calculé
        detailed: Inclure les détails de chaque composante

    Returns:
        Rapport formaté en texte
    """
    lines = []

    # En-tête
    lines.append("=" * 60)
    lines.append(f"  PREDICTION LEVER DE SOLEIL - {score.date.strftime('%A %d %B %Y')}")
    lines.append("=" * 60)
    lines.append("")

    # Heure du lever
    if score.sunrise_time:
        lines.append(f"Heure du lever: {score.sunrise_time.strftime('%H:%M')}")
    lines.append("")

    # Score total
    lines.append(f"SCORE TOTAL: {score.total_score:.1f}/100 ({score.quality_rating})")
    lines.append("-" * 40)
    lines.append(score.recommendation)
    lines.append("")

    # Phase lunaire
    if score.moon_info:
        from .moon_phases import get_moon_emoji
        emoji = get_moon_emoji(score.moon_info.phase)
        lines.append(f"Phase lunaire: {emoji} {score.moon_info.phase_name}")
        lines.append(f"Illumination: {score.moon_info.illumination:.1f}%")
        lines.append("")

    # Détails des composantes
    if detailed:
        lines.append("DETAIL DES FACTEURS:")
        lines.append("-" * 40)

        # Trier par poids décroissant
        sorted_components = sorted(score.components, key=lambda x: x.weight, reverse=True)

        for comp in sorted_components:
            weight_pct = comp.weight * 100
            lines.append(f"\n{comp.name} (poids: {weight_pct:.0f}%)")
            lines.append(f"  Score: {comp.score:.1f}/100")
            if comp.raw_value is not None:
                lines.append(f"  Valeur: {comp.raw_value}")
            lines.append(f"  {comp.explanation}")

    lines.append("")
    lines.append("=" * 60)

    return "\n".join(lines)
