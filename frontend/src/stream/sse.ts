// SSE 본문 읽기. EventSource 는 GET 만 되어 POST 스트림은 fetch 로 받아 직접 나눈다.
// 조각은 빈 줄로 끝나고, 한 조각의 data: 줄들을 이어 붙인 것이 JSON 하나다

export async function* readSse(body: ReadableStream<Uint8Array>): AsyncGenerator<unknown> {
  const reader = body.getReader()
  // stream: true — 한글처럼 여러 바이트인 글자가 조각 경계에서 잘려도 다음 조각과 이어 읽는다
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    buffer += decoder.decode(value, { stream: !done }).replace(/\r\n?/g, '\n')
    let cut: number
    while ((cut = buffer.indexOf('\n\n')) >= 0) {
      const block = buffer.slice(0, cut)
      buffer = buffer.slice(cut + 2)
      const data = block
        .split('\n')
        .filter((l) => l.startsWith('data:'))
        .map((l) => l.slice(5).replace(/^ /, ''))
        .join('\n')
      if (data) yield JSON.parse(data)
    }
    if (done) return
  }
}
