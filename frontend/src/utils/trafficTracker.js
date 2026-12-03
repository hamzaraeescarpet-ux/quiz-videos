import { logEvent } from 'firebase/analytics';
import { track as vercelTrack } from '@vercel/analytics';

const REF_STORAGE_KEY = 'quizviral_ref';
const REF_LOGGED_KEY = 'quizviral_ref_logged';

function cleanRefValue(val) {
  if (!val || typeof val !== 'string') return '';
  return val.trim().toLowerCase().replace(/[^a-z0-9_-]/g, '').slice(0, 32);
}

/**
 * Captures `?ref=...` (e.g., `?ref=email`) synchronously BEFORE GA4/Firebase
 * Analytics initializes so that GA4 automatically attributes the session under
 * the Email channel (`utm_source=email&utm_medium=email`) and persists the ref
 * for Vercel Analytics pageview separation.
 */
export function captureInitialReferral() {
  if (typeof window === 'undefined') return '';

  try {
    const url = new URL(window.location.href);
    const urlRef = cleanRefValue(url.searchParams.get('ref'));
    const existingUtmSource = cleanRefValue(url.searchParams.get('utm_source'));

    if (urlRef) {
      try {
        sessionStorage.setItem(REF_STORAGE_KEY, urlRef);
      } catch {
        // Ignore storage restrictions in private browsing
      }

      // Map ?ref=email -> standard GA4 UTM params before gtag loads so GA4
      // natively classifies it under Acquisition -> Email (email / email).
      if (!existingUtmSource) {
        url.searchParams.set('utm_source', urlRef);
        url.searchParams.set('utm_medium', urlRef === 'email' ? 'email' : 'referral');
        url.searchParams.set('utm_campaign', `${urlRef}_traffic`);
        const updatedRelativeUrl = `${url.pathname}${url.search}${url.hash}`;
        window.history.replaceState(window.history.state, '', updatedRelativeUrl);
      }
      return urlRef;
    }

    // If visitor arrived in the same tab via another explicit campaign without ?ref=,
    // clear any previous ref in sessionStorage so traffic isn't misattributed.
    if (existingUtmSource) {
      try {
        sessionStorage.removeItem(REF_STORAGE_KEY);
        sessionStorage.removeItem(REF_LOGGED_KEY);
      } catch {
        // Ignore
      }
      return '';
    }

    return getActiveReferral();
  } catch {
    return '';
  }
}

export function getActiveReferral() {
  if (typeof window === 'undefined') return '';
  try {
    const params = new URLSearchParams(window.location.search);
    const urlRef = cleanRefValue(params.get('ref'));
    if (urlRef) return urlRef;
    return cleanRefValue(sessionStorage.getItem(REF_STORAGE_KEY));
  } catch {
    return '';
  }
}

/**
 * Vercel Analytics `beforeSend` middleware:
 * Vercel strips query strings (`?ref=email`) on Hobby/standard views, so we
 * map `?ref=email` traffic to `/ref/email` (and `/ref/email/<path>`) in Vercel's
 * payload without changing the user's real browser URL or breaking routing.
 */
export function transformVercelAnalyticsEvent(event) {
  if (!event || !event.url) return event;

  try {
    const parsed = new URL(event.url);
    const urlRef = cleanRefValue(parsed.searchParams.get('ref'));
    const utmSource = cleanRefValue(parsed.searchParams.get('utm_source'));

    let activeRef = urlRef;
    if (!activeRef && (!utmSource || utmSource === cleanRefValue(sessionStorage.getItem(REF_STORAGE_KEY)))) {
      activeRef = cleanRefValue(sessionStorage.getItem(REF_STORAGE_KEY));
    }

    if (activeRef && !parsed.pathname.startsWith('/ref/')) {
      const cleanPath = parsed.pathname === '/' ? '' : parsed.pathname;
      parsed.pathname = `/ref/${activeRef}${cleanPath}`;
      return {
        ...event,
        url: parsed.toString(),
      };
    }
  } catch {
    // Fallback cleanly if URL parsing fails
  }

  return event;
}

/**
 * Fires dedicated GA4 + Vercel custom events once per referral session
 * so email traffic is easily filterable under Engagement -> Events as well.
 */
export function logReferralSession(analyticsInstance, pathname = '/') {
  if (typeof window === 'undefined') return;

  const activeRef = getActiveReferral();
  if (!activeRef) return;

  try {
    if (sessionStorage.getItem(REF_LOGGED_KEY) === activeRef) {
      return;
    }
    sessionStorage.setItem(REF_LOGGED_KEY, activeRef);
  } catch {
    // Proceed if sessionStorage is blocked
  }

  if (analyticsInstance) {
    try {
      logEvent(analyticsInstance, 'referral_visit', {
        ref_source: activeRef,
        traffic_medium: activeRef === 'email' ? 'email' : 'referral',
        landing_path: pathname,
      });

      if (activeRef === 'email') {
        logEvent(analyticsInstance, 'email_traffic_visit', {
          ref: 'email',
          landing_path: pathname,
        });
      }
    } catch (err) {
      console.warn('GA4 referral event logging skipped:', err);
    }
  }

  if (activeRef === 'email') {
    try {
      vercelTrack('email_traffic', {
        ref: 'email',
        path: pathname,
      });
    } catch {
      // Ignore on Hobby or ad-blocked clients
    }
  }
}
