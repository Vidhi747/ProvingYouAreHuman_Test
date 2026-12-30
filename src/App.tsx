import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AppProvider } from './context/AppContext';
import { LandingPage } from './pages/LandingPage';
import { ConsentPage } from './pages/ConsentPage';
import { LiveCheckPage } from './pages/LiveCheckPage';
import { LivenessPage } from './pages/LivenessPage';
import { FallbackPage } from './pages/FallbackPage';
import { MessageCheckPage } from './pages/MessageCheckPage';
import { ImageCheckPage } from './pages/ImageCheckPage';
import { VerdictPage } from './pages/VerdictPage';
import { AdminDashboard } from './pages/AdminDashboard';

export default function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/consent" element={<ConsentPage />} />
          <Route path="/live-check" element={<LiveCheckPage />} />
          <Route path="/liveness" element={<LivenessPage />} />
          <Route path="/fallback" element={<FallbackPage />} />
          <Route path="/check-message" element={<MessageCheckPage />} />
          <Route path="/check-image" element={<ImageCheckPage />} />
          <Route path="/verdict" element={<VerdictPage />} />
          <Route path="/verdict/:id" element={<VerdictPage />} />
          <Route path="/dashboard" element={<AdminDashboard />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AppProvider>
  );
}
