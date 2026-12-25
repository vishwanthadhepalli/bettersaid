// With a Firebase config (web/.env.local) this signs in anonymously. Without one, for local
// use, it makes up a random id and keeps it in this browser.
const config = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
  appId: import.meta.env.VITE_FIREBASE_APP_ID,
};

let signIn;

async function firebaseUser() {
  const { initializeApp } = await import("firebase/app");
  const { getAuth, signInAnonymously } = await import("firebase/auth");
  const auth = getAuth(initializeApp(config));
  await auth.authStateReady();
  return auth.currentUser || (await signInAnonymously(auth)).user;
}

function localId() {
  let id = localStorage.getItem("bettersaid-user");
  if (!id) {
    id = crypto.randomUUID();
    localStorage.setItem("bettersaid-user", id);
  }
  return id;
}

export async function authHeaders() {
  if (!config.apiKey) return { "X-Local-User": localId() };
  signIn ||= firebaseUser().catch((error) => {
    signIn = undefined;
    throw error;
  });
  return { Authorization: `Bearer ${await (await signIn).getIdToken()}` };
}
