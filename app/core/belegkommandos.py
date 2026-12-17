"""Verzeichnis der Belegkommandos: eine Fachaktion, mehrere Zugaenge (BELEG-013).

Jede Belegfunktion von DocFlow steht hier einmal — mit dem, was Maske und Agent ueber sie wissen muessen: ob sie
schreibt, welche Risikoklasse sie hat, ob eine Wiederholung mit demselben Schluessel gefahrlos ist, und unter
welcher Adresse sie liegt. Die Aktionen des Belegvertrags nennen ein Kommando aus diesem Verzeichnis; ein Test
haelt Verzeichnis und DocFlow-Wege deckungsgleich.

Verhaeltnis zum Standard MCP-WRITE (``docs/architecture/mcp-write-standard.md``, verbindlich seit 13.10.2026):

* Die Risikoklassen sind die des Standards (R0 Lesen … R4 kritisch). Hier steht die **hoechste** Klasse, die ein
  Kommando erreichen kann; welche Freigabe ein bestimmter Beleg braucht, sagt die Freigabematrix
  (``app/core/freigabe.py``): eine Ausgangsrechnung bis 10.000 EUR bucht mit Rollenrecht, darueber mit zweiter Person.
* Das Verzeichnis ist **keine zweite Capability-Registry**. Es beschreibt die vorhandenen DocFlow-Wege und ist
  die Zuarbeit der Belege fuer Stufe 2 des Standards („Bestehende Register vereinheitlichen"); dort werden die
  Namen auf die kanonischen Capability- und Command-Identitaeten abgebildet.
* Kein schreibendes Belegkommando hat ein MCP-Werkzeug (MCP-WRITE-014: zunaechst deaktiviert). Ueber MCP gibt es
  nur die lesenden Werkzeuge ``beleg.arten``, ``beleg.suchen``, ``beleg.lesen``.

Das Recht je Kommando steht hier und wird an den DocFlow-Wegen durchgesetzt (``app/auth/beleg_roles.py``).
Noch offen: Schemaversion und Freischaltzustand je Kommando (Stufe 2 des Standards).
"""
from __future__ import annotations

from dataclasses import dataclass

RISIKOKLASSEN: dict[str, str] = {
    "R0": "Lesen",
    "R1": "Entwurf",
    "R2": "Operative Änderung",
    "R3": "Geschäftlich verbindlich",
    "R4": "Kritisch",
}


@dataclass(frozen=True)
class Belegkommando:
    name: str
    bezeichnung: str
    methode: str
    pfad: str  # unter /api/v1
    risiko: str  # R0–R4 nach MCP-WRITE
    recht: str  # eines der Rechte aus app/auth/beleg_roles.py
    idempotent: bool = False  # Wiederholung mit demselben Idempotenzschluessel liefert dasselbe Ergebnis

    @property
    def schreibend(self) -> bool:
        return self.risiko != "R0"

    @property
    def freigabe_noetig(self) -> bool:
        """Ob das Kommando eine Freigabe brauchen *kann* (ab R3). Je Beleg entscheidet die Freigabematrix."""
        return self.risiko in {"R3", "R4"}


#: Aktionsweg der Belegmaske (``app/api/v1/endpoints/belege.py``) - die Aktion steht im Pfad.
GUTSCHRIFT_AKTION = "/belege/{belegart}/{beleg_id}/actions/{aktion}"

