import { lazy, Suspense, useEffect, useState } from 'react'
import { api } from './api/client'
import IntroScreen from './features/intro/IntroScreen'
import './App.css'

// 생성형 UI 스파이크(개발 서버에서만, ?spike=genui). 결정이 나면 지운다.
// DEV 로 import 자체를 감싸야 배포 빌드에서 스파이크 파일(@a2ui/* 포함)이 빠진다
const GenuiSpike = import.meta.env.DEV ? lazy(() => import('./spike/genui/SpikePage')) : null
const spike = new URLSearchParams(location.search).get('spike') === 'genui'

// 시작 연출 스파이크 화면 + 구석의 백엔드 연결 표시 (2차 세팅 때의 연결 확인을 유지)
export default function App() {
  return spike && GenuiSpike ? (
    <Suspense fallback={null}>
      <GenuiSpike />
    </Suspense>
  ) : (
    <Main />
  )
}

function Main() {
  const [status, setStatus] = useState<'checking' | 'ok' | 'error'>('checking')

  useEffect(() => {
    api
      .health()
      .then(() => setStatus('ok'))
      .catch(() => setStatus('error'))
  }, [])

  return (
    <>
      <IntroScreen />
      <p className="health-pill" role="status">
        백엔드 {status === 'checking' ? '확인 중…' : status === 'ok' ? '정상' : '연결 실패'}
      </p>
    </>
  )
}
