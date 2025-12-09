import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '@/App';
import { Button } from '@/components/ui/button';
import { Film, Plus, User, Baby, UserCircle2 } from 'lucide-react';
import { toast } from 'sonner';

const ProfileSelector = () => {
  const { api, user } = useAuth();
  const navigate = useNavigate();
  const [profiles, setProfiles] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedProfile, setSelectedProfile] = useState(null);
  const [selectedDestination, setSelectedDestination] = useState(null);
  const [isTransitioning, setIsTransitioning] = useState(false);

  useEffect(() => {
    loadProfiles();
  }, []);

  const loadProfiles = async () => {
    try {
      const res = await api.get('/profiles');
      setProfiles(res.data);
      
      // If no profiles exist, create a default one
      if (res.data.length === 0) {
        await createDefaultProfile();
      }
    } catch (err) {
      console.error('Failed to load profiles:', err);
      toast.error('Failed to load profiles');
    } finally {
      setLoading(false);
    }
  };

  const createDefaultProfile = async () => {
    try {
      const res = await api.post('/profiles', {
        profile_name: 'My Profile',
        is_kids_mode: false,
        is_guest: false
      });
      setProfiles([res.data]);
    } catch (err) {
      console.error('Failed to create default profile:', err);
    }
  };

  const handleSelectProfile = async (profile, destination = 'flixsync') => {
    try {
      setSelectedProfile(profile);
      setSelectedDestination(destination);
      setIsTransitioning(true);
      
      // Call API to mark profile as selected
      await api.post(`/profiles/${profile.id}/select`);
      
      // Store selected profile in localStorage
      localStorage.setItem('selectedProfile', JSON.stringify(profile));
      
      // Wait for transition animation
      setTimeout(() => {
        navigate(`/${destination}`);
      }, 400);
    } catch (err) {
      console.error('Failed to select profile:', err);
      toast.error('Failed to select profile');
      setIsTransitioning(false);
    }
  };

  const handleAddProfile = () => {
    navigate('/profiles/manage', { state: { action: 'create' } });
  };

  const handleManageProfiles = () => {
    navigate('/profiles/manage');
  };

  const handleGuestMode = () => {
    const guestProfile = {
      id: 'guest',
      profile_name: 'Guest',
      is_guest: true,
      is_kids_mode: false
    };
    localStorage.setItem('selectedProfile', JSON.stringify(guestProfile));
    navigate('/flixsync');
  };

  const getProfileIcon = (profile) => {
    if (profile.is_kids_mode) return Baby;
    if (profile.is_guest) return UserCircle2;
    return User;
  };

  const getProfileColor = (profile, index) => {
    if (profile.is_kids_mode) return 'from-pink-500 to-purple-500';
    if (profile.is_guest) return 'from-gray-500 to-gray-600';
    
    const colors = [
      'from-blue-500 to-cyan-500',
      'from-purple-500 to-pink-500',
      'from-green-500 to-emerald-500',
      'from-orange-500 to-red-500',
      'from-indigo-500 to-blue-500'
    ];
    return colors[index % colors.length];
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-black via-slate-900 to-blue-950 flex items-center justify-center">
        <div className="text-white text-xl">Loading profiles...</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-black via-slate-900 to-blue-950 relative overflow-hidden">
      {/* Background noise texture */}
      <div className="absolute inset-0 opacity-5 bg-[url('data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIzMDAiIGhlaWdodD0iMzAwIj48ZmlsdGVyIGlkPSJhIiB4PSIwIiB5PSIwIj48ZmVUdXJidWxlbmNlIGJhc2VGcmVxdWVuY3k9Ii43NSIgc3RpdGNoVGlsZXM9InN0aXRjaCIgdHlwZT0iZnJhY3RhbE5vaXNlIi8+PGZlQ29sb3JNYXRyaXggdHlwZT0ic2F0dXJhdGUiIHZhbHVlcz0iMCIvPjwvZmlsdGVyPjxwYXRoIGQ9Ik0wIDBoMzAwdjMwMEgweiIgZmlsdGVyPSJ1cmwoI2EpIiBvcGFjaXR5PSIuMDUiLz48L3N2Zz4=')]"></div>
      
      {/* Animated background blobs */}
      <div className="absolute top-20 left-20 w-96 h-96 bg-blue-600/10 rounded-full blur-3xl animate-pulse"></div>
      <div className="absolute bottom-20 right-20 w-96 h-96 bg-purple-600/10 rounded-full blur-3xl animate-pulse" style={{animationDelay: '1s'}}></div>

      {/* Logo embossed behind (faint) */}
      <div className="absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2 opacity-5">
        <Film className="w-64 h-64 text-white" />
      </div>

      {/* Main Content */}
      <div className="relative z-10 flex flex-col items-center justify-center min-h-screen p-8">
        {/* Title */}
        <h1 className="text-5xl md:text-6xl font-bold text-white mb-8 text-center tracking-wide">
          Who's Watching?
        </h1>
        
        {/* Hub Selection for Creators */}
        {(user?.role === 'creator' || user?.role === 'admin') && (
          <div className="mb-8 flex gap-4">
            <p className="text-gray-300 text-lg">Choose your destination:</p>
          </div>
        )}

        {/* Profile Grid */}
        <div className={`grid grid-cols-2 md:grid-cols-${Math.min(profiles.length + 1, 4)} gap-8 mb-12 transition-all duration-300 ${isTransitioning ? 'opacity-0 scale-95' : 'opacity-100 scale-100'}`}>
          {profiles.map((profile, index) => {
            const Icon = getProfileIcon(profile);
            const isSelected = selectedProfile?.id === profile.id;
            const isCreator = user?.role === 'creator' || user?.role === 'admin';
            
            return (
              <div key={profile.id} className="flex flex-col items-center gap-4">
                <button
                  onClick={() => !isCreator && handleSelectProfile(profile, 'flixsync')}
                  disabled={isTransitioning}
                  className={`group relative flex flex-col items-center transition-all duration-300 ${
                    isSelected ? 'scale-125 z-20' : isCreator ? '' : 'hover:scale-110'
                  }`}
                >
                {/* Avatar Container */}
                <div className={`relative w-32 h-32 md:w-40 md:h-40 rounded-2xl bg-gradient-to-br ${getProfileColor(profile, index)} p-1 shadow-2xl transition-all duration-300 ${
                  isSelected ? 'ring-4 ring-white shadow-white/50' : 'group-hover:ring-4 group-hover:ring-white/50'
                }`}>
                  <div className="w-full h-full rounded-xl bg-slate-900/50 backdrop-blur-sm flex items-center justify-center">
                    {profile.avatar_url ? (
                      <img src={profile.avatar_url} alt={profile.profile_name} className="w-full h-full rounded-xl object-cover" />
                    ) : (
                      <Icon className="w-16 h-16 md:w-20 md:h-20 text-white" />
                    )}
                  </div>
                  
                  {/* Glow effect on hover */}
                  <div className="absolute inset-0 rounded-2xl bg-gradient-to-br from-white/0 to-white/0 group-hover:from-white/20 group-hover:to-white/10 transition-all duration-300"></div>
                </div>

                {/* Profile Name */}
                <div className="mt-4 text-center">
                  <p className="text-lg md:text-xl font-semibold text-white group-hover:text-gray-200 transition-colors">
                    {profile.profile_name}
                  </p>
                  {profile.is_kids_mode && (
                    <p className="text-xs text-pink-400 mt-1">Kids Mode</p>
                  )}
                </div>

                {/* Stats Tooltip (on hover) */}
                {profile.last_used && (
                  <div className="absolute -bottom-16 left-1/2 transform -translate-x-1/2 bg-slate-800/95 backdrop-blur-sm rounded-lg p-3 opacity-0 group-hover:opacity-100 transition-opacity duration-200 pointer-events-none min-w-max">
                    <p className="text-xs text-gray-300">Last used: {new Date(profile.last_used).toLocaleDateString()}</p>
                    {profile.favorite_categories.length > 0 && (
                      <p className="text-xs text-gray-400 mt-1">
                        Favorites: {profile.favorite_categories.slice(0, 2).join(', ')}
                      </p>
                    )}
                  </div>
                )}
              </button>
              
              {/* Hub Selection Buttons for Creators */}
              {isCreator && (
                <div className="flex gap-2 mt-2">
                  <Button
                    size="sm"
                    onClick={() => handleSelectProfile(profile, 'flixsync')}
                    disabled={isTransitioning}
                    className="bg-blue-600 hover:bg-blue-700 text-white text-xs"
                  >
                    FlixSyncTV
                  </Button>
                  <Button
                    size="sm"
                    onClick={() => handleSelectProfile(profile, 'creator')}
                    disabled={isTransitioning}
                    className="bg-purple-600 hover:bg-purple-700 text-white text-xs"
                  >
                    CreatorHub
                  </Button>
                </div>
              )}
            </div>
            );
          })}

          {/* Add Profile Button */}
          {profiles.length < 5 && (
            <button
              onClick={handleAddProfile}
              disabled={isTransitioning}
              className="group flex flex-col items-center transition-all duration-300 hover:scale-110"
            >
              <div className="relative w-32 h-32 md:w-40 md:h-40 rounded-2xl border-4 border-dashed border-gray-600 group-hover:border-white transition-colors duration-300 flex items-center justify-center">
                <Plus className="w-12 h-12 md:w-16 md:h-16 text-gray-600 group-hover:text-white transition-colors duration-300" />
              </div>
              <p className="mt-4 text-lg md:text-xl font-semibold text-gray-600 group-hover:text-white transition-colors">
                Add Profile
              </p>
            </button>
          )}
        </div>

        {/* Bottom Action Bar */}
        <div className="flex gap-4 mt-8">
          <Button
            variant="outline"
            size="lg"
            onClick={handleManageProfiles}
            disabled={isTransitioning}
            className="bg-transparent border-gray-600 text-white hover:bg-white/10 hover:border-white transition-all"
          >
            Manage Profiles
          </Button>
          <Button
            variant="ghost"
            size="lg"
            onClick={handleGuestMode}
            disabled={isTransitioning}
            className="text-gray-400 hover:text-white hover:bg-white/10 transition-all"
          >
            Skip (Guest)
          </Button>
        </div>
      </div>

      {/* Transition Overlay */}
      {isTransitioning && selectedProfile && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black animate-fade-in">
          <div className="animate-zoom-forward">
            <div className={`w-48 h-48 rounded-2xl bg-gradient-to-br ${getProfileColor(selectedProfile, profiles.indexOf(selectedProfile))} p-2 shadow-2xl`}>
              <div className="w-full h-full rounded-xl bg-slate-900/50 backdrop-blur-sm flex items-center justify-center">
                {selectedProfile.avatar_url ? (
                  <img src={selectedProfile.avatar_url} alt={selectedProfile.profile_name} className="w-full h-full rounded-xl object-cover" />
                ) : (
                  (() => {
                    const Icon = getProfileIcon(selectedProfile);
                    return <Icon className="w-24 h-24 text-white" />;
                  })()
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      <style jsx>{`
        @keyframes fade-in {
          from { opacity: 0; }
          to { opacity: 1; }
        }
        
        @keyframes zoom-forward {
          0% { transform: scale(1); opacity: 1; }
          50% { transform: scale(1.5); opacity: 0.8; }
          100% { transform: scale(3); opacity: 0; }
        }
        
        .animate-fade-in {
          animation: fade-in 0.2s ease-in;
        }
        
        .animate-zoom-forward {
          animation: zoom-forward 0.4s ease-out;
        }
      `}</style>
    </div>
  );
};

export default ProfileSelector;
