// Browser sign-in session: the server keeps the login in HttpOnly cookies that page
// scripts cannot read, so nothing secret is kept in localStorage any more.
//
// What this file does for every axios instance it is given:
//  - sends cookies with each request (withCredentials)
//  - adds the X-CSRF-Token header on changes (POST/PUT/PATCH/DELETE)
//  - when a request comes back 401, renews the session once and repeats the request
import axios from 'axios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL || '';
const AUTH = `${BACKEND_URL}/api/auth`;
const UNSAFE = new Set(['post', 'put', 'patch', 'delete']);

let csrfToken = null;
let refreshing = null;

// Older versions kept the login in localStorage; remove it so it cannot be read later.
try { localStorage.removeItem('token'); } catch (e) { /* storage blocked */ }

function readCsrfCookie() {
  const m = typeof document !== 'undefined' && document.cookie.match(/(?:^|;\s*)fs_csrf=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : null;
}

export function setCsrf(token) {
  if (token) csrfToken = token;
}

export async function primeCsrf() {
  if (csrfToken) return csrfToken;
  csrfToken = readCsrfCookie();
  if (csrfToken) return csrfToken;
  try {
    const r = await axios.get(`${AUTH}/csrf`, { withCredentials: true });
    csrfToken = r.data?.csrf_token || null;
  } catch (e) { /* server unreachable; the next sign-in sets it */ }
  return csrfToken;
}

function csrfHeader() {
  return csrfToken || readCsrfCookie();
}

export async function renewSession() {
  if (!refreshing) {
    refreshing = (async () => {
      await primeCsrf();
      const r = await axios.post(`${AUTH}/refresh`, null, {
        withCredentials: true,
        headers: { 'X-CSRF-Token': csrfHeader() || '' },
      });
      setCsrf(r.data?.csrf_token);
      return r.data;
    })().finally(() => { refreshing = null; });
  }
  return refreshing;
}

export function withSession(instance) {
  instance.defaults.withCredentials = true;
  instance.interceptors.request.use((config) => {
    if (UNSAFE.has((config.method || 'get').toLowerCase())) {
      const t = csrfHeader();
      if (t) config.headers['X-CSRF-Token'] = t;
    }
    return config;
  });
  instance.interceptors.response.use(
    (response) => response,
    async (error) => {
      const cfg = error.config || {};
      const url = cfg.url || '';
      if (error.response?.status === 401 && !cfg._renewed && !url.includes('/auth/')) {
        try {
          await renewSession();
          return instance({ ...cfg, _renewed: true });
        } catch (e) { /* session really ended; fall through */ }
      }
      return Promise.reject(error);
    }
  );
  return instance;
}

export async function signOut() {
  await primeCsrf();
  try {
    await axios.post(`${AUTH}/logout`, null, {
      withCredentials: true,
      headers: { 'X-CSRF-Token': csrfHeader() || '' },
    });
  } catch (e) { /* already signed out */ }
  csrfToken = null;
}

// The same for pages that use fetch(): cookies, the CSRF header on changes, one renewal on 401.
export async function sessionFetch(url, options = {}) {
  const send = () => {
    const method = (options.method || 'GET').toLowerCase();
    const headers = new Headers(options.headers || {});
    if (UNSAFE.has(method)) {
      const t = csrfHeader();
      if (t) headers.set('X-CSRF-Token', t);
    }
    return fetch(url, { ...options, headers, credentials: 'include' });
  };
  let response = await send();
  if (response.status === 401 && !String(url).includes('/auth/')) {
    try {
      await renewSession();
      response = await send();
    } catch (e) { /* session really ended */ }
  }
  return response;
}
