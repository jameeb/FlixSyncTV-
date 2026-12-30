import { useState } from 'react';
import { useAuth } from '@/App';
import { useNavigate, useLocation } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Film, ArrowLeft } from 'lucide-react';

const LoginPage = () => {
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  
  // Get the role and redirect path from location state, or use defaults
  const authRole = location.state?.role || 'viewer';
  const redirectTo = location.state?.redirectTo || '/profiles';
  
  const [loginData, setLoginData] = useState({ email: '', password: '' });
  const [registerData, setRegisterData] = useState({ email: '', password: '', confirmPassword: '' });

  const handleLogin = async (e) => {
    e.preventDefault();
    try {
      await login(loginData.email, loginData.password);
      setLoginData({ email: '', password: '' });
      // Redirect to intended destination
      navigate(redirectTo);
    } catch (err) {
      console.error('Login error:', err);
      // Error toast is already shown by the login function in App.js
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    if (registerData.password !== registerData.confirmPassword) {
      alert('Passwords do not match');
      return;
    }
    try {
      await register(registerData.email, registerData.password, authRole);
      setRegisterData({ email: '', password: '', confirmPassword: '' });
      // Redirect to intended destination
      navigate(redirectTo);
    } catch (err) {
      console.error('Registration error:', err);
      // Error toast is already shown by the register function in App.js
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950 text-white flex items-center justify-center p-4">
      {/* Background elements - static, no animation */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <div className="absolute top-20 left-10 w-72 h-72 bg-purple-600/10 rounded-full blur-3xl"></div>
        <div className="absolute bottom-20 right-10 w-96 h-96 bg-blue-600/10 rounded-full blur-3xl"></div>
      </div>

      {/* Back button */}
      <button 
        onClick={() => navigate('/')}
        className="absolute top-6 left-6 p-2 hover:bg-white/10 rounded-lg transition-colors z-10"
        data-testid="back-to-home-btn"
        title="Back to Home"
      >
        <ArrowLeft className="w-5 h-5" />
      </button>

      {/* Login Card */}
      <div className="relative z-10 bg-slate-900/90 backdrop-blur-xl border border-slate-700 rounded-2xl p-8 w-full max-w-md shadow-2xl">
        {/* Logo & Title */}
        <div className="flex flex-col items-center mb-8">
          <div className="flex items-center gap-2 mb-4">
            <Film className="w-10 h-10 text-purple-400" />
            <span className="text-3xl font-bold gradient-text">FlixSync</span>
          </div>
          <h2 className="text-xl font-semibold text-gray-300">
            {authRole === 'creator' ? 'Creator Account' : 'Viewer Account'}
          </h2>
        </div>

        {/* Tabs for Login/Register */}
        <Tabs defaultValue="login" className="w-full">
          <TabsList className="grid w-full grid-cols-2 bg-slate-800">
            <TabsTrigger value="login">Login</TabsTrigger>
            <TabsTrigger value="register">Register</TabsTrigger>
          </TabsList>
          
          {/* Login Form */}
          <TabsContent value="login">
            <form onSubmit={handleLogin} className="space-y-4 mt-4">
              <div>
                <Label htmlFor="login-email" className="text-gray-300">Email</Label>
                <Input
                  id="login-email"
                  type="email"
                  value={loginData.email}
                  onChange={(e) => setLoginData({ ...loginData, email: e.target.value })}
                  className="bg-slate-800 border-slate-600 text-white mt-1"
                  placeholder="your@email.com"
                  required
                  data-testid="login-email-input"
                />
              </div>

              <div>
                <Label htmlFor="login-password" className="text-gray-300">Password</Label>
                <Input
                  id="login-password"
                  type="password"
                  value={loginData.password}
                  onChange={(e) => setLoginData({ ...loginData, password: e.target.value })}
                  className="bg-slate-800 border-slate-600 text-white mt-1"
                  placeholder="Enter your password"
                  required
                  data-testid="login-password-input"
                />
              </div>

              <Button 
                type="submit" 
                className="w-full bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-700 hover:to-purple-700"
                data-testid="login-submit-btn"
              >
                Sign In
              </Button>
              
              {process.env.REACT_APP_SHOW_TEST_ACCOUNT === 'true' && process.env.REACT_APP_TEST_ACCOUNT_HINT && (
                <p className="text-xs text-gray-400 text-center mt-2">
                  Test account: {process.env.REACT_APP_TEST_ACCOUNT_HINT}
                </p>
              )}
            </form>
          </TabsContent>

          {/* Register Form */}
          <TabsContent value="register">
            <form onSubmit={handleRegister} className="space-y-4 mt-4">
              <div>
                <Label htmlFor="register-email" className="text-gray-300">Email</Label>
                <Input
                  id="register-email"
                  type="email"
                  value={registerData.email}
                  onChange={(e) => setRegisterData({ ...registerData, email: e.target.value })}
                  className="bg-slate-800 border-slate-600 text-white mt-1"
                  placeholder="your@email.com"
                  required
                  data-testid="register-email-input"
                />
              </div>
              
              <div>
                <Label htmlFor="register-password" className="text-gray-300">Password</Label>
                <Input
                  id="register-password"
                  type="password"
                  value={registerData.password}
                  onChange={(e) => setRegisterData({ ...registerData, password: e.target.value })}
                  className="bg-slate-800 border-slate-600 text-white mt-1"
                  placeholder="Choose a strong password"
                  required
                  data-testid="register-password-input"
                />
              </div>

              <div>
                <Label htmlFor="confirm-password" className="text-gray-300">Confirm Password</Label>
                <Input
                  id="confirm-password"
                  type="password"
                  value={registerData.confirmPassword}
                  onChange={(e) => setRegisterData({ ...registerData, confirmPassword: e.target.value })}
                  className="bg-slate-800 border-slate-600 text-white mt-1"
                  placeholder="Confirm your password"
                  required
                  data-testid="register-confirm-password-input"
                />
              </div>

              <Button 
                type="submit" 
                className="w-full bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-700 hover:to-purple-700"
                data-testid="register-submit-btn"
              >
                Create Account
              </Button>
            </form>
          </TabsContent>
        </Tabs>

        {/* Footer note */}
        <div className="mt-6 pt-6 border-t border-slate-700 text-center">
          <p className="text-sm text-gray-400">
            By continuing, you agree to our{' '}
            <button 
              onClick={() => navigate('/policy')} 
              className="text-purple-400 hover:text-purple-300 underline"
            >
              Terms & Privacy Policy
            </button>
          </p>
        </div>
      </div>
    </div>
  );
};

export default LoginPage;
