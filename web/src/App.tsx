import React, { useCallback, useEffect, useState } from 'react';
import { ShieldAlert } from 'lucide-react';
import { AuthProvider, useAuth } from './context/AuthContext';
import { AdminLoginPage } from './components/AdminLoginPage';
import { AdminPortal } from './components/AdminPortal';
import { AuthLandingPage } from './components/AuthPages';
import { CaregiverPortal } from './components/CaregiverPortal';
import { DoctorPortal } from './components/DoctorPortal';
import { PatientPortal } from './components/PatientPortal';
import { BrandMark, ToastProvider } from './components/ui';

const AccessRestrictedView: React.FC<{
  title: string;
  message: string;
  onReturn: () => void;
  onSignOut: () => void;
}> = ({ title, message, onReturn, onSignOut }) => (
  <div className="min-h-screen bg-warm-ivory flex items-center justify-center p-6">
    <div className="max-w-md w-full bg-white border border-warm-border rounded-[24px] shadow-elevated p-8 text-center space-y-4">
      <span className="w-12 h-12 mx-auto rounded-2xl bg-[#FCEEEC] border border-[#EACDC8] text-[#8E352A] flex items-center justify-center">
        <ShieldAlert className="w-6 h-6" aria-hidden="true" />
      </span>
      <h1 className="font-display text-xl font-bold text-charcoal">{title}</h1>
      <p className="text-sm text-muted-grey leading-relaxed">{message}</p>
      <div className="flex flex-col sm:flex-row gap-2.5 pt-2">
        <button type="button" onClick={onReturn} className="d360-btn-primary flex-1 h-11 text-sm">
          Return to my portal
        </button>
        <button
          type="button"
          onClick={onSignOut}
          className="flex-1 h-11 px-4 rounded-xl border border-warm-border bg-white text-sm font-semibold text-charcoal hover:bg-soft-cream transition"
        >
          Sign out
        </button>
      </div>
    </div>
  </div>
);

const RouterView: React.FC = () => {
  const { user, loading, logout } = useAuth();
  const [pathname, setPathname] = useState<string>(() => window.location.pathname || '/');

  const navigate = useCallback((to: string, replace = false) => {
    if (window.location.pathname !== to) {
      if (replace) {
        window.history.replaceState({}, '', to);
      } else {
        window.history.pushState({}, '', to);
      }
    }
    setPathname(to);
  }, []);

  useEffect(() => {
    const onPop = () => setPathname(window.location.pathname || '/');
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);

  const isAdminLoginPath = pathname === '/admin/login' || pathname === '/admin/login/';
  const isAdminPath = pathname === '/admin' || pathname.startsWith('/admin/');

  useEffect(() => {
    if (loading) return;
    if (!user && isAdminPath && !isAdminLoginPath) {
      navigate('/admin/login', true);
    } else if (user?.role === 'SUPER_ADMIN' && (isAdminLoginPath || pathname === '/')) {
      navigate('/admin', true);
    }
  }, [loading, user, isAdminPath, isAdminLoginPath, pathname, navigate]);

  if (loading) {
    return (
      <div className="min-h-screen bg-warm-ivory flex flex-col items-center justify-center gap-4">
        <div className="p-3 rounded-2xl bg-light-mint border border-mint-border shadow-card">
          <BrandMark size={44} />
        </div>
        <div className="text-center">
          <p className="font-display text-lg font-bold text-charcoal tracking-tight">Denture 360</p>
          <p className="text-sm text-muted-grey mt-0.5">Preparing your care workspace…</p>
        </div>
      </div>
    );
  }

  // Dedicated Admin Portal Login route (/admin/login)
  if (isAdminLoginPath) {
    if (!user) {
      return (
        <AdminLoginPage
          onSuccess={() => navigate('/admin', true)}
          onBackHome={() => navigate('/')}
        />
      );
    }
    if (user.role === 'SUPER_ADMIN') return <AdminPortal />;
    return (
      <AccessRestrictedView
        title="Super Admin Access Required"
        message="You are currently signed in with a non-administrator account. Sign out to authenticate on the Super Admin console."
        onReturn={() => navigate('/')}
        onSignOut={async () => {
          await logout();
          navigate('/admin/login', true);
        }}
      />
    );
  }

  // Protected Admin Portal routes (/admin, /admin/*)
  if (isAdminPath) {
    if (!user) {
      return (
        <AdminLoginPage
          onSuccess={() => navigate('/admin', true)}
          onBackHome={() => navigate('/')}
        />
      );
    }
    if (user.role !== 'SUPER_ADMIN') {
      return (
        <AccessRestrictedView
          title="Access Restricted"
          message="Only an authenticated SUPER_ADMIN account may access the Denture 360 Admin Portal."
          onReturn={() => navigate('/')}
          onSignOut={async () => {
            await logout();
            navigate('/admin/login', true);
          }}
        />
      );
    }
    return <AdminPortal />;
  }

  if (!user) return <AuthLandingPage />;
  if (user.role === 'SUPER_ADMIN') return <AdminPortal />;
  if (user.role === 'doctor') return <DoctorPortal />;
  if (user.role === 'caregiver') return <CaregiverPortal />;
  if (user.role === 'admin') {
    return (
      <AccessRestrictedView
        title="Super Admin Role Required"
        message="Legacy standard admin accounts no longer grant access to the Super Admin Portal. Please contact platform operations."
        onReturn={() => navigate('/')}
        onSignOut={async () => {
          await logout();
          navigate('/');
        }}
      />
    );
  }
  return <PatientPortal />;
};

export function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <RouterView />
      </ToastProvider>
    </AuthProvider>
  );
}

export default App;
