import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import ProtectedRoute from './components/ProtectedRoute'
import Alerts from './pages/Alerts'
import Audit from './pages/Audit'
import Cameras from './pages/Cameras'
import Dashboard from './pages/Dashboard'
import DetectionLab from './pages/DetectionLab'
import Login from './pages/Login'
import Vehicles from './pages/Vehicles'

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route
        element={
          <ProtectedRoute>
            <Layout />
          </ProtectedRoute>
        }
      >
        <Route index element={<Dashboard />} />
        <Route path="/vehicles" element={<Vehicles />} />
        <Route
          path="/detection"
          element={
            <ProtectedRoute roles={['admin', 'officer']}>
              <DetectionLab />
            </ProtectedRoute>
          }
        />
        <Route
          path="/alerts"
          element={
            <ProtectedRoute roles={['admin', 'officer']}>
              <Alerts />
            </ProtectedRoute>
          }
        />
        <Route path="/cameras" element={<Cameras />} />
        <Route
          path="/audit"
          element={
            <ProtectedRoute roles={['admin']}>
              <Audit />
            </ProtectedRoute>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
