// Abnahme-Browser: Masken der laufenden Oberflaeche aufrufen, optional ein Register/einen Text anklicken, Bildschirmfoto.
//
//   node .claude/skills/run-valeo-abnahme/browser.mjs [--aus DIR] [--rollen a,b] [--warte MS] name=pfad[|Klicktext] ...
//
// Aufruf aus der Wurzel des Arbeitsbaums (Playwright kommt aus packages/frontend-web/node_modules).
// Anmeldung: unsigniertes JWT in localStorage.access_token (das Frontend dekodiert nur, der Abnahme-Server ersetzt die
// Pruefung). Die Rollen stehen im Token: das Frontend leitet daraus Rechte ab, der Abnahme-Server ebenso.
// Ausgabe: DIR/<name>.png und je Schritt die /api-Antworten mit Status >= 400.
import { createRequire } from 'node:module'
import { mkdirSync } from 'node:fs'
import path from 'node:path'

const require = createRequire(path.resolve('packages/frontend-web/package.json'))
const { chromium } = require('@playwright/test')

const args = process.argv.slice(2)
const opt = (name, fallback) => {
  const i = args.indexOf(name)
  if (i < 0) return fallback
  const [, wert] = args.splice(i, 2)
  return wert
}
const aus = path.resolve(opt('--aus', 'abnahme-bilder'))
const rollen = opt('--rollen', 'admin')
const warte = Number(opt('--warte', '3000'))
const basis = process.env.ABNAHME_UI ?? 'http://127.0.0.1:3011'
const mandant = process.env.ABNAHME_MANDANT ?? 'abnahme'
if (!args.length) {
  console.error('Schritte fehlen: name=pfad[|Klicktext] ...  (pfad ohne fuehrenden /, z.B. verkauf/lieferschein-erfassung/neu)')
  process.exit(2)
}
mkdirSync(aus, { recursive: true })

const b64 = o => Buffer.from(JSON.stringify(o)).toString('base64url')
const token = `${b64({ alg: 'none', typ: 'JWT' })}.${b64({
  sub: 'abnahme', preferred_username: 'Abnahme', name: 'Abnahme', tenant_id: mandant,
  roles: rollen.split(','), exp: Math.floor(Date.now() / 1000) + 8 * 3600,
})}.`

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, locale: 'de-DE' })
await page.addInitScript(t => localStorage.setItem('access_token', t), token)
// Die Rollen stehen im Token; der Server liest sie dort (auch bei Delegation an sich selbst). Kein Rollen-Kopf.
let fehler = []
page.on('response', r => {
  if (r.url().includes('/api/') && r.status() >= 400 && !r.url().includes('/api/events')) {
    fehler.push(`${r.status()} ${r.request().method()} ${r.url().replace(basis, '')}`)
  }
})

// Vite uebersetzt eine Route beim ersten Aufruf; Masken zeigen solange "Wird geladen...". Danach Ruhezeit fuer Daten.
async function bereit() {
  await page.getByText(/(?:^|Workspace )[Ww]ird geladen|^Daten werden geladen/).first().waitFor({ state: 'hidden', timeout: 60000 }).catch(() => {
    console.log('  ! nach 60 s noch "Wird geladen"')
  })
  await page.waitForTimeout(warte)
}

let rot = 0
for (const schritt of args) {
  const [name, rest] = schritt.split(/=(.*)/s)
  const [roh, klick] = rest.split('|')
  // Git Bash (MSYS) macht aus einem Argument "/verkauf/..." den Pfad "C:/Program Files/Git/verkauf/..."; zurueckholen.
  // Pfade ohne fuehrenden Schraegstrich ("verkauf/...") umgehen das ganz.
  const pfad = '/' + roh.replace(/^[A-Za-z]:\/.*?\/Git\//, '').replace(/^\/+/, '')
  fehler = []
  await page.goto(basis + pfad, { waitUntil: 'domcontentloaded' })
  await bereit()
  if (klick) {
    // Erst ein Register (ARIA-Tab) dieses Namens, sonst ein Text; der erste Aufruf einer Route kompiliert in Vite lange.
    const ziel = page.getByRole('tab', { name: klick, exact: true })
      .or(page.getByText(klick, { exact: true })).first()
    try {
      await ziel.click({ timeout: 30000 })
      await bereit()
    } catch {
      console.log(`  ! "${klick}" nicht gefunden`)
      rot = 1
    }
  }
  const datei = path.join(aus, `${name}.png`)
  await page.screenshot({ path: datei })
  console.log(`${name}  ${page.url().replace(basis, '')}  -> ${datei}`)
  for (const f of fehler) console.log(`  ${f}`)
}
await browser.close()
process.exit(rot)
