import { useState, useEffect, createContext, useContext } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import axios from 'axios';
import { Toaster } from '@/components/ui/sonner';
import { toast } from 'sonner';
import '@/App.css';

import LandingPage from '@/pages/LandingPage';
import LoginPage from '@/pages/LoginPage';
import PolicyDocument from '@/pages/PolicyDocument';
import ContentPolicyDashboard from '@/pages/ContentPolicyDashboard';

// FLIXSYNC PRODUCTS (Dec 22 2026): the default build (REACT_APP_PRODUCT unset or 'all') is ONE site with both
// products: FlixSyncTV at /flixsync and CreatorOne Studios as its own section at /studios (-> /creator/studios).
// Optional separate builds: REACT_APP_PRODUCT=viewer builds the FlixSyncTV app, =studios builds
// CreatorOne Studios, unset/all builds both (today's combined app). Webpack drops the other product's pages
// from a single-product build because the condition below is a build-time constant.
const PRODUCT = process.env.REACT_APP_PRODUCT || 'all';
const viewerRoutes = PRODUCT !== 'studios' ? require('@/apps/viewerRoutes').default : null;
const studiosRoutes = PRODUCT !== 'viewer' ? require('@/apps/studiosRoutes').default : null;
export const PRODUCT_NAME = PRODUCT === 'studios' ? 'CreatorOne Studios' : PRODUCT === 'viewer' ? 'FlixSyncTV' : 'FlixSyncTV + CreatorOne Studios';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const AuthContext = createContext(null);

export const useAuth = () => useContext(AuthContext);

const api = axios.create({
  baseURL: API,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  // The viewing profile and the After Dark session go to the server, which enforces every age rule itself.
  try {
    const prof = JSON.parse(localStorage.getItem('selectedProfile') || 'null');
    if (prof && prof.id) config.headers['X-Profile-Id'] = prof.id;
  } catch (e) { /* no profile chosen */ }
  const ad = sessionStorage.getItem('afterDarkSession');
  if (ad) config.headers['X-After-Dark-Session'] = ad;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    // Only handle 401 for non-auth endpoints to prevent loops
    if (error.response?.status === 401 && !error.config.url.includes('/auth/')) {
      localStorage.removeItem('token');
    }
    return Promise.reject(error);
  }
);

function App() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [authChecked, setAuthChecked] = useState(false);

  useEffect(() => {
    // Only run once
    if (authChecked) return;
    
    const token = localStorage.getItem('token');
    if (token) {
      api.get('/auth/me')
        .then(res => {
          setUser(res.data);
        })
        .catch(() => {
          localStorage.removeItem('token');
        })
        .finally(() => {
          setLoading(false);
          setAuthChecked(true);
        });
    } else {
      setLoading(false);
      setAuthChecked(true);
    }
  }, [authChecked]);

  const login = async (email, password) => {
    try {
      const res = await axios.post(`${API}/auth/login`, { email, password });
      localStorage.setItem('token', res.data.access_token);
      setUser(res.data.user);
      toast.success('Welcome back!');
      return res.data.user;
    } catch (err) {
      const errorMsg = err.response?.data?.detail || err.response?.data?.message || 'Login failed. Please check your credentials.';
      toast.error(errorMsg, {
        duration: 4000,
        position: 'top-center'
      });
      throw err;
    }
  };

  const register = async (email, password, role) => {
    try {
      const res = await axios.post(`${API}/auth/register`, { email, password, role });
      localStorage.setItem('token', res.data.access_token);
      setUser(res.data.user);
      toast.success('Account created successfully!');
      return res.data.user;
    } catch (err) {
      const errorMsg = err.response?.data?.detail || err.response?.data?.message || 'Registration failed. Please try again.';
      toast.error(errorMsg, {
        duration: 4000,
        position: 'top-center'
      });
      throw err;
    }
  };

  const logout = () => {
    localStorage.removeItem('token');
    setUser(null);
    toast.success('Logged out successfully');
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950 flex items-center justify-center">
        <div className="text-white text-xl">Loading...</div>
      </div>
    );
  }

  return (
    <AuthContext.Provider value={{ user, login, register, logout, api }}>
      <div className="App">
        <BrowserRouter>
          <Routes>
            <Route path="/" element={PRODUCT === 'studios' ? <Navigate to={user ? '/creator/studios' : '/login'} state={{ role: 'creator', redirectTo: '/creator/studios' }} /> : <LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/policy" element={<PolicyDocument />} />
            <Route
              path="/content-policy"
              element={user ? <ContentPolicyDashboard /> : <Navigate to="/login" state={{ role: 'creator', redirectTo: '/content-policy' }} />}
            />
            {viewerRoutes && viewerRoutes(user)}
            {studiosRoutes && <Route path="/studios" element={<Navigate to="/creator/studios" replace />} />}
            {studiosRoutes && studiosRoutes(user)}
          </Routes>
        </BrowserRouter>
        <Toaster position="bottom-right" richColors duration={2500} />
      </div>
    </AuthContext.Provider>
  );
}

export default App;