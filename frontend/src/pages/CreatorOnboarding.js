import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { 
  Mic, 
  Video, 
  Film, 
  Layers, 
  ArrowRight, 
  Check, 
  Sparkles,
  Radio,
  Upload,
  Wand2
} from 'lucide-react';
import { sessionFetch } from '../lib/session';

const API_URL = process.env.REACT_APP_BACKEND_URL;

const CreatorOnboarding = ({ user, onComplete }) => {
  const navigate = useNavigate();
  const [step, setStep] = useState(1);
  const [selectedType, setSelectedType] = useState(null);
  const [options, setOptions] = useState(null);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [displayName, setDisplayName] = useState('');

  useEffect(() => {
    fetchOptions();
  }, []);

  const fetchOptions = async () => {
    try {
      const response = await sessionFetch(`${API_URL}/api/onboarding/options`);
      const data = await response.json();
      setOptions(data.options);
    } catch (error) {
      console.error('Failed to fetch options:', error);
    } finally {
      setLoading(false);
    }
  };

  const creatorTypeIcons = {
    podcast_live: <Radio className="w-12 h-12" />,
    ai_content: <Wand2 className="w-12 h-12" />,
    indie_film: <Film className="w-12 h-12" />,
    hybrid: <Layers className="w-12 h-12" />
  };

  const creatorTypeColors = {
    podcast_live: 'from-purple-500 to-pink-500',
    ai_content: 'from-cyan-500 to-blue-500',
    indie_film: 'from-amber-500 to-orange-500',
    hybrid: 'from-emerald-500 to-teal-500'
  };

  const handleSelectType = (type) => {
    setSelectedType(type);
    setStep(2);
  };

  const handleCreateProfile = async () => {
    if (!user?.id) return;
    
    setCreating(true);
    try {
      const response = await sessionFetch(`${API_URL}/api/onboarding/profile`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_id: user.id,
          creator_type: selectedType,
          display_name: displayName || user.name || 'Creator'
        })
      });
      
      const data = await response.json();
      
      if (response.ok) {
        // Complete onboarding
        await sessionFetch(`${API_URL}/api/onboarding/profile/${user.id}/complete`, {
          method: 'POST'
        });
        
        if (onComplete) {
          onComplete(data);
        } else {
          navigate('/creator');
        }
      }
    } catch (error) {
      console.error('Failed to create profile:', error);
    } finally {
      setCreating(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gray-900 flex items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-cyan-500"></div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-900 text-white">
      {/* Header */}
      <div className="bg-gradient-to-r from-gray-800 to-gray-900 border-b border-gray-700">
        <div className="max-w-6xl mx-auto px-6 py-8">
          <div className="flex items-center gap-4">
            <Sparkles className="w-10 h-10 text-cyan-400" />
            <div>
              <h1 className="text-3xl font-bold">Welcome to Creator One Cinema Studios</h1>
              <p className="text-gray-400">Let's set up your creator profile</p>
            </div>
          </div>
          
          {/* Progress Steps */}
          <div className="mt-8 flex items-center gap-4">
            <div className={`flex items-center gap-2 ${step >= 1 ? 'text-cyan-400' : 'text-gray-500'}`}>
              <div className={`w-8 h-8 rounded-full flex items-center justify-center ${
                step >= 1 ? 'bg-cyan-500 text-white' : 'bg-gray-700'
              }`}>
                {step > 1 ? <Check className="w-5 h-5" /> : '1'}
              </div>
              <span>Choose Your Path</span>
            </div>
            <div className="flex-1 h-px bg-gray-700"></div>
            <div className={`flex items-center gap-2 ${step >= 2 ? 'text-cyan-400' : 'text-gray-500'}`}>
              <div className={`w-8 h-8 rounded-full flex items-center justify-center ${
                step >= 2 ? 'bg-cyan-500 text-white' : 'bg-gray-700'
              }`}>
                {step > 2 ? <Check className="w-5 h-5" /> : '2'}
              </div>
              <span>Confirm & Start</span>
            </div>
          </div>
        </div>
      </div>

      {/* Content */}
      <div className="max-w-6xl mx-auto px-6 py-12">
        {step === 1 && (
          <div>
            <h2 className="text-2xl font-semibold mb-2">What type of content will you create?</h2>
            <p className="text-gray-400 mb-8">Choose the option that best fits your creative goals. You can upgrade to Hybrid later.</p>
            
            <div className="grid md:grid-cols-2 gap-6">
              {options && Object.entries(options).map(([type, info]) => (
                <button
                  key={type}
                  onClick={() => handleSelectType(type)}
                  className={`p-6 rounded-xl border-2 transition-all text-left hover:scale-[1.02] ${
                    selectedType === type 
                      ? 'border-cyan-500 bg-cyan-500/10' 
                      : 'border-gray-700 bg-gray-800/50 hover:border-gray-600'
                  }`}
                  data-testid={`onboarding-option-${type}`}
                >
                  <div className={`w-16 h-16 rounded-xl bg-gradient-to-br ${creatorTypeColors[type]} flex items-center justify-center mb-4 text-white`}>
                    {creatorTypeIcons[type]}
                  </div>
                  
                  <h3 className="text-xl font-semibold mb-2">{info.name}</h3>
                  <p className="text-gray-400 text-sm mb-4">{info.description}</p>
                  
                  <div className="space-y-2">
                    <p className="text-xs text-gray-500 uppercase tracking-wider">Features</p>
                    <div className="flex flex-wrap gap-2">
                      {info.features.slice(0, 4).map((feature, idx) => (
                        <span 
                          key={idx}
                          className="px-2 py-1 bg-gray-700/50 rounded text-xs text-gray-300"
                        >
                          {feature.replace(/_/g, ' ')}
                        </span>
                      ))}
                      {info.features.length > 4 && (
                        <span className="px-2 py-1 bg-gray-700/50 rounded text-xs text-gray-400">
                          +{info.features.length - 4} more
                        </span>
                      )}
                    </div>
                  </div>
                  
                  <div className="mt-4 pt-4 border-t border-gray-700">
                    <p className="text-xs text-gray-500 uppercase tracking-wider mb-2">Tools</p>
                    <p className="text-sm text-cyan-400">{info.tools.join(', ')}</p>
                  </div>
                </button>
              ))}
            </div>
          </div>
        )}

        {step === 2 && selectedType && options && (
          <div className="max-w-2xl mx-auto">
            <button 
              onClick={() => setStep(1)}
              className="text-gray-400 hover:text-white mb-6 flex items-center gap-2"
            >
              ← Back to options
            </button>
            
            <div className={`w-20 h-20 rounded-xl bg-gradient-to-br ${creatorTypeColors[selectedType]} flex items-center justify-center mb-6 text-white`}>
              {creatorTypeIcons[selectedType]}
            </div>
            
            <h2 className="text-2xl font-semibold mb-2">
              You've chosen: {options[selectedType].name}
            </h2>
            <p className="text-gray-400 mb-8">{options[selectedType].description}</p>
            
            {/* Display Name Input */}
            <div className="mb-8">
              <label className="block text-sm font-medium mb-2">Creator Display Name</label>
              <input
                type="text"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="Enter your creator name"
                className="w-full px-4 py-3 bg-gray-800 border border-gray-700 rounded-lg focus:ring-2 focus:ring-cyan-500 focus:border-transparent"
                data-testid="onboarding-display-name"
              />
            </div>
            
            {/* Features Summary */}
            <div className="bg-gray-800/50 rounded-xl p-6 mb-8">
              <h3 className="font-semibold mb-4">You'll get access to:</h3>
              <div className="grid grid-cols-2 gap-3">
                {options[selectedType].features.map((feature, idx) => (
                  <div key={idx} className="flex items-center gap-2">
                    <Check className="w-4 h-4 text-green-400" />
                    <span className="text-sm text-gray-300">{feature.replace(/_/g, ' ')}</span>
                  </div>
                ))}
              </div>
            </div>
            
            {/* Indie Film Special Info */}
            {selectedType === 'indie_film' && (
              <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl p-6 mb-8">
                <h3 className="font-semibold text-amber-400 mb-2">Indie Film Flow</h3>
                <ol className="space-y-2 text-sm text-gray-300">
                  <li className="flex items-start gap-2">
                    <span className="w-5 h-5 rounded-full bg-amber-500/20 text-amber-400 flex items-center justify-center text-xs">1</span>
                    <span>Upload your raw or finished film to Creator One Cinema Studios</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="w-5 h-5 rounded-full bg-amber-500/20 text-amber-400 flex items-center justify-center text-xs">2</span>
                    <span>Automatic S.A.C.A.R.R. Analysis (Scene, Content, Rating, Rendering)</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="w-5 h-5 rounded-full bg-amber-500/20 text-amber-400 flex items-center justify-center text-xs">3</span>
                    <span>Publish to CineVerse (VR Theater) or FlixSyncTV (Streaming)</span>
                  </li>
                </ol>
              </div>
            )}
            
            {/* Create Button */}
            <button
              onClick={handleCreateProfile}
              disabled={creating}
              className="w-full py-4 bg-gradient-to-r from-cyan-500 to-blue-600 rounded-lg font-semibold flex items-center justify-center gap-2 hover:from-cyan-600 hover:to-blue-700 transition-all disabled:opacity-50"
              data-testid="onboarding-complete-btn"
            >
              {creating ? (
                <>
                  <div className="animate-spin rounded-full h-5 w-5 border-t-2 border-b-2 border-white"></div>
                  Creating Profile...
                </>
              ) : (
                <>
                  Start Creating <ArrowRight className="w-5 h-5" />
                </>
              )}
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

export default CreatorOnboarding;