BELEGKOMMANDOS: dict[str, Belegkommando] = {
    k.name: k
    for k in (
        Belegkommando("beleg.lesen", "Beleg lesen", "GET", "/belege/{belegart}/{beleg_id}", "R0", "lesen", idempotent=True),
        Belegkommando("docflow.create", "Beleg anlegen", "POST", "/docflow/", "R1", "bearbeiten", idempotent=True),
        Belegkommando("docflow.update", "Beleg bearbeiten", "PUT", "/docflow/{doc_id}", "R1", "bearbeiten", idempotent=True),
        Belegkommando("docflow.delete_draft", "Entwurf löschen", "DELETE", "/docflow/{doc_id}", "R1", "bearbeiten"),
        Belegkommando("docflow.quelle_uebernehmen", "Sammelbeleg: Quelle übernehmen", "POST", "/docflow/{doc_id}/quellen",
                      "R2", "bearbeiten", idempotent=True),
        Belegkommando("docflow.position_korrigieren", "Position korrigieren", "PATCH", "/docflow/{doc_id}/items",
                      "R1", "bearbeiten"),
        Belegkommando("docflow.qualitaetsabrechnung", "Qualitätsabrechnung übernehmen", "POST",
                      "/docflow/{doc_id}/qualitaetsabrechnung", "R1", "bearbeiten", idempotent=True),
        Belegkommando("docflow.convert", "Folgebeleg erstellen", "POST", "/docflow/{doc_id}/convert", "R2", "bearbeiten", idempotent=True),
        Belegkommando("docflow.record_print", "Druck vermerken", "POST", "/docflow/{doc_id}/record-print", "R2", "bearbeiten"),
        Belegkommando("docflow.record_export", "Export vermerken", "POST", "/docflow/{doc_id}/record-export", "R2", "bearbeiten"),
        Belegkommando("docflow.release", "Beleg freigeben", "POST", "/docflow/{doc_id}/release", "R2", "ausstellen", idempotent=True),
        Belegkommando("docflow.confirm", "Auftrag bestätigen", "POST", "/docflow/{doc_id}/confirm", "R2", "ausstellen",
                      idempotent=True),
        Belegkommando("docflow.store", "Wareneingang einlagern", "POST", "/docflow/{doc_id}/store", "R2", "bearbeiten",
                      idempotent=True),
        # Bucht Wareneinsatz an WE/RE (Z2d) - geschaeftlich verbindlich wie das Buchen.
        Belegkommando("docflow.strecke_bestaetigen", "Streckenlieferung bestätigen", "POST",
                      "/docflow/{doc_id}/strecke-bestaetigen", "R3", "buchen", idempotent=True),
        # Freigabe durch eine zweite Person (APPROVAL-001). Anfragen darf, wer die Aktion selbst ausfuehren duerfte;
        # entscheiden prueft die Approval Engine (Recht ``freigeben`` bzw. ``freigeben_erhoeht``, Funktionstrennung).
        Belegkommando("docflow.approval_request", "Freigabe anfragen", "POST", "/docflow/{doc_id}/approvals", "R1",
                      "buchen", idempotent=True),
        Belegkommando("docflow.approval_decide", "Freigabe entscheiden", "POST",
                      "/docflow/{doc_id}/approvals/{approval_id}/decision", "R2", "freigeben"),
        Belegkommando("docflow.post", "Beleg buchen", "POST", "/docflow/{doc_id}/post", "R3", "buchen", idempotent=True),
        Belegkommando("docflow.reverse", "Beleg stornieren", "POST", "/docflow/{doc_id}/reverse", "R4", "stornieren", idempotent=True),
        # Sachkunde des Erwerbers am Abgabebeleg (Paragraf 23 Abs. 1 PflSchG, P1): Vorlage am Tresen festhalten.
        Belegkommando("psm.sachkunde_vorlage", "Sachkunde-Vorlage erfassen", "POST",
                      "/docflow/{doc_id}/psm-sachkunde/vorlage", "R2", "bearbeiten"),
        # Einwaende gegen eine Gutschrift (Selbstfakturierung, 15.12.2026) - ueber den Aktionsweg der Belegmaske.
        Belegkommando("gutschrift.widerspruch", "Widerspruch gegen Gutschrift erfassen", "POST", GUTSCHRIFT_AKTION,
                      "R2", "bearbeiten"),
        Belegkommando("gutschrift.vorsteuerkorrektur", "Vorsteuerkorrektur nach Widerspruch buchen", "POST",
                      GUTSCHRIFT_AKTION, "R3", "buchen", idempotent=True),
        Belegkommando("gutschrift.beanstanden", "Gutschrift beanstanden", "POST", GUTSCHRIFT_AKTION, "R2", "bearbeiten"),
        Belegkommando("gutschrift.beanstandung_klaeren", "Beanstandung klären", "POST", GUTSCHRIFT_AKTION, "R2",
                      "buchen"),
        # E-Rechnung 389 der Gutschrift: erzeugen, mit KoSIT pruefen, archivieren (Wiederholung legt nichts doppelt an).
        Belegkommando("gutschrift.erechnung", "E-Rechnung der Gutschrift erzeugen", "POST", GUTSCHRIFT_AKTION, "R2",
                      "ausstellen", idempotent=True),
    )
}

# Schreibende Methode, aber kein Belegkommando — mit Grund.
KEIN_BELEGKOMMANDO: dict[tuple[str, str], str] = {
    ("POST", "/docflow/source-proposals"): "liest nur: schlägt Kontrakt- und Fremdlagerquellen vor",
}


def als_dict(kommando: Belegkommando) -> dict[str, object]:
    return {
        "name": kommando.name, "bezeichnung": kommando.bezeichnung, "methode": kommando.methode,
        "pfad": f"/api/v1{kommando.pfad}", "schreibend": kommando.schreibend, "recht": kommando.recht, "risiko": kommando.risiko,
        "risiko_bezeichnung": RISIKOKLASSEN[kommando.risiko], "freigabe_noetig": kommando.freigabe_noetig,
        "idempotent": kommando.idempotent, "ueber_mcp": not kommando.schreibend,
    }
