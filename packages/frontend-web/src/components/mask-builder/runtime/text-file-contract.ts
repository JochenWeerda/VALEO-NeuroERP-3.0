import type { ScreenFieldDefinition, TextFileContentContract } from '../schema'

export const MAX_TEXT_FILE_BYTES = 1_048_576
export const MAX_BINARY_FILE_BYTES = 10_485_760

/** Erlaubte Endungen und Obergrenze je Kodierung; Binaerdateien muessen mit ihrer Signatur beginnen. */
const VARIANTS = {
  'utf-8': { extensions: ['.csv', '.txt'], maxBytes: MAX_TEXT_FILE_BYTES },
  base64: { extensions: ['.pdf', '.xlsx'], maxBytes: MAX_BINARY_FILE_BYTES },
} as const
const SIGNATURES: Record<string, number[]> = { '.pdf': [0x25, 0x50, 0x44, 0x46, 0x2d], '.xlsx': [0x50, 0x4b, 0x03, 0x04] }
const BASE64 = /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/

export function validTextFileContract(value: unknown, fieldType: unknown): value is TextFileContentContract {
  if (fieldType !== 'file' || !value || typeof value !== 'object' || Array.isArray(value)) return false
  const item = value as Record<string, unknown>
  const variant = typeof item.encoding === 'string' && Object.prototype.hasOwnProperty.call(VARIANTS, item.encoding)
    ? VARIANTS[item.encoding as keyof typeof VARIANTS] : undefined
  if (!variant) return false
  const allowed: readonly string[] = variant.extensions
  return Object.keys(item).length === 3 && Object.keys(item).every(key => ['encoding', 'maxBytes', 'accept'].includes(key))
    && typeof item.maxBytes === 'number' && Number.isInteger(item.maxBytes)
    && item.maxBytes > 0 && item.maxBytes <= variant.maxBytes
    && Array.isArray(item.accept) && item.accept.length > 0 && item.accept.length <= allowed.length
    && new Set(item.accept).size === item.accept.length
    && item.accept.every(extension => typeof extension === 'string' && allowed.includes(extension))
}

/** JSON metadata may contain fields in tabs, tables or action inputs. */
export function validTextFileDefinitions(value: unknown): boolean {
  if (!value || typeof value !== 'object') return true
  if (Array.isArray(value)) return value.every(validTextFileDefinitions)
  const node = value as Record<string, unknown>
  if (Object.prototype.hasOwnProperty.call(node, 'fileContent') && !validTextFileContract(node.fileContent, node.type)) return false
  return Object.values(node).every(validTextFileDefinitions)
}

/** Bytes hinter einem Base64-Text ohne Dekodierung (je 4 Zeichen 3 Bytes, abzueglich Fuellzeichen). */
function base64Bytes(value: string): number {
  return (value.length / 4) * 3 - (value.endsWith('==') ? 2 : value.endsWith('=') ? 1 : 0)
}

export function validTextFileValue(field: ScreenFieldDefinition, value: unknown): boolean {
  if (!validTextFileContract(field.fileContent, field.type)) return false
  // null is the transient pending/invalid selection. It must block optional fields too.
  if (value === undefined || value === '') return !field.required
  if (typeof value !== 'string') return false
  if (field.fileContent.encoding === 'base64') {
    return BASE64.test(value) && base64Bytes(value) >= 1 && base64Bytes(value) <= field.fileContent.maxBytes
  }
  if (value.length > field.fileContent.maxBytes) return false
  // TextEncoder replaces malformed surrogates; reject those before measuring bytes.
  if (/[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/u.test(value)) return false
  for (const character of value) {
    const code = character.charCodeAt(0)
    if ((code < 32 && ![9, 10, 13].includes(code)) || code === 127) return false
  }
  return new TextEncoder().encode(value).byteLength <= field.fileContent.maxBytes
}

function toBase64(bytes: Uint8Array): string {
  let binary = ''
  for (let start = 0; start < bytes.length; start += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(start, start + 0x8000))
  }
  return btoa(binary)
}

export async function readTextFile(file: File, contract: TextFileContentContract): Promise<string> {
  if (!validTextFileContract(contract, 'file')) throw new Error('Die Dateivorgaben sind ungültig.')
  const name = file.name.toLowerCase()
  const extension = (contract.accept as readonly string[]).find(item => name.endsWith(item))
  if (!extension) throw new Error(`Bitte eine Datei mit ${contract.accept.join(' oder ')} auswählen.`)
  if (file.size < 1 || file.size > contract.maxBytes) throw new Error(`Die Datei muss 1 bis ${contract.maxBytes} Bytes enthalten.`)
  const bytes = await new Promise<ArrayBuffer>((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => reader.result instanceof ArrayBuffer ? resolve(reader.result) : reject(new Error('Die Datei konnte nicht gelesen werden.'))
    reader.onerror = () => reject(new Error('Die Datei konnte nicht gelesen werden.'))
    reader.onabort = () => reject(new Error('Das Lesen der Datei wurde abgebrochen.'))
    reader.readAsArrayBuffer(file)
  })
  if (bytes.byteLength < 1 || bytes.byteLength > contract.maxBytes) throw new Error('Die Dateigröße ist ungültig.')
  if (contract.encoding === 'base64') {
    const inhalt = new Uint8Array(bytes)
    const signatur = SIGNATURES[extension] ?? []
    if (!signatur.every((byte, index) => inhalt[index] === byte)) {
      throw new Error(`Die Datei ist kein gültiges ${extension.slice(1).toUpperCase()}-Dokument.`)
    }
    return toBase64(inhalt)
  }
  let text: string
  try { text = new TextDecoder('utf-8', { fatal: true }).decode(bytes) } catch { throw new Error('Die Datei muss gültigen UTF-8-Text enthalten.') }
  if (!text || !validTextFileValue({ key: 'file', label: 'Datei', type: 'file', required: true, fileContent: contract }, text)) {
    throw new Error('Die Datei enthält keinen gültigen Text oder unzulässige Steuerzeichen.')
  }
  return text
}
