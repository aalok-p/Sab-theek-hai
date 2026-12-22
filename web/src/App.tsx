import { useEffect, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import { clearSession, loadSession, saveSession, type ChildSession, type ParentSession, type Session } from './storage';
import { WelcomePage } from './pages/WelcomePage';
import { ChildSignInPage } from './pages/ChildSignInPage';
import { ChildSetupPage } from './pages/ChildSetupPage';
import { ChildApp } from './pages/ChildApp';
import { ParentJoinPage } from './pages/ParentJoinPage';
import { ParentDashboardPage } from './pages/ParentDashboardPage';
import { PrivacyPage } from './pages/PrivacyPage';
import { TermsPage } from './pages/TermsPage';

function AppRoutes() {
  const [session, setSession] = useState<Session | null>(() => loadSession());
  const [pendingChild, setPendingChild] = useState<ChildSession | null>(null);
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    if (location.pathname === '/join' || location.pathname === '/privacy' || location.pathname === '/terms') return;
    if (session?.role === 'child') {
      if (location.pathname.startsWith('/child')) return;
      navigate('/child', { replace: true });
      return;
    }
    if (session?.role === 'parent') {
      if (location.pathname.startsWith('/parent')) return;
      navigate('/parent', { replace: true });
    }
  }, [session, location.pathname, navigate]);

  function persist(next: Session) {
    saveSession(next);
    setSession(next);
  }

  function logout() {
    clearSession();
    setSession(null);
    setPendingChild(null);
    navigate('/', { replace: true });
  }

  function handleChildSignedIn(next: ChildSession, needsProfile: boolean) {
    if (needsProfile) {
      setPendingChild(next);
      navigate('/child/setup');
      return;
    }
    persist(next);
    navigate('/child');
  }

  function handleChildSetup(next: ChildSession) {
    setPendingChild(null);
    persist(next);
    navigate('/child');
  }

  return (
    <Routes>
      <Route path="/" element={session ? <Navigate to={session.role === 'child' ? '/child' : '/parent'} replace /> : <WelcomePage />} />
      <Route
        path="/child/sign-in"
        element={session?.role === 'child' ? <Navigate to="/child" replace /> : <ChildSignInPage onSignedIn={handleChildSignedIn} />}
      />
      <Route
        path="/child/setup"
        element={
          pendingChild ? (
            <ChildSetupPage session={pendingChild} onBack={() => { setPendingChild(null); navigate('/child/sign-in'); }} onDone={handleChildSetup} />
          ) : (
            <Navigate to="/child/sign-in" replace />
          )
        }
      />
      <Route
        path="/child/*"
        element={session?.role === 'child' ? <ChildApp session={session} onLogout={logout} /> : <Navigate to="/" replace />}
      />
      <Route
        path="/join"
        element={<ParentJoinPage onJoined={(next) => { persist(next); navigate('/parent'); }} />}
      />
      <Route
        path="/parent"
        element={session?.role === 'parent' ? <ParentDashboardPage session={session as ParentSession} onLogout={logout} /> : <Navigate to="/join" replace />}
      />
      <Route path="/privacy" element={<PrivacyPage />} />
      <Route path="/terms" element={<TermsPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
