/**
 * Handbook screenshot capture — ~832 Endnutzer-Routen mit QC + Zuschnitt auf Maskeninhalt.
 *
 * Nach dem Lauf:
 *   python scripts/handbuch_screenshot_qc.py process
 *   python scripts/handbuch_screenshot_qc.py review-html
 *   python scripts/generate_benutzerhandbuch_full.py
 */
import { exampleResponse } from './handbuch-examples'
import { createRequire } from 'node:module'
import { test, expect } from '@playwright/test'
import * as fs from 'node:fs'
import * as path from 'node:path'
import { fileURLToPath } from 'node:url'

import {
  imgOutputPaths,
  loadCaptureRoutes,
  type CaptureRoute,
} from './handbuch-screenshot-utils'
import { waitUntilRenderable } from './handbuch-page-readiness'
import {
  assessContentQuality,
  resolveCaptureLocator,
  type ContentQcResult,
  type QcApproval,
} from './handbuch-screenshot-qc'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const REPO_ROOT = path.resolve(__dirname, '../../../..')
const OUTPUT_ROOT = process.env.MUSE_CAPTURE === '1' ? path.join(REPO_ROOT, 'muse-output', process.env.MUSE_OFFSET && /^\d+$/.test(process.env.MUSE_OFFSET) ? process.env.MUSE_OFFSET : '') : REPO_ROOT
const MANIFEST_PATH = path.join(OUTPUT_ROOT, 'docs/benutzerhandbuch/screenshot-manifest.json')
const ROUTES = loadCaptureRoutes()

interface ManifestEntry {
  path: string
  slug: string
  module: string
  status: 'ok' | 'empty' | 'error' | 'skipped' | 'rejected'
  approval: QcApproval
  detail?: string
  qc?: ContentQcResult
  capturedAt?: string
}

function safeUnlink(filePath: string): void {
  try {
    if (fs.existsSync(filePath)) fs.unlinkSync(filePath)
  } catch {
    // non-critical cleanup
  }
}

function loadExistingManifest(): ManifestEntry[] {
  const source = path.join(REPO_ROOT, "docs/benutzerhandbuch/screenshot-manifest.json")
  if (!fs.existsSync(source)) return []
  try {
    const data = JSON.parse(fs.readFileSync(source, 'utf-8')) as { entries?: ManifestEntry[] }
    return data.entries ?? []
  } catch {
    throw new Error("Unlesbares Handbuchmanifest")
  }
}

function writeManifest(entries: ManifestEntry[]): void {
  fs.mkdirSync(path.dirname(MANIFEST_PATH), { recursive: true })
  fs.writeFileSync(
    MANIFEST_PATH,
    JSON.stringify(
      {
        generatedAt: new Date().toISOString(),
        routeCount: ROUTES.length,
        policy: {
          crop: 'main-content-element',
          approvalRequired: 'approved-only in handbook',
          reviewHtml: 'docs/benutzerhandbuch/screenshot-review.html',
        },
        entries,
      },
      null,
      2,
    ),
    'utf-8',
  )
}

