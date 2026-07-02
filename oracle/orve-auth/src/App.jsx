import { useEffect } from 'react'
import { Routes, Route, useLocation } from 'react-router-dom'
import { AnimatePresence } from 'framer-motion'
import Welcome from './pages/Welcome.jsx'
import Login from './pages/Login.jsx'

function AppRoute() {
  useEffect(() => {
    const token = localStorage.getItem('orve_token')
    if (token) {
      localStorage.removeItem('orve_token')
    }
    window.location.href = '/'
  }, [])
  return <div style={{ background: '#000', minHeight: '100vh' }} />
}

export default function App() {
  const location = useLocation()
  const isAppRoute = location.pathname.startsWith('/app')

  // App route — clear stale token and redirect home
  if (isAppRoute) {
    return <AppRoute />
  }

  // Landing pages — show publicly
  return (
    <AnimatePresence mode="wait">
      <Routes location={location} key={location.pathname}>
        <Route path="/" element={<Welcome />} />
        <Route path="/login" element={<Login />} />
        <Route path="*" element={<Welcome />} />
      </Routes>
    </AnimatePresence>
  )
}
