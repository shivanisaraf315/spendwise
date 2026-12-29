const env = import.meta.env
export const config = {
  api: (env.VITE_API_URL || 'http://127.0.0.1:8000/api/v1').replace(/\/+$/, ''),
  firebase: {
    projectId: env.VITE_FIREBASE_PROJECT_ID,
    authDomain: env.VITE_FIREBASE_AUTH_DOMAIN,
    apiKey: env.VITE_FIREBASE_API_KEY,
    appId: env.VITE_FIREBASE_APP_ID,
    messagingSenderId: env.VITE_FIREBASE_MESSAGING_SENDER_ID,
    vapidKey: env.VITE_FCM_VAPID_PUBLIC_KEY,
  },
}
