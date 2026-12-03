import { lazy, Suspense, useEffect } from 'react';
import { BrowserRouter, Routes, Route, useLocation } from 'react-router-dom';
import Navbar from './components/Navbar';
import Footer from './components/Footer';
import { AuthProvider } from './AuthContext';
import { analytics } from './firebase';
import { captureInitialReferral, logReferralSession } from './utils/trafficTracker';

// Lazy-loaded route components for high performance & Google Core Web Vitals (LCP/INP)
const Dashboard = lazy(() => import('./pages/Dashboard'));
const History = lazy(() => import('./pages/History'));
const Pricing = lazy(() => import('./pages/Pricing'));
const Feedback = lazy(() => import('./pages/Feedback'));
const AboutUs = lazy(() => import('./pages/AboutUs'));
const PrivacyPolicy = lazy(() => import('./pages/Privacy'));
const TermsOfService = lazy(() => import('./pages/TermsOfService'));
const RefundPolicy = lazy(() => import('./pages/RefundPolicy'));
const Success = lazy(() => import('./pages/Success'));
const Blog = lazy(() => import('./pages/Blog'));
const BlogPostDetail = lazy(() => import('./pages/BlogPostDetail'));
const ToolLandingPage = lazy(() => import('./pages/ToolLandingPage'));

// Lightweight loading spinner for code-split route transitions
function PageLoader() {
  return (
    <div className="flex items-center justify-center min-h-[50vh]">
      <div className="w-9 h-9 border-3 border-brand-500 border-t-transparent rounded-full animate-spin"></div>
    </div>
  );
}

// Logs ?ref=email sessions to GA4 & Vercel custom events
function TrafficTracker() {
  const location = useLocation();

  useEffect(() => {
    captureInitialReferral();
    logReferralSession(analytics, location.pathname);
  }, [location.pathname, location.search]);

  return null;
}

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <TrafficTracker />
        <div className="min-h-screen bg-gray-50 dark:bg-dark-900 text-gray-900 dark:text-white flex flex-col font-sans">
          <Navbar />
          <main className="flex-grow container mx-auto p-4 md:p-8">
            <Suspense fallback={<PageLoader />}>
              <Routes>
                <Route path="/" element={<Dashboard />} />
                <Route path="/history" element={<History />} />
                <Route path="/pricing" element={<Pricing />} />
                <Route path="/feedback" element={<Feedback />} />
                <Route path="/about" element={<AboutUs />} />
                <Route path="/privacy" element={<PrivacyPolicy />} />
                <Route path="/terms" element={<TermsOfService />} />
                <Route path="/refunds" element={<RefundPolicy />} />
                <Route path="/success" element={<Success />} />
                <Route path="/blog" element={<Blog />} />
                <Route path="/blog/:slug" element={<BlogPostDetail />} />
                <Route path="/tools/:slug" element={<ToolLandingPage />} />
              </Routes>
            </Suspense>
          </main>
          <Footer />
        </div>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
