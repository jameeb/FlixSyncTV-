import { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { Button } from '@/components/ui/button';
import { Trophy, Award, TrendingUp, Clock, Zap, Info } from 'lucide-react';
import { toast } from 'sonner';

const CreatorAwardsDashboard = () => {
  const { api } = useAuth();
  const [userContent, setUserContent] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedContent, setSelectedContent] = useState(null);
  const [awardDetails, setAwardDetails] = useState(null);
  const [boostStatus, setBoostStatus] = useState(null);

  useEffect(() => {
    loadCreatorContent();
  }, []);

  const loadCreatorContent = async () => {
    try {
      // Load creator's content
      const res = await api.get('/content/my-content');
      setUserContent(res.data.content || []);
      
      if (res.data.content && res.data.content.length > 0) {
        selectContent(res.data.content[0]);
      }
    } catch (err) {
      console.error('Failed to load content:', err);
      toast.error('Failed to load your content');
    } finally {
      setLoading(false);
    }
  };

  const selectContent = async (content) => {
    setSelectedContent(content);
    await loadAwardData(content.id);
  };

  const loadAwardData = async (contentId) => {
    try {
      // Get awards
      const awardsRes = await api.get(`/awards/content/${contentId}`);
      setAwardDetails(awardsRes.data);

      // Get boost status
      const boostRes = await api.get(`/awards/content/${contentId}/boost`);
      setBoostStatus(boostRes.data);
    } catch (err) {
      console.error('Failed to load award data:', err);
      setAwardDetails([]);
      setBoostStatus(null);
    }
  };

  const getTierIcon = (tier) => {
    if (tier === 'trophy') return Trophy;
    if (tier === 'plaque') return Award;
    return Award;
  };

  const getTierColor = (tier) => {
    if (tier === 'trophy') return 'from-yellow-500 to-amber-600';
    if (tier === 'plaque') return 'from-gray-400 to-gray-600';
    return 'from-blue-500 to-purple-600';
  };

  const getTierLabel = (tier) => {
    if (tier === 'trophy') return '🏆 Trophy Winner';
    if (tier === 'plaque') return '🎖️ Plaque Winner';
    return '🎗️ Nominee';
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-950 text-white p-8 flex items-center justify-center">
        <p>Loading awards dashboard...</p>
      </div>
    );
  }

  if (!userContent || userContent.length === 0) {
    return (
      <div className="min-h-screen bg-slate-950 text-white p-8">
        <div className="max-w-4xl mx-auto">
          <h1 className="text-4xl font-bold mb-4">🏆 Awards Dashboard</h1>
          <div className="bg-slate-800 rounded-lg p-8 text-center">
            <Trophy className="w-16 h-16 text-gray-500 mx-auto mb-4" />
            <p className="text-gray-400">No content found. Upload content to track awards and boosts.</p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950 text-white p-8">
      <div className="max-w-6xl mx-auto">
        {/* Header */}
        <div className="mb-8">
          <h1 className="text-4xl font-bold mb-2">🏆 Awards & Recognition</h1>
          <p className="text-gray-400">Track your awards, visibility boosts, and performance impact</p>
        </div>

        {/* Content Selector */}
        <div className="mb-6">
          <label className="block text-sm text-gray-400 mb-2">Select Content</label>
          <select
            value={selectedContent?.id || ''}
            onChange={(e) => {
              const content = userContent.find(c => c.id === e.target.value);
              if (content) selectContent(content);
            }}
            className="w-full bg-slate-800 border border-slate-700 rounded-lg px-4 py-2 text-white"
          >
            {userContent.map(content => (
              <option key={content.id} value={content.id}>
                {content.title}
              </option>
            ))}
          </select>
        </div>

        {selectedContent && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Awards & Recognition */}
            <div className="lg:col-span-2 space-y-6">
              {/* Boost Status Card */}
              {boostStatus && boostStatus.boost_active && (
                <div className="bg-gradient-to-r from-yellow-600/20 to-amber-600/20 border border-yellow-600/50 rounded-lg p-6">
                  <div className="flex items-center gap-3 mb-4">
                    <Zap className="w-6 h-6 text-yellow-400" />
                    <h2 className="text-xl font-bold">🔥 Boost Active</h2>
                  </div>
                  
                  <div className="grid grid-cols-2 gap-4 mb-4">
                    <div>
                      <p className="text-sm text-gray-400">Visibility Boost</p>
                      <p className="text-2xl font-bold text-yellow-400">+{boostStatus.boost_percentage}%</p>
                    </div>
                    <div>
                      <p className="text-sm text-gray-400">Multiplier</p>
                      <p className="text-2xl font-bold text-yellow-400">{boostStatus.boost_multiplier}x</p>
                    </div>
                  </div>

                  {boostStatus.awards && boostStatus.awards.map((award, idx) => (
                    <div key={idx} className="bg-slate-900/50 rounded-lg p-4 mb-2">
                      <div className="flex items-center justify-between">
                        <div>
                          <p className="font-semibold">{award.award_name}</p>
                          <p className="text-sm text-gray-400">+{award.boost_percentage}% boost</p>
                        </div>
                        <div className="text-right">
                          <p className="text-sm text-gray-400">
                            <Clock className="w-4 h-4 inline mr-1" />
                            {award.days_remaining} days left
                          </p>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* Awards List */}
              <div className="bg-slate-800 rounded-lg p-6">
                <h2 className="text-xl font-bold mb-4">🏅 Awards Earned</h2>
                
                {awardDetails && awardDetails.length > 0 ? (
                  <div className="space-y-4">
                    {awardDetails.map((award, idx) => {
                      const TierIcon = getTierIcon(award.tier);
                      const tierColor = getTierColor(award.tier);
                      
                      return (
                        <div key={idx} className="bg-slate-700/50 rounded-lg p-4 flex items-center gap-4">
                          <div className={`w-16 h-16 rounded-full bg-gradient-to-br ${tierColor} flex items-center justify-center`}>
                            <TierIcon className="w-8 h-8 text-white" />
                          </div>
                          <div className="flex-1">
                            <p className="font-bold text-lg">{award.award_name}</p>
                            <p className="text-sm text-gray-400">
                              {getTierLabel(award.tier)}
                              {' • '}{award.year}
                            </p>
                            {award.boost_active && (
                              <p className="text-xs text-yellow-400 mt-1">⚡ Boost Active</p>
                            )}
                            {award.award_name === 'The Phil Award' && (
                              <p className="text-xs text-gray-500 mt-1 italic">
                                Dedicated to James Avery (1945–2013)
                              </p>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <div className="text-center py-8 text-gray-500">
                    <Award className="w-12 h-12 mx-auto mb-3 opacity-50" />
                    <p>No awards yet. Keep creating great content!</p>
                  </div>
                )}
              </div>
            </div>

            {/* Performance Impact */}
            <div className="space-y-6">
              {/* Impact Stats */}
              <div className="bg-slate-800 rounded-lg p-6">
                <div className="flex items-center gap-2 mb-4">
                  <TrendingUp className="w-5 h-5 text-green-400" />
                  <h3 className="font-bold">Performance Impact</h3>
                </div>
                
                {boostStatus && boostStatus.boost_active ? (
                  <div className="space-y-4">
                    <div>
                      <p className="text-sm text-gray-400 mb-1">Visibility Increase</p>
                      <div className="bg-slate-700 h-2 rounded-full overflow-hidden">
                        <div 
                          className="bg-green-500 h-full transition-all"
                          style={{width: `${Math.min(boostStatus.boost_percentage * 10, 100)}%`}}
                        ></div>
                      </div>
                      <p className="text-xs text-gray-500 mt-1">+{boostStatus.boost_percentage}% boost active</p>
                    </div>
                    
                    <div>
                      <p className="text-sm text-gray-400">Estimated Reach</p>
                      <p className="text-2xl font-bold text-green-400">↑ {Math.round(boostStatus.boost_percentage * 1.5)}%</p>
                    </div>
                  </div>
                ) : (
                  <div className="text-center py-4">
                    <p className="text-gray-500 text-sm">No active boosts</p>
                  </div>
                )}
              </div>

              {/* Info Card */}
              <div className="bg-blue-600/10 border border-blue-600/30 rounded-lg p-6">
                <div className="flex items-center gap-2 mb-3">
                  <Info className="w-5 h-5 text-blue-400" />
                  <h3 className="font-bold">How Awards Work</h3>
                </div>
                <ul className="text-sm text-gray-400 space-y-2">
                  <li>• Win awards based on watch-time and engagement</li>
                  <li>• Get up to +10% visibility boost for 90 days</li>
                  <li>• Trophy winners get homepage placement</li>
                  <li>• Boost decays gradually over time</li>
                </ul>
                <Button
                  variant="outline"
                  size="sm"
                  className="w-full mt-4 border-blue-600 text-blue-400 hover:bg-blue-600/20"
                  onClick={() => window.open('/awards-hub', '_blank')}
                >
                  Learn More
                </Button>
              </div>

              {/* Badge Preview */}
              {awardDetails && awardDetails.length > 0 && (
                <div className="bg-slate-800 rounded-lg p-6">
                  <h3 className="font-bold mb-3">Your Badges</h3>
                  <div className="flex flex-wrap gap-2">
                    {awardDetails.map((award, idx) => (
                      <div
                        key={idx}
                        className={`px-3 py-1 rounded-full text-xs font-semibold bg-gradient-to-r ${getTierColor(award.tier)}`}
                      >
                        {award.tier === 'top' ? '🏆' : award.tier === 'mid' ? '🥈' : '🎖️'} {award.year}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default CreatorAwardsDashboard;
