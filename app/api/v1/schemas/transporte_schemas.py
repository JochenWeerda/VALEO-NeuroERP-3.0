"""Auto-generated domain schemas for transporte.

These are named open schemas (extra="allow") that provide semantic names
in the OpenAPI documentation while maintaining backwards compatibility.
Replace with fully typed schemas as the domain stabilizes.
"""
from __future__ import annotations

from app.api.v1.schemas.base import BaseSchema
from typing import Optional

from pydantic import ConfigDict


class TransporteOut(BaseSchema):
    """Response schema for transporte endpoints."""
    model_config = ConfigDict(extra="allow")


class FahrerOut(BaseSchema):
    """Fahrer mit deklarierten Feldern (Feldvertrag der Masken transporte/fahrer und transporte/fahrer-detail).

    Zeitpunkte bleiben Zeichenketten: der Weg liefert sie bereits als ISO-Text. Weitere Spalten laufen wie bisher
    unveraendert durch (extra="allow").
    """
    model_config = ConfigDict(extra="allow")

    id: str
    personalnummer: Optional[str] = None
    name: str
    vorname: Optional[str] = None
    geburtsdatum: Optional[str] = None
    telefon: Optional[str] = None
    email: Optional[str] = None
    fuehrerschein: Optional[str] = None
    fuehrerschein_gueltig_bis: Optional[str] = None
    adr_bescheinigung: Optional[bool] = None
    adr_gueltig_bis: Optional[str] = None
    status: Optional[str] = None
    aktuelles_fahrzeug_id: Optional[str] = None
    fahrzeug: Optional[str] = None
    touren_heute: Optional[int] = None
    touren_woche: Optional[int] = None
    kilometer_heute: Optional[float] = None
    verfuegbar_ab: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
