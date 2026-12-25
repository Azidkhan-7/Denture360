import React from 'react';
import { AuthProvider, useAuth } from './context/AuthContext';
import { AdminPortal } from './components/AdminPortal';
import { AuthLandingPage } from './components/AuthPages';
import { CaregiverPortal } from './components/CaregiverPortal';
import { DoctorPortal } from './components/DoctorPortal';
import { PatientPortal } from './components/PatientPortal';
import { BrandMark, ToastProvider } from './components/ui';

const RouterView: React.FC = () => {
  const { user, loading } = useAuth();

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

  if (!user) return <AuthLandingPage />;
  if (user.role === 'doctor') return <DoctorPortal />;
  if (user.role === 'caregiver') return <CaregiverPortal />;
  if (user.role === 'admin') return <AdminPortal />;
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
