import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import '@fontsource/mukta/latin-400.css'
import '@fontsource/mukta/latin-500.css'
import '@fontsource/mukta/latin-600.css'
import '@fontsource/mukta/latin-700.css'
import '@fontsource/mukta/latin-800.css'
import '@fontsource/mukta/devanagari-400.css'
import '@fontsource/mukta/devanagari-600.css'
import '@fontsource/mukta/devanagari-700.css'
import '@fontsource/fraunces/latin-600.css'
import '@fontsource/fraunces/latin-700.css'
import '@fontsource/ibm-plex-sans-devanagari/devanagari-400.css'
import '@fontsource/ibm-plex-sans-devanagari/devanagari-600.css'
import '@fontsource/ibm-plex-mono/latin-500.css'
import './styles.css'
import './fx.js'
import { AppProvider, useApp } from './lib.jsx'
import { Auth, Landing } from './pages/Public.jsx'
import Shell from './pages/Shell.jsx'
import Overview from './pages/Overview.jsx'
import { Drill, LiveNode } from './pages/Lab.jsx'
import { Board, IncidentDetail, Incidents } from './pages/Incidents.jsx'
import { PublicReport, Reports } from './pages/Residents.jsx'
import { NetworkPage, Risk, Zones } from './pages/Network.jsx'
import { Impact, Models, Planner } from './pages/Insights.jsx'
import { Activity, Settings, System, Team } from './pages/Admin.jsx'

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
          <Route path="/report" element={<PublicReport />} />
          <Route path="/login" element={<Guest><Auth mode="login" /></Guest>} />
          <Route path="/register" element={<Guest><Auth mode="register" /></Guest>} />
          <Route path="/app" element={<Guard><Shell /></Guard>}>
            <Route index element={<Overview />} />
            <Route path="lab" element={<Drill />} />
            <Route path="lab/live" element={<LiveNode />} />
            <Route path="incidents" element={<Incidents />} />
            <Route path="incidents/board" element={<Board />} />
            <Route path="incidents/:id" element={<IncidentDetail />} />
            <Route path="reports" element={<Reports />} />
            <Route path="network" element={<NetworkPage />} />
            <Route path="network/zones" element={<Zones />} />
            <Route path="network/risk" element={<Risk />} />
            <Route path="insights" element={<Impact />} />
            <Route path="insights/models" element={<Models />} />
            <Route path="insights/planner" element={<Planner />} />
            <Route path="admin" element={<Settings />} />
            <Route path="admin/team" element={<Team />} />
            <Route path="admin/activity" element={<Activity />} />
            <Route path="admin/system" element={<System />} />
            <Route path="*" element={<Navigate to="/app" replace />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppProvider>
    </BrowserRouter>
  </StrictMode>,
)
