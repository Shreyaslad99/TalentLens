import { Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './auth/AuthContext'
import RequireRole from './auth/RequireRole'
import { Layout } from './components'
import AdminApplicantsPage from './pages/AdminApplicantsPage'
import AdminApplicationDetailPage from './pages/AdminApplicationDetailPage'
import AdminComparePage from './pages/AdminComparePage'
import AdminJobFormPage from './pages/AdminJobFormPage'
import AdminJobsPage from './pages/AdminJobsPage'
import AdminSettingsPage from './pages/AdminSettingsPage'
import ApplyPage from './pages/ApplyPage'
import HomePage from './pages/HomePage'
import JobsPage from './pages/JobsPage'
import LoginPage from './pages/LoginPage'
import MyApplicationsPage from './pages/MyApplicationsPage'
import NotFoundPage from './pages/NotFoundPage'
import RegisterPage from './pages/RegisterPage'
import SelfCheckPage from './pages/SelfCheckPage'
import UnauthorizedPage from './pages/UnauthorizedPage'

export function AppRoutes() {
  return (
    <Layout>
      <Routes>
        {/* Public / Guest routes */}
        <Route path="/" element={<HomePage />} />
        <Route path="/jobs" element={<JobsPage />} />
        <Route path="/jobs/:jobId" element={<Navigate to="/jobs" replace />} />
        <Route
          path="/login"
          element={
            <RequireRole allowedRoles={['guest']}>
              <LoginPage />
            </RequireRole>
          }
        />
        <Route
          path="/register"
          element={
            <RequireRole allowedRoles={['guest']}>
              <RegisterPage />
            </RequireRole>
          }
        />

        {/* Candidate routes */}
        <Route
          path="/apply/:jobId"
          element={
            <RequireRole allowedRoles={['candidate']}>
              <ApplyPage />
            </RequireRole>
          }
        />
        <Route
          path="/applications"
          element={
            <RequireRole allowedRoles={['candidate']}>
              <MyApplicationsPage />
            </RequireRole>
          }
        />
        <Route
          path="/self-check"
          element={
            <RequireRole allowedRoles={['candidate']}>
              <SelfCheckPage />
            </RequireRole>
          }
        />
        <Route path="/candidate" element={<Navigate to="/applications" replace />} />
        <Route path="/candidate/applications" element={<Navigate to="/applications" replace />} />
        <Route path="/candidate/self-check" element={<Navigate to="/self-check" replace />} />

        {/* Admin routes */}
        <Route
          path="/admin"
          element={
            <RequireRole allowedRoles={['admin']}>
              <AdminJobsPage />
            </RequireRole>
          }
        />
        <Route
          path="/admin/jobs/new"
          element={
            <RequireRole allowedRoles={['admin']}>
              <AdminJobFormPage />
            </RequireRole>
          }
        />
        <Route
          path="/admin/jobs/:id/edit"
          element={
            <RequireRole allowedRoles={['admin']}>
              <AdminJobFormPage />
            </RequireRole>
          }
        />
        <Route
          path="/admin/jobs/:id/applicants"
          element={
            <RequireRole allowedRoles={['admin']}>
              <AdminApplicantsPage />
            </RequireRole>
          }
        />
        <Route
          path="/admin/applications/:id"
          element={
            <RequireRole allowedRoles={['admin']}>
              <AdminApplicationDetailPage />
            </RequireRole>
          }
        />
        <Route
          path="/admin/compare"
          element={
            <RequireRole allowedRoles={['admin']}>
              <AdminComparePage />
            </RequireRole>
          }
        />
        <Route
          path="/admin/settings"
          element={
            <RequireRole allowedRoles={['admin']}>
              <AdminSettingsPage />
            </RequireRole>
          }
        />

        <Route path="/unauthorized" element={<UnauthorizedPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Layout>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <AppRoutes />
    </AuthProvider>
  )
}
