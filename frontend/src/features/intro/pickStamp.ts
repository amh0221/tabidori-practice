import { STAMP_KINDS } from './Stamp'

/** 이번 편지에 붙일 우표를 하나 뽑는다(0 ~ STAMP_KINDS-1) */
export const pickStamp = (): number => Math.floor(Math.random() * STAMP_KINDS)
