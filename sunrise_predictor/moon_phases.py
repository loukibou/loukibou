"""
Module pour calculer les phases lunaires.

Utilise l'algorithme de calcul de phase lunaire basé sur le cycle synodique
de la lune (environ 29.53 jours).

Références:
- Algorithme de Conway pour le calcul de phase lunaire
- Formules astronomiques standard
"""

import math
from datetime import datetime, date
from typing import Tuple
from dataclasses import dataclass
from enum import Enum


class MoonPhase(Enum):
    """Phases principales de la lune."""
    NEW_MOON = "Nouvelle lune"
    WAXING_CRESCENT = "Premier croissant"
    FIRST_QUARTER = "Premier quartier"
    WAXING_GIBBOUS = "Gibbeuse croissante"
    FULL_MOON = "Pleine lune"
    WANING_GIBBOUS = "Gibbeuse décroissante"
    LAST_QUARTER = "Dernier quartier"
    WANING_CRESCENT = "Dernier croissant"


@dataclass
class MoonInfo:
    """Informations sur la phase lunaire."""
    phase: MoonPhase
    phase_name: str
    illumination: float  # Pourcentage d'illumination (0-100)
    age: float  # Âge de la lune en jours (0-29.53)
    is_waxing: bool  # True si croissante, False si décroissante


# Constantes astronomiques
SYNODIC_MONTH = 29.530588853  # Durée moyenne du cycle lunaire en jours

# Date de référence: Nouvelle lune connue (6 janvier 2000 à 18:14 UTC)
REFERENCE_NEW_MOON = datetime(2000, 1, 6, 18, 14, 0)


def calculate_moon_age(target_date: datetime) -> float:
    """
    Calcule l'âge de la lune (jours depuis la dernière nouvelle lune).

    Args:
        target_date: Date pour laquelle calculer l'âge

    Returns:
        Âge de la lune en jours (0 à ~29.53)
    """
    # Convertir en datetime si c'est une date
    if isinstance(target_date, date) and not isinstance(target_date, datetime):
        target_date = datetime.combine(target_date, datetime.min.time())

    # Calculer le nombre de jours depuis la nouvelle lune de référence
    days_since_reference = (target_date - REFERENCE_NEW_MOON).total_seconds() / 86400.0

    # Calculer l'âge dans le cycle actuel
    moon_age = days_since_reference % SYNODIC_MONTH

    return moon_age


def calculate_illumination(moon_age: float) -> float:
    """
    Calcule le pourcentage d'illumination de la lune.

    Utilise une approximation sinusoïdale basée sur l'âge de la lune.

    Args:
        moon_age: Âge de la lune en jours

    Returns:
        Pourcentage d'illumination (0-100)
    """
    # L'illumination suit un cycle cosinus
    # À l'âge 0 (nouvelle lune): illumination = 0%
    # À l'âge SYNODIC_MONTH/2 (pleine lune): illumination = 100%
    phase_angle = (moon_age / SYNODIC_MONTH) * 2 * math.pi
    illumination = (1 - math.cos(phase_angle)) / 2 * 100

    return illumination


def get_moon_phase(moon_age: float) -> MoonPhase:
    """
    Détermine la phase lunaire basée sur l'âge de la lune.

    Les 8 phases sont divisées en segments égaux du cycle.

    Args:
        moon_age: Âge de la lune en jours

    Returns:
        Phase lunaire
    """
    # Normaliser l'âge en fraction du cycle (0-1)
    phase_fraction = moon_age / SYNODIC_MONTH

    # Déterminer la phase (8 phases de ~3.69 jours chacune)
    if phase_fraction < 0.0625:
        return MoonPhase.NEW_MOON
    elif phase_fraction < 0.1875:
        return MoonPhase.WAXING_CRESCENT
    elif phase_fraction < 0.3125:
        return MoonPhase.FIRST_QUARTER
    elif phase_fraction < 0.4375:
        return MoonPhase.WAXING_GIBBOUS
    elif phase_fraction < 0.5625:
        return MoonPhase.FULL_MOON
    elif phase_fraction < 0.6875:
        return MoonPhase.WANING_GIBBOUS
    elif phase_fraction < 0.8125:
        return MoonPhase.LAST_QUARTER
    elif phase_fraction < 0.9375:
        return MoonPhase.WANING_CRESCENT
    else:
        return MoonPhase.NEW_MOON


def is_moon_waxing(moon_age: float) -> bool:
    """
    Détermine si la lune est en phase croissante.

    Args:
        moon_age: Âge de la lune en jours

    Returns:
        True si croissante, False si décroissante
    """
    # La lune est croissante pendant la première moitié du cycle
    return moon_age < (SYNODIC_MONTH / 2)


def get_moon_info(target_date: datetime) -> MoonInfo:
    """
    Calcule toutes les informations sur la lune pour une date donnée.

    Args:
        target_date: Date cible

    Returns:
        Objet MoonInfo avec toutes les informations
    """
    age = calculate_moon_age(target_date)
    illumination = calculate_illumination(age)
    phase = get_moon_phase(age)
    waxing = is_moon_waxing(age)

    return MoonInfo(
        phase=phase,
        phase_name=phase.value,
        illumination=illumination,
        age=age,
        is_waxing=waxing
    )


def get_moon_emoji(phase: MoonPhase) -> str:
    """
    Retourne l'emoji correspondant à la phase lunaire.

    Args:
        phase: Phase lunaire

    Returns:
        Emoji de la phase
    """
    emoji_map = {
        MoonPhase.NEW_MOON: "🌑",
        MoonPhase.WAXING_CRESCENT: "🌒",
        MoonPhase.FIRST_QUARTER: "🌓",
        MoonPhase.WAXING_GIBBOUS: "🌔",
        MoonPhase.FULL_MOON: "🌕",
        MoonPhase.WANING_GIBBOUS: "🌖",
        MoonPhase.LAST_QUARTER: "🌗",
        MoonPhase.WANING_CRESCENT: "🌘",
    }
    return emoji_map.get(phase, "🌙")


def calculate_moon_score_for_sunrise(moon_info: MoonInfo) -> Tuple[float, str]:
    """
    Calcule un score de qualité de la phase lunaire pour observer un lever de soleil.

    Une faible illumination lunaire est préférable car:
    - Le ciel est plus sombre avant le lever, permettant de mieux voir les couleurs
    - Moins d'interférence lumineuse avec les teintes du lever

    Args:
        moon_info: Informations sur la lune

    Returns:
        Tuple (score 0-100, explication)
    """
    illumination = moon_info.illumination

    # Score inversement proportionnel à l'illumination
    # Nouvelle lune = meilleur score, pleine lune = pire score
    if illumination <= 10:
        score = 100
        explanation = "Nouvelle lune - ciel très sombre, idéal pour les couleurs du lever"
    elif illumination <= 25:
        score = 85
        explanation = "Croissant fin - peu d'interférence lumineuse"
    elif illumination <= 40:
        score = 70
        explanation = "Quartier - illumination modérée"
    elif illumination <= 60:
        score = 55
        explanation = "Gibbeuse - luminosité notable mais acceptable"
    elif illumination <= 75:
        score = 40
        explanation = "Presque pleine - compétition avec la lumière lunaire"
    elif illumination <= 90:
        score = 25
        explanation = "Quasi pleine lune - forte interférence lumineuse"
    else:
        score = 15
        explanation = "Pleine lune - le ciel reste lumineux, couleurs moins vives"

    return score, explanation
