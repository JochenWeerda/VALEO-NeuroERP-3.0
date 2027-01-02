import { useState } from 'react'
import { matchesReceipt, rights, selection, toggleRight, type Right } from './feedingConsent'

type Props = {
  contextKey: string
  advisorId: string
  advisorName: string
  onGrant: (value: NonNullable<ReturnType<typeof selection>>) => Promise<unknown>
  active?: { id: string, version: number, labels: string[], validity: string }
  onRevoke: (id: string, version: number) => Promise<unknown>
}

export function FeedingConsentForm(props: Props) {
  const key = JSON.stringify([props.contextKey, props.advisorId, props.active?.id, props.active?.version])
  return <ConsentFields key={key} {...props} />
}

const labels = ['Rationen einsehen', 'Rationen berechnen', 'Entwürfe speichern', 'KI-Beratung nutzen']

function ConsentFields({ advisorId, advisorName, active, onGrant, onRevoke }: Props) {
  const [selected, setSelected] = useState<Right[]>([])
  const [duration, setDuration] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [status, setStatus] = useState<'idle' | 'pending' | 'error' | 'done'>('idle')
  const ready = active ? confirmed : selection(advisorId, selected, duration, confirmed, Date.now()) !== null
  async function submit() {
    if (!ready || status !== 'idle') return
    const payload = selection(advisorId, selected, duration, confirmed, Date.now())
    setStatus('pending')
    try {
      const expected = active ?? payload
      if (!expected) throw new Error('Invalid selection')
      const receipt = 'id' in expected
        ? await onRevoke(expected.id, expected.version)
        : await onGrant({ ...expected, permissions: [...expected.permissions] })
      if (!matchesReceipt(receipt, advisorId, expected)) throw new Error('Invalid receipt')
      setStatus('done')
    } catch {
      setStatus('error')
    }
  }
  return <form className="space-y-4" onSubmit={event => { event.preventDefault(); void submit() }}>
    <fieldset disabled={status !== 'idle'} className="grid gap-3">
      <legend className="font-semibold">Fütterungsberatung durch {advisorName}</legend>
      {active ? <>
        <ul>{active.labels.map(label => <li key={label}>{label}</li>)}</ul>
        <p>{active.validity}</p>
      </> : <>
        <p>Zum Berechnen muss der Berater die Rationen einsehen dürfen. Entwürfe und KI setzen Berechnungen voraus.</p>
        {rights.map((right, index) => <label key={right}>
          <input type="checkbox" checked={selected.includes(right)}
            disabled={(index > 0 && !selected.includes(rights[0])) || (index > 1 && !selected.includes(rights[1]))}
            onChange={() => { setSelected(toggleRight(selected, right)); setConfirmed(false) }} /> {labels[index]}
        </label>)}
        <label>Gültigkeit <select value={duration} onChange={event => { setDuration(event.target.value); setConfirmed(false) }}>
          <option value="">Bitte wählen</option><option value="30">30 Tage</option>
          <option value="90">90 Tage</option><option value="unlimited">Bis zum Widerruf</option>
        </select></label>
        <p>Sie können jederzeit widerrufen. Angebote, Bestellungen und die Aktivierung von Plänen sind ausgeschlossen.</p>
      </>}
      <label><input type="checkbox" checked={confirmed} onChange={event => setConfirmed(event.target.checked)} />
        {active ? ' Ich möchte diese Freigabe widerrufen.' : ' Ich bestätige die ausgewählten Rechte.'}</label>
      <button className="rounded border px-4 py-2 disabled:opacity-50" disabled={!ready} type="submit">
        {active ? 'Freigabe widerrufen' : 'Freigabe erteilen'}
      </button>
    </fieldset>
    {status === 'pending' && <p role="status">Wird gespeichert …</p>}
    {status === 'done' && <p role="status">Änderung bestätigt.</p>}
    {status === 'error' && <p role="alert">Änderung nicht bestätigt. Bitte laden Sie die Seite neu und prüfen Sie die Freigabe.</p>}
  </form>
}
