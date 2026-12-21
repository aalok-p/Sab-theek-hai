import { googleClientId } from './config';

declare global {
  interface Window {
    google?: any;
  }
}

let scriptPromise: Promise<void> | null = null;

export function googleConfigured() {
  return Boolean(googleClientId);
}

export function loadGoogleScript(): Promise<void> {
  if (window.google?.accounts?.id) return Promise.resolve();
  if (scriptPromise) return scriptPromise;
  scriptPromise = new Promise((resolve, reject) => {
    const existing = document.querySelector<HTMLScriptElement>('script[data-google-gsi="1"]');
    if (existing) {
      existing.addEventListener('load', () => resolve(), { once: true });
      existing.addEventListener('error', () => reject(new Error('Could not load Google sign-in.')), { once: true });
      return;
    }
    const script = document.createElement('script');
    script.src = 'https://accounts.google.com/gsi/client';
    script.async = true;
    script.defer = true;
    script.dataset.googleGsi = '1';
    script.onload = () => resolve();
    script.onerror = () => reject(new Error('Could not load Google sign-in.'));
    document.head.appendChild(script);
  });
  return scriptPromise;
}

export async function renderGoogleButton(
  container: HTMLElement,
  onCredential: (credential: string) => void,
  onError: (message: string) => void,
) {
  if (!googleClientId) {
    onError('Google sign-in is not configured.');
    return;
  }
  await loadGoogleScript();
  const google = window.google;
  if (!google?.accounts?.id) {
    onError('Google sign-in is unavailable.');
    return;
  }
  container.innerHTML = '';
  google.accounts.id.initialize({
    client_id: googleClientId,
    callback: (response: any) => {
      const credential = String(response?.credential || '');
      if (!credential) {
        onError('Google sign-in did not return a credential.');
        return;
      }
      onCredential(credential);
    },
    auto_select: false,
    cancel_on_tap_outside: true,
  });
  google.accounts.id.renderButton(container, {
    theme: 'outline',
    size: 'large',
    shape: 'pill',
    text: 'continue_with',
    width: 320,
  });
}
