import { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '@/App';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { ArrowLeft, Trash2, User, Baby } from 'lucide-react';
import { toast } from 'sonner';

const ProfileManagement = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const action = location.state?.action || 'list';
  
  const [profiles, setProfiles] = useState([]);
  const [loading, setLoading] = useState(true);
  const [editingProfile, setEditingProfile] = useState(null);
  const [profileName, setProfileName] = useState('');
  const [isKidsMode, setIsKidsMode] = useState(false);

  useEffect(() => {
    loadProfiles();
  }, []);

  const loadProfiles = async () => {
    try {
      const res = await api.get('/profiles');
      setProfiles(res.data);
    } catch (err) {
      console.error('Failed to load profiles:', err);
      toast.error('Failed to load profiles');
    } finally {
      setLoading(false);
    }
  };

  const handleCreateProfile = async (e) => {
    e.preventDefault();
    if (!profileName.trim()) {
      toast.error('Profile name is required');
      return;
    }

    try {
      await api.post('/profiles', {
        profile_name: profileName,
        is_kids_mode: isKidsMode,
        is_guest: false
      });
      
      toast.success('Profile created successfully');
      setProfileName('');
      setIsKidsMode(false);
      await loadProfiles();
    } catch (err) {
      console.error('Failed to create profile:', err);
      toast.error(err.response?.data?.detail || 'Failed to create profile');
    }
  };

  const handleDeleteProfile = async (profileId) => {
    if (!confirm('Are you sure you want to delete this profile?')) {
      return;
    }

    try {
      await api.delete(`/profiles/${profileId}`);
      toast.success('Profile deleted successfully');
      await loadProfiles();
    } catch (err) {
      console.error('Failed to delete profile:', err);
      toast.error('Failed to delete profile');
    }
  };

  const handleBack = () => {
    navigate('/profiles');
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-black via-slate-900 to-blue-950 p-8">
      <div className="max-w-4xl mx-auto">
        {/* Header */}
        <div className="flex items-center gap-4 mb-8">
          <Button
            variant="ghost"
            size="sm"
            onClick={handleBack}
            className="text-white hover:bg-white/10"
          >
            <ArrowLeft className="w-5 h-5 mr-2" />
            Back
          </Button>
          <h1 className="text-4xl font-bold text-white">Manage Profiles</h1>
        </div>

        {loading ? (
          <div className="text-white text-center">Loading...</div>
        ) : (
          <div className="space-y-8">
            {/* Create New Profile */}
            <div className="bg-slate-800/50 backdrop-blur-sm rounded-2xl p-6 border border-slate-700">
              <h2 className="text-2xl font-semibold text-white mb-4">Create New Profile</h2>
              <form onSubmit={handleCreateProfile} className="space-y-4">
                <div>
                  <Label htmlFor="profile-name" className="text-gray-300">Profile Name</Label>
                  <Input
                    id="profile-name"
                    value={profileName}
                    onChange={(e) => setProfileName(e.target.value)}
                    placeholder="Enter profile name"
                    className="bg-slate-700 border-slate-600 text-white mt-1"
                    maxLength={20}
                  />
                </div>

                <div className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    id="kids-mode"
                    checked={isKidsMode}
                    onChange={(e) => setIsKidsMode(e.target.checked)}
                    className="w-4 h-4 rounded border-gray-600 bg-slate-700"
                  />
                  <Label htmlFor="kids-mode" className="text-gray-300 cursor-pointer">
                    Enable Kids Mode (Safe content only)
                  </Label>
                </div>

                <Button
                  type="submit"
                  className="bg-blue-600 hover:bg-blue-700 text-white"
                  disabled={profiles.length >= 5}
                >
                  Create Profile
                </Button>
                {profiles.length >= 5 && (
                  <p className="text-sm text-gray-400">Maximum 5 profiles allowed</p>
                )}
              </form>
            </div>

            {/* Existing Profiles */}
            <div className="bg-slate-800/50 backdrop-blur-sm rounded-2xl p-6 border border-slate-700">
              <h2 className="text-2xl font-semibold text-white mb-4">Your Profiles ({profiles.length}/5)</h2>
              <div className="space-y-3">
                {profiles.map((profile) => (
                  <div
                    key={profile.id}
                    className="flex items-center justify-between p-4 bg-slate-700/50 rounded-lg hover:bg-slate-700 transition-colors"
                  >
                    <div className="flex items-center gap-4">
                      <div className={`w-12 h-12 rounded-full bg-gradient-to-br ${
                        profile.is_kids_mode ? 'from-pink-500 to-purple-500' : 'from-blue-500 to-cyan-500'
                      } flex items-center justify-center`}>
                        {profile.is_kids_mode ? (
                          <Baby className="w-6 h-6 text-white" />
                        ) : (
                          <User className="w-6 h-6 text-white" />
                        )}
                      </div>
                      <div>
                        <p className="text-white font-semibold">{profile.profile_name}</p>
                        <div className="flex gap-2 mt-1">
                          {profile.is_kids_mode && (
                            <span className="text-xs px-2 py-1 bg-pink-600 rounded text-white">Kids Mode</span>
                          )}
                          {profile.last_used && (
                            <span className="text-xs text-gray-400">
                              Last used: {new Date(profile.last_used).toLocaleDateString()}
                            </span>
                          )}
                        </div>
                      </div>
                    </div>

                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleDeleteProfile(profile.id)}
                      className="text-red-400 hover:text-red-300 hover:bg-red-900/20"
                    >
                      <Trash2 className="w-4 h-4 mr-2" />
                      Delete
                    </Button>
                  </div>
                ))}
                {profiles.length === 0 && (
                  <p className="text-gray-400 text-center py-8">No profiles yet. Create one above!</p>
                )}
              </div>
            </div>

            {/* Done Button */}
            <div className="flex justify-center">
              <Button
                size="lg"
                onClick={handleBack}
                className="bg-white text-black hover:bg-gray-200 px-8"
              >
                Done
              </Button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default ProfileManagement;
