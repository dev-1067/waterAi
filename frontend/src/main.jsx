import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import './styles.css'
import { AppProvider, useApp } from './lib.jsx'
import { Auth, Landing } from './pages/Public.jsx'
import Shell from './pages/Shell.jsx'
import { Dashboard, LeakLab, LiveNode } from './pages/Operations.jsx'
import { IncidentDetail, Incidents } from './pages/Incidents.jsx'
import { NetworkPage, Zones } from './pages/Network.jsx'
import { Models, Planner } from './pages/Intelligence.jsx'
import { Activity, Settings, Team } from './pages/Admin.jsx'

function Guard({ children }) {
  const { user, ready } = useApp()
  if (!ready) return <div className="boot"><span className="spinner" /></div>
  return user ? children : <Navigate to="/login" replace />
}

function Guest({ children }) {
  const { user, ready } = useApp()
  if (!ready) return <div className="boot"><span className="spinner" /></div>
  return user ? <Navigate to="/app" replace /> : children
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <AppProvider>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={<Guest><Auth mode="login" /></Guest>} />
          <Route path="/register" element={<Guest><Auth mode="register" /></Guest>} />
          <Route path="/app" element={<Guard><Shell /></Guard>}>
            <Route index element={<Dashboard />} />
            <Route path="lab" element={<LeakLab />} />
            <Route path="live" element={<LiveNode />} />
            <Route path="incidents" element={<Incidents />} />
            <Route path="incidents/:id" element={<IncidentDetail />} />
            <Route path="network" element={<NetworkPage />} />
            <Route path="zones" element={<Zones />} />
            <Route path="models" element={<Models />} />
            <Route path="planner" element={<Planner />} />
            <Route path="team" element={<Team />} />
            <Route path="activity" element={<Activity />} />
            <Route path="settings" element={<Settings />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppProvider>
    </BrowserRouter>
  </StrictMode>,
)
