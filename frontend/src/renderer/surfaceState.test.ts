import { describe, expect, it } from 'vitest'
import { apply, audit, empty, getPath, isFatal, resolve, toEvent } from './surfaceState'

const CAT = 'https://tabidori.dev/catalogs/paper/v1.json'
const create = (components: object[], dataModel: object = {}) => ({
  version: '1.0',
  createSurface: { surfaceId: 's', catalogId: CAT, components, dataModel },
})

describe('작은 A2UI 처리기', () => {
  it('createSurface → 부품과 데이터가 들어간다', () => {
    const st = apply(
      empty(),
      [create([{ id: 'root', component: 'Note', text: 'x' }], { a: 1 })],
      CAT,
    )
    const s = st.surfaces.get('s')!
    expect(s.components.get('root')?.component).toBe('Note')
    expect(s.data).toEqual({ a: 1 })
    expect(st.errors).toEqual([])
  })

  it('updateComponents 는 같은 id 를 바꾸고, updateDataModel 은 경로에 넣는다', () => {
    let st = apply(empty(), [create([{ id: 'root', component: 'Note', text: 'x' }])], CAT)
    st = apply(
      st,
      [
        {
          version: '1.0',
          updateComponents: {
            surfaceId: 's',
            components: [{ id: 'root', component: 'Note', text: 'y' }],
          },
        },
        {
          version: '1.0',
          updateDataModel: { surfaceId: 's', path: '/spots/a', value: { name: 'A' } },
        },
      ],
      CAT,
    )
    const s = st.surfaces.get('s')!
    expect(s.components.get('root')?.text).toBe('y')
    expect(getPath(s.data, '/spots/a/name')).toBe('A')
  })

  it('다른 카탈로그 · 다른 버전 · 모르는 메시지는 받지 않고 오류로 남긴다', () => {
    const st = apply(
      empty(),
      [
        { version: '1.0', createSurface: { surfaceId: 'x', catalogId: 'https://evil/cat.json' } },
        { version: '0.9', createSurface: { surfaceId: 'y', catalogId: CAT } },
        { version: '1.0', somethingElse: {} },
      ],
      CAT,
    )
    expect(st.surfaces.size).toBe(0)
    expect(st.errors).toHaveLength(3)
  })

  it('받은 상태는 바꾸지 않는다', () => {
    const a = apply(
      empty(),
      [create([{ id: 'root', component: 'Note', text: 'x' }], { k: 1 })],
      CAT,
    )
    apply(a, [{ version: '1.0', updateDataModel: { surfaceId: 's', path: '/k', value: 2 } }], CAT)
    expect(a.surfaces.get('s')!.data).toEqual({ k: 1 })
  })

  it('바인딩은 데이터에서 풀고, 함수 호출 · 위험한 경로는 풀지 않는다', () => {
    const data = { msg: '안녕' }
    expect(resolve({ '@path': '/msg' }, data)).toBe('안녕')
    expect(resolve('그대로', data)).toBe('그대로')
    expect(resolve({ '@call': 'formatString' }, data)).toBeUndefined()
    expect(getPath({}, '/__proto__/polluted')).toBeUndefined()
  })

  it('이벤트: context 의 바인딩을 누르는 순간 값으로 풀고, 고른 값을 붙인다', () => {
    const e = toEvent(
      { event: { name: 'add', context: { spot: { '@path': '/sel' } } } },
      { sel: 'tofukuji' },
      'c1',
      { value: '오전' },
    )
    expect(e).toEqual({
      name: 'add',
      context: { spot: 'tofukuji', value: '오전' },
      sourceComponentId: 'c1',
    })
    expect(toEvent(undefined, {}, 'c1')).toBeNull()
  })

  it('그리기 전 검사: 모르는 부품 · 없는 자식 · 순환 · 템플릿 자식 · root 없음', () => {
    const known = new Set(['Column', 'Note'])
    const s = apply(
      empty(),
      [
        create([
          { id: 'root', component: 'Column', children: ['a', 'b', 'loop', 't'] },
          { id: 'a', component: 'Banner' },
          { id: 'loop', component: 'Column', children: ['root'] },
          { id: 't', component: 'Column', children: { componentId: 'a', path: '/list' } },
        ]),
      ],
      CAT,
    ).surfaces.get('s')!
    const errs = audit(s, known)
    expect(errs).toContain('모르는 부품: Banner')
    expect(errs).toContain('없는 부품 id: b')
    expect(errs.some((m) => m.startsWith('순환'))).toBe(true)
    expect(errs).toContain('템플릿 자식은 받지 않아요: t')
    const noRoot = apply(empty(), [create([{ id: 'x', component: 'Note' }])], CAT).surfaces.get(
      's',
    )!
    expect(audit(noRoot, known)).toContain('root 가 없어요')
  })

  it('배열은 배열로 남는다 — 목록의 한 칸만 바꿔도', () => {
    let st = apply(empty(), [create([], { list: ['a', 'b'], deep: { xs: [{ v: 1 }] } })], CAT)
    st = apply(
      st,
      [
        { version: '1.0', updateDataModel: { surfaceId: 's', path: '/list/0', value: 'z' } },
        { version: '1.0', updateDataModel: { surfaceId: 's', path: '/deep/xs/0/v', value: 2 } },
      ],
      CAT,
    )
    const d = st.surfaces.get('s')!.data
    expect(d.list).toEqual(['z', 'b'])
    expect(Array.isArray((d.deep as { xs: unknown }).xs)).toBe(true)
    expect(getPath(d, '/deep/xs/0/v')).toBe(2)
  })

  it('루트 데이터는 객체만 받는다', () => {
    let st = apply(empty(), [create([], { k: 1 })], CAT)
    st = apply(
      st,
      [{ version: '1.0', updateDataModel: { surfaceId: 's', path: '/', value: 'xy' } }],
      CAT,
    )
    expect(st.surfaces.get('s')!.data).toEqual({ k: 1 })
    expect(st.errors).toContain('루트 데이터는 객체여야 해요')
  })

  it('같은 화면을 다시 만들면 받지 않는다 — 바꿀 때는 updateComponents', () => {
    let st = apply(empty(), [create([{ id: 'root', component: 'Note', text: '처음' }])], CAT)
    st = apply(st, [create([{ id: 'root', component: 'Note', text: '덮어쓰기' }])], CAT)
    expect(st.surfaces.get('s')!.components.get('root')?.text).toBe('처음')
    expect(st.errors).toContain('이미 있는 화면: s')
  })

  it('순환 · root 없음은 화면째 대체, 모르는 부품 · 없는 자식은 그 자리만', () => {
    expect(isFatal('root 가 없어요')).toBe(true)
    expect(isFatal('순환: root → loop → root')).toBe(true)
    expect(isFatal('모르는 부품: Banner')).toBe(false)
    expect(isFatal('없는 부품 id: b')).toBe(false)
  })
})
