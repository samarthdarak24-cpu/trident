import { lazy, Suspense } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import Landing from './pages/Landing.jsx';
import Login from './pages/Login.jsx';
import Register from './pages/Register.jsx';
import ForgotPassword from './pages/ForgotPassword.jsx';
import PublicLayout from './components/PublicLayout.jsx';
import Shell from './components/Shell.jsx';
import { useAuth } from './context/AuthContext';
import { Loading } from './components/ui';

// Authenticated + secondary public pages load on demand so the initial
// bundle stays small; each chunk carries its own route entry point.
const Overview = lazy(() => import('./pages/Overview.jsx'));
const Gateway = lazy(() => import('./pages/Gateway.jsx'));
const Agents = lazy(() => import('./pages/Agents.jsx'));
const Workspace = lazy(() => import('./pages/Workspace.jsx'));
const AgentRuns = lazy(() => import('./pages/AgentRuns.jsx'));
const Evaluator = lazy(() => import('./pages/Evaluator.jsx'));
const Integrations = lazy(() => import('./pages/Integrations.jsx'));
const ConnectorCentre = lazy(() => import('./pages/ConnectorCentre.jsx'));
const ProviderStatus = lazy(() => import('./pages/ProviderStatus.jsx'));
const Tools = lazy(() => import('./pages/Tools.jsx'));
const Policies = lazy(() => import('./pages/Policies.jsx'));
const Approvals = lazy(() => import('./pages/Approvals.jsx'));
const Tests = lazy(() => import('./pages/Tests.jsx'));
const Audit = lazy(() => import('./pages/Audit.jsx'));
const Reports = lazy(() => import('./pages/Reports.jsx'));
const Users = lazy(() => import('./pages/Users.jsx'));
const Settings = lazy(() => import('./pages/Settings.jsx'));
const HowItWorks = lazy(() => import('./pages/public/HowItWorks.jsx'));
const Platform = lazy(() => import('./pages/public/Platform.jsx'));
const FAQ = lazy(() => import('./pages/public/FAQ.jsx'));

function Guard({ children }) { const { user, loading } = useAuth(); if (loading) return <div className="p-6 max-w-[1440px] mx-auto"><Loading /></div>; return user ? children : <Navigate to="/login" replace />; }

export default function App() {
  return (<Suspense fallback={<div className="p-6"><Loading /></div>}><Routes>
    <Route path="/" element={<Landing />} />
    <Route path="/login" element={<Login />} />
    <Route path="/register" element={<Register />} />
    <Route path="/forgot-password" element={<ForgotPassword />} />
    <Route element={<PublicLayout />}>
      <Route path="/how-it-works" element={<HowItWorks />} />
      <Route path="/platform" element={<Platform />} />
      <Route path="/faq" element={<FAQ />} />
    </Route>
    <Route path="/app" element={<Guard><Shell /></Guard>}>
      <Route index element={<Overview />} />
      <Route path="workspace" element={<Workspace />} />
      <Route path="runs" element={<AgentRuns />} />
      <Route path="evaluator" element={<Evaluator />} />
      <Route path="gateway" element={<Gateway />} />
      <Route path="agents" element={<Agents />} />
      <Route path="tools" element={<Tools />} />
      <Route path="policies" element={<Policies />} />
      <Route path="approvals" element={<Approvals />} />
      <Route path="tests" element={<Tests />} />
      <Route path="audit" element={<Audit />} />
      <Route path="integrations" element={<Integrations />} />
      <Route path="connectors" element={<ConnectorCentre />} />
      <Route path="providers" element={<ProviderStatus />} />
      <Route path="reports" element={<Reports />} />
      <Route path="users" element={<Users />} />
      <Route path="settings" element={<Settings />} />
    </Route>
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes></Suspense>);
}
