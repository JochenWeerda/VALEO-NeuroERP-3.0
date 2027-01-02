import { useEffect, useLayoutEffect, useRef, useMemo, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { AlertTriangle, CheckCircle2, ChevronLeft, ClipboardCheck, Save, Scale, Thermometer, Wheat } from 'lucide-react'
import { Callout } from '@/components/ui/callout'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Progress } from '@/components/ui/progress'
import { fetchActualFeedings, recordActualFeeding, type ActualCause, type ActualFeedingRecord } from '@/lib/api/feeding-actual'
import { fetchCurrentFeedingPlans } from '@/lib/api/feeding-plans'
import { FeedingOfflineQueue, createLocalStorageQueueStorage, isNetworkError, type QueuedItem } from '@/lib/offline/feeding-offline-queue'
import { useDomainIdentity } from '../intake/domain-data'

const ACTIVE_RATION_KEY = 'valeo.feeding-plan.mobile.v2'

type ActiveRation = {
  version: 2
  planVersionId: string
  planVersionNo: number
  updatedAt: string
  group: { id: string; name: string; count: number }
  milkYield: number | null
  milkPriceEur: number | null
  totalCostEurDay: number | null
  dosingStepKg: number
  pendfSollGKgdm: number | null
  ndfProxyGKgdm: number | null
  components: Array<{ feed_id: string; name: string; soll_kg: number | null }>
}

type Phase = 'plan' | 'record' | 'result'

function readActiveRation(key: string): ActiveRation | null {
  try {
    const raw = localStorage.getItem(key)
    if (!raw) return null
    const parsed = JSON.parse(raw) as ActiveRation
    return parsed?.version === 2 && Array.isArray(parsed.components) ? parsed : null
  } catch {
    return null
  }
}

function NumberField({ label, value, onChange, suffix, min = 0, step = 0.1 }: { label: string; value: number; onChange: (value: number) => void; suffix: string; min?: number; step?: number }) {
  return <label className="block rounded-xl border border-border bg-card p-3">
    <span className="mb-2 block text-xs font-semibold text-muted-foreground">{label}</span>
    <span className="flex items-center gap-2"><Input className="h-11 min-w-0 text-base font-semibold" type="number" inputMode="decimal" min={min} step={step} value={value} onChange={(event) => onChange(Number(event.target.value))} /><span className="shrink-0 text-xs text-muted-foreground">{suffix}</span></span>
  </label>
}

export default function MobileFuetterungsdokumentation() {
  const { tenantId, actor } = useDomainIdentity()
  const scope = `${tenantId}/${actor}`
  return <ScopedFeeding key={scope} scope={scope} />
}

