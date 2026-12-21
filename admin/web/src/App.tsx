import { NavLink, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './auth';
import Login from './pages/Login';
import Dashboard from './pages/Dashboard';
import Leads from './pages/Leads';
import Pipeline from './pages/Pipeline';
import LeadPage from './pages/LeadPage';
import Clients from './pages/Clients';
import ClientPage from './pages/ClientPage';
import Catalogue from './pages/Catalogue';
import Team from './pages/Team';
import Audit from './pages/Audit';
import Settings from './pages/Settings';

export default function App() {
  return (
    <AuthProvider>
      <Shell />
    </AuthProvider>
  );
}

function Shell() {
  const { me, loading, can, signOut } = useAuth();
  if (loading) return <div className="boot" aria-busy="true" />;
  if (!me) return <Login />;

  const nav: [string, string, boolean][] = [
    ['/', 'Dashboard', true],
    ['/leads', 'Leads', can('leads:read')],
    ['/pipeline', 'Pipeline', can('leads:read')],
    ['/clients', 'Clients', can('clients:read')],
    ['/catalogue', 'Catalogue', can('catalogue:read')],
    ['/team', 'Team', can('users:manage')],
    ['/audit', 'Audit log', can('audit:read')],
    ['/settings', 'Settings', can('settings:write')],
  ];

  return (
    <div className="shell">
      <aside className="side">
        <div className="side__brand">
          <span className="side__mark" aria-hidden="true" />
          <span>
            YEGHNIK <em>admin</em>
          </span>
        </div>
        <nav className="side__nav" aria-label="Main">
          {nav
            .filter(([, , show]) => show)
            .map(([to, text]) => (
              <NavLink key={to} to={to} end={to === '/'}>
                {text}
              </NavLink>
            ))}
        </nav>
        <div className="side__me">
          <span className="side__name">{me.name}</span>
          <span className="side__role">{me.role}</span>
          <button className="link-btn" onClick={signOut}>
            Sign out
          </button>
        </div>
      </aside>
      <main className="main">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          {can('leads:read') && (
            <>
              <Route path="/leads" element={<Leads />} />
              <Route path="/leads/:id" element={<LeadPage />} />
              <Route path="/pipeline" element={<Pipeline />} />
            </>
          )}
          {can('clients:read') && (
            <>
              <Route path="/clients" element={<Clients />} />
              <Route path="/clients/:id" element={<ClientPage />} />
            </>
          )}
          {can('catalogue:read') && <Route path="/catalogue" element={<Catalogue />} />}
          {can('users:manage') && <Route path="/team" element={<Team />} />}
          {can('audit:read') && <Route path="/audit" element={<Audit />} />}
          {can('settings:write') && <Route path="/settings" element={<Settings />} />}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}
