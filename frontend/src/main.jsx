import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { captureInitialReferral, transformVercelAnalyticsEvent } from './utils/trafficTracker';
// Integrated Vercel Analytics for tracking traffic
import { Analytics } from '@vercel/analytics/react';
import App from './App.jsx';
import './index.css';

// Capture ?ref=email before analytics/app mounts
captureInitialReferral();

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
    <Analytics beforeSend={transformVercelAnalyticsEvent} />
  </StrictMode>,
);

