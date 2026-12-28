"""
SQLAlchemy Models für Verkauf
"""

from sqlalchemy import Column, String, Boolean, Text, Integer, DECIMAL, Date, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from app.core.database import Base

class Kunde(Base):
    """Kundenstamm Haupttabelle"""
    __tablename__ = "kunden"
    
    kunden_nr = Column(String(20), primary_key=True)
    # CR-01 (26.12.2026): Mandant des Kunden, Migration kunden_mandant_20261226
    tenant_id = Column(String(64), nullable=False)
    name1 = Column(String(100), nullable=False)
    name2 = Column(String(100))
    name3 = Column(String(100))
    strasse = Column(String(100))
    plz = Column(String(10))
    ort = Column(String(100))
    land = Column(String(100))
    postfach = Column(String(10))
    postfach_plz = Column(String(10))
    postfach_ort = Column(String(100))
    tel = Column(String(50))
    fax = Column(String(50))
    email = Column(String(100))
    homepage = Column(String(200))
    
    # Rechnung/Kontoauszug
    kontonutzung_rechnung = Column(Boolean, default=False)
    kontoauszug_gewuenscht = Column(Boolean, default=False)
    saldo_druck_rechnung = Column(Boolean, default=False)
    druck_verbot_rechnung = Column(Boolean, default=False)
    druck_werbetext = Column(Boolean, default=False)
    versandpauschalen_berechnen = Column(Boolean, default=False)
    einzel_abrechnung = Column(String(20))
    sammel_abrechnung = Column(Boolean, default=False)
    sammel_abrechnung_ohne_einzel = Column(Boolean, default=False)
    sammel_abrechnungskennzeichen = Column(String(50))
    bonus_berechtigung = Column(Boolean, default=False)
    bonus_rechnungsempfaenger_id = Column(String(20), ForeignKey("kunden.kunden_nr"))
    bemerkenswerte_forderung = Column(Boolean, default=False)
    selbstabrechnung_durch_kunden = Column(Boolean, default=False)
    selbstabrechner_verkauf_zukauf = Column(String(50))
    kunden_zusatz = Column(Text)
    
    # Preise / Rabatte
    direktes_konto = Column(Boolean, default=False)
    rabatt_verrechnung = Column(String(20))
    selbstabholer_rabatt = Column(DECIMAL(5, 2), default=0)
    preisermittlung_sorten = Column(Boolean, default=False)
    direktabzug = Column(Boolean, default=False)
    wochenpreis_ec_basis = Column(Boolean, default=False)
    gueltig_ab = Column(Date)
    gueltig_bis = Column(Date)
    
    # Bank / Zahlungsverkehr
    zahlungsbedingungen_tage = Column(Integer)
    skonto = Column(DECIMAL(5, 2), default=0)
    netto_kasse = Column(Boolean, default=False)
    mahnwesen = Column(Boolean, default=False)
    lastschriftverfahren = Column(String(20))
    sepa_verfahren = Column(Boolean, default=False)
    mandat = Column(Boolean, default=False)
    bank = Column(String(200))
    iban = Column(String(34))
    bic = Column(String(11))
    umrechnung_euro = Column(Boolean, default=False)
    umrechnungskurs = Column(DECIMAL(10, 4))
    waehrung = Column(String(3), default='EUR')
    zinstabelle_id = Column(Integer, nullable=True)
    letzter_zinstermin = Column(Date)
    saldo_letzte_zinsabrechnung = Column(DECIMAL(12, 2), default=0)
    verrechnung_automatisch = Column(Boolean, default=False)
    
    # Wegbeschreibung
    lade_information = Column(Text)
    allgemeine_angaben = Column(Text)
    
    # Sonstiges
    nachkalkulation = Column(Boolean, default=False)
    formular_id = Column(Integer, nullable=True)
    offene_posten_nicht_aufrufen = Column(Boolean, default=False)
    versicherung = Column(Boolean, default=False)
    sprachschluessel = Column(String(2), default='DE')
    statistik_kennzeichen = Column(String(50))
    landwirtschaftsamt_betriebsnummer = Column(String(50))
    marktpreis_auswertung = Column(Boolean, default=False)
    schwellenwert = Column(DECIMAL(12, 2), default=0)
    webshop_kunde = Column(Boolean, default=False)
    
    # Selektionen
    selektion_schluessel = Column(String(50))
    selektion_berechnung = Column(Text)
    
    # Schnittstelle
    tankkarte_ean_code = Column(String(50))
    kundenkarten_kennzeichen = Column(String(50))
    edifact_invoic = Column(Boolean, default=False)
    edifact_orders = Column(Boolean, default=False)
    edifact_desadv = Column(Boolean, default=False)
    rechnungs_sammeldruck = Column(Boolean, default=False)
    webshop_kunden_nr = Column(String(50))
    webshop_bezeichnung = Column(String(200))
    
    # Metadaten
    erstellt_am = Column(DateTime)
    geaendert_am = Column(DateTime)
    geloescht = Column(Boolean, default=False)
    
    # Relations
    ansprechpartner = relationship("KundenAnsprechpartner", back_populates="kunde", cascade="all, delete-orphan")
    allgemein_erweitert = relationship("KundenAllgemeinErweitert", back_populates="kunde", uselist=False, cascade="all, delete-orphan")


