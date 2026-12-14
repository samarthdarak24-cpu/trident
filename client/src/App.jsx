import { Routes, Route, Navigate } from 'react-router-dom';
import Landing from './pages/Landing.jsx';
import Login from './pages/Login.jsx';
import Overview from './pages/Overview.jsx';
import Gateway from './pages/Gateway.jsx';
import Agents from './pages/Agents.jsx';
import Workspace from './pages/Workspace.jsx';
import AgentRuns from './pages/AgentRuns.jsx';
import Evaluator from './pages/Evaluator.jsx';
import Register from './pages/Register.jsx';
import ForgotPassword from './pages/ForgotPassword.jsx';
import Integrations from './pages/Integrations.jsx';
import ConnectorCentre from './pages/ConnectorCentre.jsx';
import ProviderStatus from './pages/ProviderStatus.jsx';
import Tools from './pages/Tools.jsx';
import Policies from './pages/Policies.jsx';
import Approvals from './pages/Approvals.jsx';
import Tests from './pages/Tests.jsx';
import Audit from './pages/Audit.jsx';
import Reports from './pages/Reports.jsx';
import Users from './pages/Users.jsx';
import Settings from './pages/Settings.jsx';
import Help from './pages/Help.jsx';
import PublicLayout from './components/PublicLayout.jsx';
import HowItWorks from './pages/public/HowItWorks.jsx';
import Platform from './pages/public/Platform.jsx';
import Roles from './pages/public/Roles.jsx';
import Pricing from './pages/public/Pricing.jsx';
import FAQ from './pages/public/FAQ.jsx';
import Shell from './components/Shell.jsx';
import { useAuth } from './context/AuthContext';
import { Loading } from './components/ui';

function Guard({ children }) { const { user, loading } = useAuth(); if (loading) return <div className="p-6 max-w-[1440px] mx-auto"><Loading /></div>; return user ? children : <Navigate to="/login" replace />; }

export default function App() {
  return (<Routes>
    <Route path="/" element={<Landing />} />
    <Route path="/login" element={<Login />} />
    <Route path="/register" element={<Register />} />
    <Route path="/forgot-password" element={<ForgotPassword />} />
    <Route element={<PublicLayout />}>
      <Route path="/how-it-works" element={<HowItWorks />} />
      <Route path="/platform" element={<Platform />} />
      <Route path="/roles" element={<Roles />} />
      <Route path="/pricing" element={<Pricing />} />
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
      <Route path="help" element={<Help />} />
    </Route>
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes>);
}
