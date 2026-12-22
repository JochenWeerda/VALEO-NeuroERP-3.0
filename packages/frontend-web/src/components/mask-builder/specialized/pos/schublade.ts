/**
 * Kassenschublade (K6b). Sie haengt am Bondrucker und oeffnet mit einem Impuls (ESC/POS). Geoeffnet wird nur mit einem
 * Bargeldvorgang: Barzahlung, Barerstattung, Einlage, Entnahme, Zaehlen im Tagesabschluss. Ohne verbundenen
 * Bondrucker sagt die Kasse das, statt eine Oeffnung zu melden, die es nicht gab.
 */
import { toast } from 'sonner'
import { bonDrucker } from '@/lib/services/bon-druck'
import { errorMessage } from '@/lib/record-utils'

/** Impuls an die Schublade; Fehler sind eine Meldung, kein Abbruch des Vorgangs (das Geld ist schon gebucht). */
export async function schubladeAuf(): Promise<void> {
  try {
    if (!(await bonDrucker.schubladeOeffnen())) toast.info('Kein Bondrucker verbunden: Schublade mit dem Schlüssel öffnen.')
  } catch (fehler) {
    toast.error(`Die Schublade ging nicht auf: ${errorMessage(fehler)}`)
  }
}