class KundenAnsprechpartner(Base):
    """Ansprechpartner (mehrfach)"""
    __tablename__ = "kunden_ansprechpartner"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    kunden_nr = Column(String(20), ForeignKey("kunden.kunden_nr"), nullable=False)
    prioritaet = Column(Integer, default=0)
    vorname = Column(String(100))
    nachname = Column(String(100))
    position = Column(String(100))
    abteilung = Column(String(100))
    telefon1 = Column(String(50))
    telefon2 = Column(String(50))
    mobil = Column(String(50))
    email = Column(String(100))
    strasse = Column(String(100))
    plz = Column(String(10))
    ort = Column(String(100))
    anrede = Column(String(20))
    briefanrede = Column(String(50))
    geburtsdatum = Column(Date)
    hobbys = Column(Text)
    info1 = Column(Text)
    info2 = Column(Text)
    empfanger_rechnung_email = Column(Boolean, default=False)
    empfanger_mahnung_email = Column(Boolean, default=False)
    kontaktart = Column(String(50))
    erstanlage = Column(Date)
    cad_system = Column(String(100))
    softwaresysteme = Column(String(200))
    datenschutzbeauftragter = Column(Boolean, default=False)
    erstellt_am = Column(DateTime)
    geaendert_am = Column(DateTime)
    
    kunde = relationship("Kunde", back_populates="ansprechpartner")


class KundenAllgemeinErweitert(Base):
    """Allgemein Erweitert"""
    __tablename__ = "kunden_allgemein_erweitert"
    
    kunden_nr = Column(String(20), ForeignKey("kunden.kunden_nr"), primary_key=True)
    staat = Column(String(100))
    bundesland = Column(String(100))
    kunde_seit = Column(Date)
    debitoren_konto = Column(String(50))
    deb_kto_hauptkonto = Column(String(50))
    disponent = Column(String(100))
    vertriebsbeauftragter = Column(String(100))
    abc_umsatzstatus = Column(String(50))
    betriebsnummer = Column(String(50))
    ust_id_nr = Column(String(50))
    steuernummer = Column(String(50))
    sperrgrund = Column(Text)
    kundengruppe = Column(String(100))
    fax_sperre = Column(Boolean, default=False)
    infofeld4 = Column(Text)
    infofeld5 = Column(Text)
    infofeld6 = Column(Text)
    erstellt_am = Column(DateTime)
    geaendert_am = Column(DateTime)
    
    kunde = relationship("Kunde", back_populates="allgemein_erweitert")