async function captureRoute(
  page: import('@playwright/test').Page,
  route: CaptureRoute,
  skipExisting: boolean,
): Promise<ManifestEntry> {
  const { png, webp } = imgOutputPaths(OUTPUT_ROOT, route.slug)
  if (skipExisting && fs.existsSync(webp)) {
    return {
      path: route.path,
      slug: route.slug,
      module: route.module,
      status: 'skipped',
      approval: 'pending',
    }
  }

  const url = route.urlPath ? `/${route.urlPath}` : '/'
  // Muse-Lauf: das Manifest nennt nur die Phase, in der die Aufnahme scheiterte (keine Fehlertexte).
  const muse = process.env.MUSE_CAPTURE === '1'
  let phase = 'seitenaufruf'
  try {
    if (!muse) {
      await page.setExtraHTTPHeaders({
        Authorization: 'Bearer dev-token',
        'X-Tenant-ID': '00000000-0000-0000-0000-000000000001',
      })
    }
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 45_000 })

    phase = 'renderbereitschaft'
    const renderState = await waitUntilRenderable(
      page,
      Number(process.env.HANDBUCH_RENDER_TIMEOUT_MS ?? 45_000),
    )
    if (route.path.startsWith('portal/')) {
      await page
        .locator('main h1, main [role="heading"]')
        .first()
        .waitFor({ state: 'visible', timeout: 30_000 })
        .catch(() => {})
    }
    if (renderState !== 'ready') {
      safeUnlink(png)
      safeUnlink(webp)
      return {
        path: route.path,
        slug: route.slug,
        module: route.module,
        status: 'rejected',
        approval: 'rejected',
        detail: renderState,
      }
    }

    phase = 'anmeldung'
    if (/^\/(auth\/)?login(?:\/|$)/.test(new URL(page.url()).pathname)) throw new Error('Login erforderlich')
    const marker = process.env.MUSE_CAPTURE !== '1' ? '' :
      route.path === 'pos/klaerfaelle' ? 'DEMO-BON-101' :
      route.path === 'finance/rechnungstapel' ? 'DEMO-RE-101' : ''
    phase = 'beispielbeleg'
    if (marker) await page.getByText(marker, { exact: true }).first().waitFor({ state: 'visible', timeout: 15000 })
    const captureSelector = muse && route.path === 'finance/rechnungstapel' ? '[data-testid="rechnungstapel"]' : undefined
    phase = 'bildpruefung'
    const qc = await assessContentQuality(page, captureSelector)
    if (qc.approval === 'rejected') {
      safeUnlink(png)
      safeUnlink(webp)
      return {
        path: route.path,
        slug: route.slug,
        module: route.module,
        status: 'rejected',
        approval: 'rejected',
        detail: qc.issues.join('; ') || qc.renderState,
        qc,
      }
    }

    phase = 'bildausschnitt'
    const locator = captureSelector
      ? page.locator(captureSelector)
      : qc.metrics?.captureSelector != null
        ? page.locator(qc.metrics.captureSelector).first()
        : (await resolveCaptureLocator(page)).locator
    fs.mkdirSync(path.dirname(png), { recursive: true })
    if (process.env.MUSE_CAPTURE === '1') {
      await expect(locator).not.toContainText(/Daten werden geladen/i, { timeout: 10000 })
      if (marker) {
        await expect(locator).toContainText(marker)
        await locator.evaluate(element => {
          const label = document.createElement('div')
          label.textContent = 'Beispiel · Synthetische Testdaten · Unverbindlich'
          label.style.cssText = 'background:#fff3c4;color:#523d00;padding:6px 12px;font:600 14px sans-serif;flex:none'
          element.prepend(label)
        })
      }
    }
    phase = 'bildaufnahme'
    await locator.screenshot({ path: png, animations: 'disabled', timeout: 30_000 })

    phase = 'bildnachpruefung'
    const postQc = await assessContentQuality(page, captureSelector)
    if (postQc.approval === 'rejected' || postQc.metrics?.spinnerCount) {
      safeUnlink(png)
      return {
        path: route.path,
        slug: route.slug,
        module: route.module,
        status: 'rejected',
        approval: 'rejected',
        detail: 'Nach Capture ungeeignet (Spinner/leer)',
        qc: postQc,
      }
    }

    const finalApproval: QcApproval =
      qc.approval === 'approved' && postQc.approval === 'approved' ? 'approved' : 'pending'

    return {
      path: route.path,
      slug: route.slug,
      module: route.module,
      status: 'ok',
      approval: finalApproval,
      qc: { ...qc, approval: finalApproval, issues: [...qc.issues, ...postQc.issues] },
      capturedAt: new Date().toISOString(),
    }
  } catch (error) {
    safeUnlink(png)
    safeUnlink(webp)
    return {
      path: route.path,
      slug: route.slug,
      module: route.module,
      status: 'error',
      approval: 'rejected',
      detail: muse ? phase : error instanceof Error ? error.message.slice(0, 200) : String(error),
    }
  }
}

test.describe.configure({ mode: 'serial' })

