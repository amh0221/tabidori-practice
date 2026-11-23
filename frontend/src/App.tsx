import { useEffect, useState } from 'react'
import { api } from './api/client'
import IntroScreen from './features/intro/IntroScreen'
import './App.css'

// 시작 연출 스파이크 화면 + 구석의 백엔드 연결 표시 (2차 세팅 때의 연결 확인을 유지)
export default function App() {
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