function ScopedFeeding({ scope }: { scope: string }) {
  const session = useRef<AbortController | null>(null)
  useLayoutEffect(() => {
    const controller = new AbortController()
    session.current = controller
    return () => controller.abort()
  }, [])
  const rationKey = `${ACTIVE_RATION_KEY}:${encodeURIComponent(scope)}`
  const [ration, setRation] = useState<ActiveRation | null>(() => readActiveRation(rationKey))
  const currentPlans = useQuery({ queryKey: ['current-feeding-plans-mobile', scope], queryFn: fetchCurrentFeedingPlans })
  const [phase, setPhase] = useState<Phase>('plan')
  const [actual, setActual] = useState<Record<string, number>>({})
  const [cause, setCause] = useState<ActualCause>('normal')
  const [comment, setComment] = useState('')
  const [restKg, setRestKg] = useState(0)
  const [tmPct, setTmPct] = useState(40)
  const [topPct, setTopPct] = useState(8)
  const [middlePct, setMiddlePct] = useState(42)
  const [feedTemp, setFeedTemp] = useState(20)
  const [ambientTemp, setAmbientTemp] = useState(18)
  const [commandId, setCommandId] = useState(() => crypto.randomUUID())
  const [supersedesId, setSupersedesId] = useState<string | null>(null)
  const groupId = ration?.group.id ?? ''
  const history = useQuery({ queryKey: ['feeding-actual-mobile', scope, groupId], queryFn: fetchActualFeedings, enabled: Boolean(groupId), select: (rows) => rows.filter((row) => row.group_id === groupId).slice(0, 14) })

  // Offline-Warteschlange (FEED-MOB-045): dieselbe API, idempotente Replays.
  const [queue] = useState(() => new FeedingOfflineQueue(createLocalStorageQueueStorage(`valeo.feeding-offline-queue.v1:${encodeURIComponent(scope)}`)))
  const [queueItems, setQueueItems] = useState<QueuedItem[]>(() => queue.items())
  const [queuedOffline, setQueuedOffline] = useState(false)

  const replayQueue = async (): Promise<void> => {
    const signal = session.current?.signal
    if (!signal || signal.aborted) return
    if (queue.pending().length === 0) { setQueueItems(queue.items()); return }
    await queue.replay({ actual_feeding: (payload) => recordActualFeeding(payload as Parameters<typeof recordActualFeeding>[0]) }, signal)
    if (signal.aborted) return
    setQueueItems(queue.items())
    void history.refetch()
  }

  useEffect(() => {
    void replayQueue()
    const onOnline = (): void => { void replayQueue() }
    window.addEventListener('online', onOnline)
    return () => window.removeEventListener('online', onOnline)
    // Queue-Replay ist bewusst mount-/online-gebunden: die leere Dependency-Liste ist Absicht.
  }, [])

  const save = useMutation({
    mutationFn: recordActualFeeding,
    onSuccess: () => { setQueuedOffline(false); setPhase('result'); void history.refetch() },
    onError: (error, variables) => {
      if (!isNetworkError(error)) return
      // Netzwerkfehler: Eingabe geht nicht verloren — mit fixiertem
      // idempotency_key einreihen; der Replay trifft den idempotenten Vertrag.
      queue.enqueue('actual_feeding', variables as unknown as QueuedItem['payload'])
      setQueueItems(queue.items())
      setQueuedOffline(true)
    },
  })
  const pendingCount = queueItems.filter((item) => item.status === 'pending').length
  const conflictItems = queueItems.filter((item) => item.status === 'conflict' || item.status === 'failed')

  useEffect(() => {
    const plan = currentPlans.data?.[0]
    if (!plan || plan.plan_status !== 'current') return
    const candidate: ActiveRation = {
      version: 2,
      planVersionId: plan.id,
      planVersionNo: plan.version_no,
      updatedAt: plan.published_at,
      group: { id: plan.group_id, name: plan.group_name, count: plan.animal_count },
      milkYield: null,
      milkPriceEur: null,
      totalCostEurDay: null,
      dosingStepKg: Number(plan.dosing_step_kg),
      pendfSollGKgdm: null,
      ndfProxyGKgdm: null,
      components: plan.instructions.map((item) => ({
        feed_id: item.feed_id,
        name: item.feed_name ?? item.feed_id,
        soll_kg: item.target_batch_kg == null ? null : Number(item.target_batch_kg),
      })),
    }
    setRation(candidate)
    localStorage.setItem(rationKey, JSON.stringify(candidate))
  }, [currentPlans.data, rationKey])

  useEffect(() => {
    if (!ration) return
    setActual(Object.fromEntries(ration.components.map((item) => [item.feed_id, item.soll_kg ?? 0])))
  }, [ration])

  const totalSoll = useMemo(() => ration?.components.reduce((sum, item) => sum + (item.soll_kg ?? 0), 0) ?? 0, [ration])
  const totalIst = useMemo(() => Object.values(actual).reduce((sum, value) => sum + Math.max(value || 0, 0), 0), [actual])
  const latest: ActualFeedingRecord | undefined = save.data ?? history.data?.[0]
  const shakerRemainder = 100 - topPct - middlePct
  const canSave = Boolean(ration?.components.length && ration.components.every((item) => item.soll_kg != null) && shakerRemainder >= 0 && tmPct > 0 && tmPct <= 100 && (cause !== 'other' || comment.trim().length >= 10))

  if (!ration && currentPlans.isLoading) {
    return (
      <main
        className="mx-auto min-h-screen max-w-md bg-muted p-6 text-sm text-muted-foreground"
        role="region"
        aria-label="Mobile Fütterungsdokumentation Arbeitsbereich"
      >
        Aktueller Fuetterungsplan wird geladen…
      </main>
    )
  }

  if (!ration) {
    return (
      <main
        className="mx-auto min-h-screen max-w-md bg-muted p-4 text-foreground"
        role="region"
        aria-label="Mobile Fütterungsdokumentation Arbeitsbereich"
      >
        <section className="mt-12 rounded-2xl border bg-card p-6 text-center shadow-sm">
          <Wheat className="mx-auto mb-4 h-10 w-10 text-status-success" />
          <h1 className="text-xl font-bold">Kein aktueller Fuetterungsplan</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            Eine freigegebene Ration muss zuerst als Planversion publiziert werden. Geplante oder veraltete
            Versionen werden hier nicht als aktuelle Stallanweisung angeboten.
          </p>
          <Button className="mt-5 w-full" asChild>
            <a href="/futtermittel/rationsoptimierung">Zur Rationsoptimierung</a>
          </Button>
        </section>
      </main>
    )
  }

  const submit = () => save.mutate({
    plan_version_id: ration.planVersionId,
    feeding_at: new Date().toISOString(), source: 'manual', source_ref: `mobile:${commandId}`,
    cause_class: cause, comment: comment.trim() || null, supersedes_id: supersedesId,
    context: { rest_feed_kg: restKg, dry_matter_pct: tmPct,
      shaker_box: { top_pct: topPct, middle_pct: middlePct, below_8mm_pct: shakerRemainder },
      feed_temperature_c: feedTemp, ambient_temperature_c: ambientTemp },
    idempotency_key: `mobile-actual-${commandId}`,
    components: ration.components.map((item) => ({ feed_id: item.feed_id, actual_kg: actual[item.feed_id] ?? 0 })),
  })

  return <main className="mx-auto min-h-screen w-full max-w-md overflow-x-hidden bg-muted pb-28 text-foreground" role="region" aria-label="Mobile Fütterungsdokumentation Arbeitsbereich">
    <header className="sticky top-0 z-20 border-b bg-status-success px-4 py-3 text-white shadow-sm"><div className="flex items-center gap-3"><a aria-label="Zurück" href="/futtermittel/rationsoptimierung" className="rounded-full p-2 hover:bg-card/10"><ChevronLeft /></a><div><p className="text-xs text-white/90">Jetzt füttern</p><h1 className="font-bold">{ration.group.name}</h1></div></div></header>
    <div className="space-y-4 p-4">
      <section className="rounded-2xl border bg-card p-4 shadow-sm"><div className="flex items-center justify-between text-xs text-muted-foreground"><span>{ration.group.count} Tiere</span><span>Plan v{ration.planVersionNo} · {new Date(ration.updatedAt).toLocaleString('de-DE')}</span></div><div className="mt-3 grid grid-cols-3 gap-2 text-center"><div><b className="block text-lg">{totalSoll.toFixed(0)}</b><span className="text-2xs text-muted-foreground">kg FM SOLL</span></div><div><b className="block text-lg">{ration.components.length}</b><span className="text-2xs text-muted-foreground">Komponenten</span></div><div><b className="block text-lg">{ration.dosingStepKg.toLocaleString('de-DE')}</b><span className="text-2xs text-muted-foreground">kg Dosierschritt</span></div></div></section>
      <div className="grid grid-cols-3 gap-2 text-center text-2xs font-semibold"><div className={phase === 'plan' ? 'text-status-success' : 'text-muted-foreground'}>1 SOLL</div><div className={phase === 'record' ? 'text-status-success' : 'text-muted-foreground'}>2 IST</div><div className={phase === 'result' ? 'text-status-success' : 'text-muted-foreground'}>3 Kontrolle</div></div><Progress value={phase === 'plan' ? 33 : phase === 'record' ? 66 : 100} />
      {pendingCount > 0 ? <p role="status" className="rounded-xl border border-status-info/40 bg-status-info/10 p-3 text-sm text-status-info">{pendingCount} Ist-Fütterung{pendingCount > 1 ? 'en' : ''} wartet offline auf Übertragung — wird bei Verbindung automatisch gesendet.</p> : null}
      {conflictItems.map((item) => <Callout key={item.id} role="alert" variant="warning" className="rounded-xl border p-3 text-sm">
        <p className="font-semibold">{item.status === 'conflict' ? 'Konflikt bei der Übertragung' : 'Übertragung fehlgeschlagen'}</p>
        <p className="mt-1">{item.last_error ?? 'Details unbekannt.'}</p>
        <span className="mt-2 flex gap-2">
          {item.status === 'failed' ? <Button variant="outline" onClick={() => { queue.retry(item.id); setQueueItems(queue.items()); void replayQueue() }} className="min-h-touch">Erneut senden</Button> : null}
          <Button variant="ghost" onClick={() => { queue.remove(item.id); setQueueItems(queue.items()) }} className="min-h-touch">Verwerfen</Button>
        </span>
      </Callout>)}
      {queuedOffline ? <p role="status" className="rounded-xl border border-[hsl(var(--color-semantic-success-500-hsl)/0.35)] bg-[hsl(var(--color-semantic-success-50-hsl))] p-3 text-sm text-status-success">Offline gespeichert — die Ist-Fütterung wird bei Verbindung automatisch und ohne Doppelstand übertragen.</p> : null}
      {phase === 'plan' && <section className="space-y-2"><h2 className="flex items-center gap-2 font-bold"><Scale className="h-5 w-5 text-status-success" />Mischfolge und SOLL-Mengen</h2>{ration.components.map((item, index) => <div key={item.feed_id} className="flex items-center justify-between rounded-xl border bg-card p-3"><span><small className="mr-2 text-muted-foreground">{index + 1}</small>{item.name}</span><b>{item.soll_kg == null ? 'Menge unbekannt' : `${item.soll_kg.toFixed(1)} kg`}</b></div>)}{ration.components.some((item) => item.soll_kg == null) ? <p role="alert" className="rounded-xl border border-[hsl(var(--color-semantic-warning-500-hsl)/0.35)] bg-[hsl(var(--color-semantic-warning-50-hsl))] p-3 text-sm text-status-warning">Dieser Plan enthaelt eine unbekannte Zielmenge und kann mobil nicht als gefuettert dokumentiert werden.</p> : null}<Button size="lg" className="mt-3 h-12 w-full" disabled={!canSave} onClick={() => setPhase('record')}>Jetzt füttern</Button></section>}
      {phase === 'record' && <section className="space-y-4"><h2 className="flex items-center gap-2 font-bold"><ClipboardCheck className="h-5 w-5 text-status-success" />Ist-Mengen dokumentieren</h2><div className="space-y-2">{ration.components.map((item) => <NumberField key={item.feed_id} label={`${item.name} · SOLL ${item.soll_kg?.toFixed(1) ?? 'unbekannt'} kg`} value={actual[item.feed_id] ?? 0} onChange={(value) => setActual((current) => ({ ...current, [item.feed_id]: value }))} suffix="kg FM" />)}</div><div className="grid grid-cols-2 gap-2"><NumberField label="Restfutter" value={restKg} onChange={setRestKg} suffix="kg" /><NumberField label="TM gemessen" value={tmPct} onChange={setTmPct} suffix="%" /></div><h3 className="pt-2 text-sm font-bold">Schüttelbox</h3><div className="grid grid-cols-2 gap-2"><NumberField label="> 19 mm" value={topPct} onChange={setTopPct} suffix="%" /><NumberField label="8–19 mm" value={middlePct} onChange={setMiddlePct} suffix="%" /></div><p className={shakerRemainder < 0 ? 'text-xs text-status-error' : 'text-xs text-muted-foreground'}>Unter 8 mm: {shakerRemainder.toFixed(1)} % (automatisch)</p><h3 className="flex items-center gap-2 pt-2 text-sm font-bold"><Thermometer className="h-4 w-4" />Temperatur</h3><div className="grid grid-cols-2 gap-2"><NumberField label="Futtertisch" value={feedTemp} onChange={setFeedTemp} suffix="°C" /><NumberField label="Umgebung" value={ambientTemp} onChange={setAmbientTemp} suffix="°C" /></div><div className="grid gap-2 text-sm font-medium"><Label htmlFor="actual-cause">Ursache</Label><select id="actual-cause" className="h-11 rounded-xl border bg-card px-3" value={cause} onChange={(event) => setCause(event.target.value as ActualCause)}><option value="normal">Planmaessig</option><option value="stock_substitution">Bestandsbedingter Ersatz</option><option value="dosing_error">Dosierabweichung</option><option value="feed_quality">Futterqualitaet</option><option value="animal_intake">Tieraufnahme/Restfutter</option><option value="technical">Technische Ursache</option><option value="other">Sonstige Ursache</option></select></div><div className="grid gap-2 text-sm font-medium"><Label htmlFor="actual-comment">Kommentar</Label><Input id="actual-comment" value={comment} onChange={(event) => setComment(event.target.value)} placeholder={cause === 'other' ? 'Mindestens 10 Zeichen erforderlich' : 'Optionaler Kontext'} /></div>{save.error && !queuedOffline && <p role="alert" className="rounded-xl bg-[hsl(var(--color-semantic-error-50-hsl))] p-3 text-sm text-status-error">Speichern fehlgeschlagen. Verbindung, Planstatus und Eingaben prüfen; ein Retry erzeugt keinen Doppelstand.</p>}<div className="rounded-xl bg-muted p-3 text-xs text-muted-foreground">IST gesamt {totalIst.toFixed(1)} kg · SOLL {totalSoll.toFixed(1)} kg</div><Button size="lg" className="h-12 w-full" disabled={!canSave || save.isPending} onClick={submit}><Save className="mr-2 h-5 w-5" />{save.isPending ? 'Speichert…' : 'Ist-Fütterung speichern'}</Button></section>}
      {phase === 'result' && latest && <section className="space-y-4"><Callout variant="success" className="rounded-2xl border p-4"><CheckCircle2 className="mb-2 h-8 w-8 text-status-success" /><h2 className="text-lg font-bold">Ist-Fütterung gespeichert</h2><p className="text-sm text-status-success">Planversion, Komponenten und Ursache sind revisionssicher dokumentiert.</p></Callout>{latest.components.map((item) => <div key={item.id} className="rounded-xl border bg-card p-3"><div className="flex justify-between gap-3"><b>{item.feed_name ?? item.feed_id}</b><span className={item.delta_kg === 0 ? 'text-status-success' : 'text-status-warning'}>{item.delta_kg > 0 ? '+' : ''}{Number(item.delta_kg).toLocaleString('de-DE')} kg · {item.delta_pct == null ? 'Prozent nicht ableitbar' : `${Number(item.delta_pct).toLocaleString('de-DE')} %`}</span></div>{item.value_consequences.cost ? <p className="mt-1 text-xs text-muted-foreground">Kostenfolge {Number(item.value_consequences.cost.delta_eur).toLocaleString('de-DE', { style: 'currency', currency: 'EUR' })}</p> : <p className="mt-1 flex gap-1 text-xs text-status-warning"><AlertTriangle className="h-4 w-4" />Kostenfolge wegen fehlendem Preis unbekannt</p>}</div>)}<Button variant="outline" className="h-12 w-full" onClick={() => { setSupersedesId(latest.id); setCommandId(crypto.randomUUID()); setPhase('record') }}>Als neue Korrektur erfassen</Button></section>}
      <p className="text-center text-2xs text-muted-foreground">{history.data?.length ?? 0} Protokolle der letzten 14 Einträge · kein Solver auf dem Mobilgerät</p>
    </div>
  </main>
}
