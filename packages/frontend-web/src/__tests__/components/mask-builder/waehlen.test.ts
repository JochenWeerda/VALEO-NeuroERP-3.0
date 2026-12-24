import { describe, expect, it, vi } from 'vitest'
import { waehle } from '@/components/mask-builder/runtime/waehlen'

describe('waehle', () => {
  it('uebergibt eine tel:-Adresse mit Ziffern an die Telefonie', () => {
    const oeffne = vi.fn()
    expect(waehle('tel:+494912345', oeffne)).toBe(true)
    expect(oeffne).toHaveBeenCalledWith('tel:+494912345')
  })

  it('oeffnet nichts ohne Adresse oder mit fremdem Schema', () => {
    const oeffne = vi.fn()
    for (const uri of [undefined, '', 'tel:', 'tel:12', 'javascript:alert(1)', 'https://example.invalid',
      'tel:+49 491', 'tel:0491;phone-context=x']) {
      expect(waehle(uri, oeffne)).toBe(false)
    }
    expect(oeffne).not.toHaveBeenCalled()
  })
})
