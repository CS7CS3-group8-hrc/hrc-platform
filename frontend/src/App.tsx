import { Navigate, Route, Routes } from 'react-router'
import AppLayout from './app/AppLayout'
import RequireAccess from './auth/RequireAccess'
import RequireAuth from './auth/RequireAuth'
import AlertsPage from './features/alerts/AlertsPage'
import ApprovalPage from './features/approvals/ApprovalPage'
import DispatchPage from './features/dispatch/DispatchPage'
import LoginPage from './features/login/LoginPage'
import NetworkPage from './features/network/NetworkPage'
import NotFoundPage from './features/not-found/NotFoundPage'
import PingPanel from './features/network/PingPanel'

function App() {
  return (
    <Routes>
      {/* Outside the layout: no sidebar or top bar */}
      <Route path="/login" element={<LoginPage />} />

      {/* Everything below needs a signed-in user */}
      <Route element={<RequireAuth />}>
        <Route element={<AppLayout />}>
          <Route path="/" element={<Navigate to="/network" replace />} />

          {/* These pages also check the user's role */}
          <Route element={<RequireAccess />}>
            <Route path="/network" element={<NetworkPage />} />
            <Route path="/alerts" element={<AlertsPage />} />
            <Route path="/dispatch" element={<DispatchPage />} />
            <Route path="/approvals" element={<ApprovalPage />} />
            <Route path="/ping" element={<PingPanel />} />
          </Route>

          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Route>
    </Routes>
  )
}

export default App
