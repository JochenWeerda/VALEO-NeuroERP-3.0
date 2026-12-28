"""
Pydantic Schemas für den Verkauf / Kundenstamm
"""

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, ConfigDict


class KundeBase(BaseModel):
    """Grundschema für Kunden"""

    kunden_nr: str = Field(..., max_length=20)
    name1: str = Field(..., max_length=100)
    name2: Optional[str] = Field(None, max_length=100)
    name3: Optional[str] = Field(None, max_length=100)
    strasse: Optional[str] = Field(None, max_length=100)
    plz: Optional[str] = Field(None, max_length=10)
    ort: Optional[str] = Field(None, max_length=100)
    land: Optional[str] = Field(None, max_length=100)
    tel: Optional[str] = Field(None, max_length=50)
    fax: Optional[str] = Field(None, max_length=50)
    email: Optional[EmailStr] = None
    homepage: Optional[str] = Field(None, max_length=200)


class KundeCreate(KundeBase):
    """Schema für Kunde-Erstellung"""



class KundeUpdate(BaseModel):
    """Schema für Kunde-Änderungen"""

    name1: Optional[str] = None
    name2: Optional[str] = None
    name3: Optional[str] = None
    strasse: Optional[str] = None
    plz: Optional[str] = None
    ort: Optional[str] = None
    land: Optional[str] = None
    tel: Optional[str] = None
    fax: Optional[str] = None
    email: Optional[EmailStr] = None
    homepage: Optional[str] = None


class KundeResponse(KundeBase):
    model_config = ConfigDict(from_attributes=True)

    """Antwortschema für Kunden"""

    erstellt_am: Optional[datetime] = None
    geaendert_am: Optional[datetime] = None
    geloescht: bool = False


class KundenAnsprechpartnerBase(BaseModel):
    """Basis für Ansprechpartner"""

    vorname: Optional[str] = Field(None, max_length=100)
    nachname: Optional[str] = Field(None, max_length=100)
    position: Optional[str] = Field(None, max_length=100)
    abteilung: Optional[str] = Field(None, max_length=100)
    telefon1: Optional[str] = Field(None, max_length=50)
    telefon2: Optional[str] = Field(None, max_length=50)
    mobil: Optional[str] = Field(None, max_length=50)
    email: Optional[EmailStr] = None
    empfanger_rechnung_email: bool = False
    empfanger_mahnung_email: bool = False
    kontaktart: Optional[str] = None


class KundenAnsprechpartnerCreate(KundenAnsprechpartnerBase):
    kunden_nr: str


class KundenAnsprechpartnerResponse(KundenAnsprechpartnerBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kunden_nr: str
    erstanlage: Optional[date] = None
    datenschutzbeauftragter: bool = False
