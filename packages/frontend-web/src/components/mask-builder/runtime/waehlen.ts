/**
 * Waehlen aus einer Maske (CRM-Paritaet, 24.12.2026): Der Server gibt nach dem Protokollieren eine `tel:`-Adresse
 * zurueck; der Browser uebergibt sie der am Arbeitsplatz registrierten Telefonie (TAPI/Softphone). Nur `tel:` mit
 * Ziffern wird geoeffnet, damit ein Ergebnis keine andere Adresse ansteuern kann.
 */
const TEL = /^tel:\+?[0-9]{3,20}$/

export function waehle(uri: string | undefined, oeffne: (uri: string) => void = (u) => window.location.assign(u)): boolean {
  if (!uri || !TEL.test(uri)) return false
  oeffne(uri)
  return true
}