test('Handbuch-Screenshots für alle App-Routen', async ({ page }) => {
  test.setTimeout(Math.max(ROUTES.length * 15_000, 3_600_000))

  const muse = process.env.MUSE_CAPTURE === '1'
  let exampleResponses = 0
  if (muse) {
    if (process.env.FRONTEND_BASE_URL !== 'http://127.0.0.1:3001' || !process.env.VALEO_PASS_ADMIN)
      throw new Error('Lokale CI-Testanmeldung fehlt')
    await page.route('http://127.0.0.1:3001/api/v1/**', async request => {
      const endpoint = new URL(request.request().url()).pathname
      const screen = new URL(page.url()).pathname.replace(/\/$/, '')
      if (screen !== (endpoint.startsWith('/api/v1/pos/') ? '/pos/klaerfaelle' : '/finance/rechnungstapel')) return request.fallback()
      const json = exampleResponse(endpoint)
      if (!json) return request.fallback()
      if (request.request().method() !== 'GET') return request.abort()
      await request.fulfill({ json })
      exampleResponses += 1
    })
    await page.setViewportSize({ width: 1920, height: 1080 })
    await page.context().route('**/*', route =>
      new URL(route.request().url()).origin === 'http://127.0.0.1:3001' ? route.continue() : route.abort())
    // Playwright lädt den gemeinsamen Helfer außerhalb des ESM-Pakets als CommonJS.
    const { loginToPage, TEST_USERS } = createRequire(import.meta.url)(
      '../../../../playwright-tests/helpers/api.ts',
    ) as typeof import('../../../../playwright-tests/helpers/api')
    await loginToPage(page, TEST_USERS.admin, process.env.FRONTEND_BASE_URL)
  } else {
    await page.addInitScript(() => {
      localStorage.setItem('access_token', 'dev-token')
      localStorage.setItem('tenant_id', '00000000-0000-0000-0000-000000000001')
    })
  }

  const skipExisting = process.env.HANDBUCH_SKIP_EXISTING !== '0'
  const slugFilter = process.env.HANDBUCH_SLUGS?.split(',').map((s) => s.trim()).filter(Boolean)
  const limit = process.env.HANDBUCH_SCREENSHOT_LIMIT
    ? Number(process.env.HANDBUCH_SCREENSHOT_LIMIT)
    : ROUTES.length

  let batch = ROUTES
  if (slugFilter?.length) {
    const allowed = new Set(slugFilter)
    batch = ROUTES.filter((r) => allowed.has(r.slug))
  }
  const previous = loadExistingManifest()
  const bySlug = new Map(previous.map(entry => [entry.slug, entry]))
  if (muse && slugFilter?.some(slug => !batch.some(route => route.slug === slug)))
    throw new Error('Unbekannte Maskenkennung')
  if (muse && skipExisting) {
    batch = batch.filter(r => bySlug.get(r.slug)?.approval !== 'approved' ||
      !fs.existsSync(imgOutputPaths(REPO_ROOT, r.slug).webp))
  }
  if (!Number.isSafeInteger(limit) || limit < 1) throw new Error('Ungültiges Limit')
  batch = batch.slice(0, limit)
  if (muse && process.env.MUSE_OFFSET !== undefined) {
    const offset = Number(process.env.MUSE_OFFSET)
    if (!Number.isSafeInteger(offset) || offset < 0) throw new Error('Ungültiger Startwert')
    fs.mkdirSync(OUTPUT_ROOT, { recursive: true })
    fs.writeFileSync(path.join(OUTPUT_ROOT, 'count.txt'), String(batch.length))
    batch = batch.slice(offset, offset + 5)
    console.log(`[handbuch] Start bei ${offset}, Stapelgröße ${batch.length}`)
  } else if (muse) console.log(`[handbuch] Start: 0/${batch.length}`)
  if (muse && !batch.length && !slugFilter?.length) {
    writeManifest([])
    return
  }
  const manifest: ManifestEntry[] = muse ? [] : previous
  let ok = 0
  let approved = 0
  let pending = 0
  let rejected = 0
  let errors = 0
  let skipped = 0

  for (const [index, route] of batch.entries()) {
    const previousResponses = exampleResponses
    const entry = await captureRoute(page, route, !muse && skipExisting)
    if (muse && (entry.status === 'error' || entry.status === 'rejected')) {
      const slug = /^[a-z0-9_-]+$/.test(route.slug) ? route.slug : 'unbekannt'
      const phase = entry.status === 'error' ? entry.detail : 'qualitaetspruefung'
      console.log(`[handbuch] ${slug} ${entry.status} phase=${phase} testantworten=${exampleResponses - previousResponses}`)
    }
    const idx = manifest.findIndex(old => old.slug === route.slug)
    if (idx < 0) manifest.push(entry)
    else if (entry.status !== 'skipped') manifest[idx] = entry
    if (entry.status === 'ok') ok += 1
    if (entry.approval === 'approved') approved += 1
    else if (entry.approval === 'pending') pending += 1
    else if (entry.approval === 'rejected') rejected += 1
    if (entry.status === 'error') errors += 1
    if (entry.status === 'skipped') skipped += 1

    if ((index + 1) % (muse ? 5 : 25) === 0) {
      writeManifest(manifest)
      console.log(
        `[handbuch] ${index + 1}/${batch.length} ok=${ok} approved=${approved} pending=${pending} rejected=${rejected} err=${errors} skip=${skipped}`,
      )
    }
  }

  writeManifest(manifest)
  console.log(
    `[handbuch] done — ok=${ok} approved=${approved} pending=${pending} rejected=${rejected} errors=${errors} skipped=${skipped}`,
  )

  if (muse) expect(errors + rejected).toBe(0)
  expect(ok + skipped).toBeGreaterThan(0)
})
