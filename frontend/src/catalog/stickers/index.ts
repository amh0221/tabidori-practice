// 한마디 옆 스티커. 이름은 contracts/ui_parts.py 의 Sticker 와 같다 — 하나라도 빠지면 타입 검사가 멈춘다
import type { Sticker } from '../types'
import maple from './maple.svg'
import matcha from './matcha.svg'
import night from './night.svg'
import onigiri from './onigiri.svg'
import onsen from './onsen.svg'
import rain from './rain.svg'
import sakura from './sakura.svg'
import sea from './sea.svg'
import snow from './snow.svg'
import torii from './torii.svg'

export const STICKERS: Record<Sticker, { src: string; label: string }> = {
  maple: { src: maple, label: '단풍' },
  sakura: { src: sakura, label: '벚꽃' },
  matcha: { src: matcha, label: '말차' },
  rain: { src: rain, label: '비' },
  snow: { src: snow, label: '눈' },
  torii: { src: torii, label: '절 · 신사' },
  onsen: { src: onsen, label: '온천' },
  night: { src: night, label: '야경' },
  onigiri: { src: onigiri, label: '먹거리' },
  sea: { src: sea, label: '바다' },
}

export const isSticker = (v: unknown): v is Sticker =>
  typeof v === 'string' && Object.hasOwn(STICKERS, v)
