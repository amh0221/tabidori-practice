import { describe, expect, it } from 'vitest'
import { readSse } from './sse'

const body = (...chunks: string[]) =>
  new ReadableStream<Uint8Array>({
    start(c) {
      for (const s of chunks) c.enqueue(new TextEncoder().encode(s))
      c.close()
    },
  })

async function all(b: ReadableStream<Uint8Array>) {
  const out: unknown[] = []
  for await (const x of readSse(b)) out.push(x)
  return out
}

describe('SSE 읽기', () => {
  it('조각 경계가 어디서 잘려도 JSON 하나씩 나온다', async () => {
    const text = 'data: {"type":"say","text":"단풍"}\n\ndata: {"type":"end"}\n\n'
    const pieces = text.match(/.{1,5}/gs) ?? []
    expect(await all(body(...pieces))).toEqual([{ type: 'say', text: '단풍' }, { type: 'end' }])
  })

  it('한글이 바이트 중간에서 잘려도 깨지지 않는다', async () => {
    const bytes = new TextEncoder().encode('data: {"text":"말차"}\n\n')
    const b = new ReadableStream<Uint8Array>({
      start(c) {
        c.enqueue(bytes.slice(0, 15))
        c.enqueue(bytes.slice(15))
        c.close()
      },
    })
    expect(await all(b)).toEqual([{ text: '말차' }])
  })

  it('주석 줄 · CRLF 는 넘어간다', async () => {
    expect(await all(body(': ping\r\n\r\ndata: {"a":1}\r\n\r\n'))).toEqual([{ a: 1 }])
  })
})
