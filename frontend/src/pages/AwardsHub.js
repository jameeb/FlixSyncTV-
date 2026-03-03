import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { 
  Trophy, Award, Star, Film, Tv, Crown, Medal,
  Calendar, TrendingUp, Play, ChevronRight, Sparkles,
  Home, ArrowLeft
} from 'lucide-react';

const API = process.env.REACT_APP_BACKEND_URL;

// Award display configurations
const AWARD_CONFIG = {
  // Film Trophies (Top Tier)
  the_phil_award: { name: 'The Phil Award', icon: Trophy, color: 'from-yellow-500 to-amber-600', tier: 'trophy', category: 'film' },
  the_gold_screen: { name: 'The Gold Screen', icon: Trophy, color: 'from-yellow-400 to-orange-500', tier: 'trophy', category: 'film' },
  the_film_honors: { name: 'The Film Honors', icon: Trophy, color: 'from-amber-500 to-yellow-600', tier: 'trophy', category: 'film' },
  
  // TV Trophies (Top Tier)
  the_gold_broadcast: { name: 'The Gold Broadcast', icon: Trophy, color: 'from-purple-500 to-pink-600', tier: 'trophy', category: 'tv' },
  the_broadcast_awards: { name: 'The Broadcast Awards', icon: Trophy, color: 'from-blue-500 to-purple-600', tier: 'trophy', category: 'tv' },
  the_tv_honors: { name: 'The TV Honors', icon: Trophy, color: 'from-indigo-500 to-blue-600', tier: 'trophy', category: 'tv' },
  
  // Film Plaques (Mid-Tier)
  motion_picture_awards: { name: 'Motion Picture Awards', icon: Award, color: 'from-slate-400 to-slate-600', tier: 'plaque', category: 'film' },
  cinema_excellence_awards: { name: 'Cinema Excellence Awards', icon: Award, color: 'from-zinc-400 to-zinc-600', tier: 'plaque', category: 'film' },
  film_achievement_awards: { name: 'Film Achievement Awards', icon: Award, color: 'from-gray-400 to-gray-600', tier: 'plaque', category: 'film' },
  screen_arts_awards: { name: 'Screen Arts Awards', icon: Medal, color: 'from-stone-400 to-stone-600', tier: 'plaque', category: 'film' },
  motion_arts_honors: { name: 'Motion Arts Honors', icon: Medal, color: 'from-neutral-400 to-neutral-600', tier: 'plaque', category: 'film' },
  cinematic_excellence_honors: { name: 'Cinematic Excellence Honors', icon: Medal, color: 'from-slate-500 to-slate-700', tier: 'plaque', category: 'film' },
  
  // TV Plaques (Mid-Tier)
  television_excellence_awards: { name: 'Television Excellence Awards', icon: Award, color: 'from-cyan-400 to-cyan-600', tier: 'plaque', category: 'tv' },
  broadcast_achievement_awards: { name: 'Broadcast Achievement Awards', icon: Award, color: 'from-teal-400 to-teal-600', tier: 'plaque', category: 'tv' },
  screen_performance_awards: { name: 'Screen Performance Awards', icon: Medal, color: 'from-emerald-400 to-emerald-600', tier: 'plaque', category: 'tv' },
  serialized_content_awards: { name: 'Serialized Content Awards', icon: Medal, color: 'from-green-400 to-green-600', tier: 'plaque', category: 'tv' },
  broadcast_arts_honors: { name: 'Broadcast Arts Honors', icon: Medal, color: 'from-sky-400 to-sky-600', tier: 'plaque', category: 'tv' },
  television_production_awards: { name: 'Television Production Awards', icon: Award, color: 'from-blue-400 to-blue-600', tier: 'plaque', category: 'tv' },
};

const AwardsHub = () => {
  const navigate = useNavigate();
  const [winners, setWinners] = useState([]);
  const [awardWinningContent, setAwardWinningContent] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedYear, setSelectedYear] = useState(new Date().getFullYear());
  const [selectedCategory, setSelectedCategory] = useState('all');

  useEffect(() => {
    fetchAwardsData();
  }, [selectedYear]);

  const fetchAwardsData = async () => {
    setLoading(true);
    try {
      const [winnersRes, contentRes] = await Promise.all([
        axios.get(`${API}/api/awards/winners?year=${selectedYear}&limit=100`),
        axios.get(`${API}/api/awards/discovery/award-winning?limit=50`)
      ]);
      
      setWinners(winnersRes.data || []);
      setAwardWinningContent(contentRes.data?.content || []);
    } catch (err) {
      console.error('Failed to fetch awards data:', err);
      // Set mock data for display
      setWinners([]);
      setAwardWinningContent([]);
    } finally {
      setLoading(false);
    }
  };

  const filteredWinners = winners.filter(winner => {
    if (selectedCategory === 'all') return true;
    const config = AWARD_CONFIG[winner.award_type];
    return config?.category === selectedCategory;
  });

  const trophyWinners = filteredWinners.filter(w => AWARD_CONFIG[w.award_type]?.tier === 'trophy');
  const plaqueWinners = filteredWinners.filter(w => AWARD_CONFIG[w.award_type]?.tier === 'plaque');

  const years = [2025, 2024, 2023, 2022];

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950/50 to-slate-950">
      {/* Hero Section */}
      <div className="relative overflow-hidden">
        {/* Background Effects */}
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top,_var(--tw-gradient-stops))] from-yellow-500/20 via-transparent to-transparent" />
        <div className="absolute top-20 left-1/4 w-72 h-72 bg-yellow-500/10 rounded-full blur-3xl" />
        <div className="absolute top-40 right-1/4 w-96 h-96 bg-purple-500/10 rounded-full blur-3xl" />
        
        {/* Header */}
        <header className="relative border-b border-yellow-500/20 bg-slate-900/50 backdrop-blur-sm">
          <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
            <div className="flex items-center gap-4">
              <Button 
                variant="ghost" 
                onClick={() => navigate('/')}
                className="text-white hover:bg-slate-800"
              >
                <ArrowLeft className="w-4 h-4 mr-2" />
                Back
              </Button>
            </div>
            <div className="flex items-center gap-4">
              <Button variant="ghost" onClick={() => navigate('/')}>
                <Home className="w-4 h-4 mr-2" />
                Home
              </Button>
              <Button variant="ghost" onClick={() => navigate('/flixsync')}>
                <Tv className="w-4 h-4 mr-2" />
                FlixSyncTV
              </Button>
            </div>
          </div>
        </header>

        {/* Hero Content */}
        <div className="relative max-w-7xl mx-auto px-6 py-16 text-center">
          <div className="flex justify-center mb-6">
            <div className="relative">
              <Trophy className="w-20 h-20 text-yellow-500" />
              <Sparkles className="w-8 h-8 text-yellow-400 absolute -top-2 -right-2" />
            </div>
          </div>
          <h1 className="text-5xl md:text-6xl font-bold text-white mb-4">
            <span className="bg-gradient-to-r from-yellow-400 via-amber-500 to-yellow-600 bg-clip-text text-transparent">
              FlixSync Awards
            </span>
          </h1>
          <p className="text-xl text-gray-300 max-w-2xl mx-auto mb-8">
            Celebrating excellence in streaming content. Discover award-winning films and series from our talented creators.
          </p>
          
          {/* Year Selector */}
          <div className="flex justify-center gap-2 mb-8">
            {years.map(year => (
              <Button
                key={year}
                variant={selectedYear === year ? "default" : "outline"}
                onClick={() => setSelectedYear(year)}
                className={selectedYear === year 
                  ? "bg-gradient-to-r from-yellow-500 to-amber-600 text-black font-semibold"
                  : "border-yellow-500/30 text-yellow-400 hover:bg-yellow-500/10"
                }
              >
                <Calendar className="w-4 h-4 mr-2" />
                {year}
              </Button>
            ))}
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className="max-w-7xl mx-auto px-6 py-12">
        {/* Category Tabs */}
        <Tabs defaultValue="all" onValueChange={setSelectedCategory} className="mb-12">
          <TabsList className="bg-slate-800/50 border border-yellow-500/20 p-1">
            <TabsTrigger value="all" className="data-[state=active]:bg-yellow-500/20 data-[state=active]:text-yellow-400">
              <Crown className="w-4 h-4 mr-2" />
              All Awards
            </TabsTrigger>
            <TabsTrigger value="film" className="data-[state=active]:bg-yellow-500/20 data-[state=active]:text-yellow-400">
              <Film className="w-4 h-4 mr-2" />
              Film Awards
            </TabsTrigger>
            <TabsTrigger value="tv" className="data-[state=active]:bg-yellow-500/20 data-[state=active]:text-yellow-400">
              <Tv className="w-4 h-4 mr-2" />
              TV Awards
            </TabsTrigger>
          </TabsList>
        </Tabs>

        {loading ? (
          <div className="flex justify-center items-center py-20">
            <div className="animate-spin w-12 h-12 border-4 border-yellow-500/30 border-t-yellow-500 rounded-full" />
          </div>
        ) : (
          <>
            {/* Trophy Winners Section */}
            <section className="mb-16">
              <div className="flex items-center gap-3 mb-8">
                <Trophy className="w-8 h-8 text-yellow-500" />
                <h2 className="text-3xl font-bold text-white">Trophy Winners</h2>
                <Badge className="bg-yellow-500/20 text-yellow-400 border-yellow-500/30">
                  Top Tier
                </Badge>
              </div>
              
              {trophyWinners.length > 0 ? (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                  {trophyWinners.map((winner, idx) => {
                    const config = AWARD_CONFIG[winner.award_type] || {};
                    const Icon = config.icon || Trophy;
                    return (
                      <Card 
                        key={idx} 
                        className="bg-slate-900/80 border-yellow-500/30 hover:border-yellow-500/50 transition-all cursor-pointer group overflow-hidden"
                        onClick={() => navigate(`/content/${winner.content_id}`)}
                      >
                        <div className={`h-2 bg-gradient-to-r ${config.color || 'from-yellow-500 to-amber-600'}`} />
                        <CardContent className="p-6">
                          <div className="flex items-start gap-4">
                            <div className={`p-3 rounded-xl bg-gradient-to-br ${config.color || 'from-yellow-500 to-amber-600'} text-white`}>
                              <Icon className="w-8 h-8" />
                            </div>
                            <div className="flex-1">
                              <h3 className="text-lg font-semibold text-white group-hover:text-yellow-400 transition-colors">
                                {config.name || winner.award_name}
                              </h3>
                              <p className="text-gray-400 text-sm mt-1">
                                Winner {winner.year}
                              </p>
                              <div className="flex items-center gap-2 mt-3">
                                <Badge className="bg-yellow-500/10 text-yellow-400 border-yellow-500/30">
                                  <Star className="w-3 h-3 mr-1" />
                                  Trophy
                                </Badge>
                                {winner.boost_active && (
                                  <Badge className="bg-green-500/10 text-green-400 border-green-500/30">
                                    <TrendingUp className="w-3 h-3 mr-1" />
                                    Boosted
                                  </Badge>
                                )}
                              </div>
                            </div>
                            <ChevronRight className="w-5 h-5 text-gray-500 group-hover:text-yellow-400 transition-colors" />
                          </div>
                        </CardContent>
                      </Card>
                    );
                  })}
                </div>
              ) : (
                <Card className="bg-slate-900/50 border-yellow-500/20">
                  <CardContent className="p-12 text-center">
                    <Trophy className="w-16 h-16 text-yellow-500/30 mx-auto mb-4" />
                    <h3 className="text-xl text-white mb-2">No Trophy Winners Yet</h3>
                    <p className="text-gray-400">
                      Trophy awards for {selectedYear} will be announced soon.
                    </p>
                  </CardContent>
                </Card>
              )}
            </section>

            {/* Plaque Winners Section */}
            <section className="mb-16">
              <div className="flex items-center gap-3 mb-8">
                <Award className="w-8 h-8 text-slate-400" />
                <h2 className="text-3xl font-bold text-white">Plaque Recipients</h2>
                <Badge className="bg-slate-500/20 text-slate-400 border-slate-500/30">
                  Excellence
                </Badge>
              </div>
              
              {plaqueWinners.length > 0 ? (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                  {plaqueWinners.map((winner, idx) => {
                    const config = AWARD_CONFIG[winner.award_type] || {};
                    const Icon = config.icon || Award;
                    return (
                      <Card 
                        key={idx} 
                        className="bg-slate-900/60 border-slate-600/30 hover:border-slate-500/50 transition-all cursor-pointer group"
                        onClick={() => navigate(`/content/${winner.content_id}`)}
                      >
                        <CardContent className="p-4">
                          <div className="flex items-center gap-3">
                            <div className={`p-2 rounded-lg bg-gradient-to-br ${config.color || 'from-slate-400 to-slate-600'} text-white`}>
                              <Icon className="w-5 h-5" />
                            </div>
                            <div className="flex-1 min-w-0">
                              <h4 className="text-sm font-medium text-white truncate group-hover:text-slate-300 transition-colors">
                                {config.name || winner.award_name}
                              </h4>
                              <p className="text-xs text-gray-500">{winner.year}</p>
                            </div>
                          </div>
                        </CardContent>
                      </Card>
                    );
                  })}
                </div>
              ) : (
                <Card className="bg-slate-900/50 border-slate-600/20">
                  <CardContent className="p-8 text-center">
                    <Award className="w-12 h-12 text-slate-500/30 mx-auto mb-3" />
                    <h3 className="text-lg text-white mb-1">No Plaque Recipients Yet</h3>
                    <p className="text-gray-400 text-sm">
                      Excellence awards for {selectedYear} are being evaluated.
                    </p>
                  </CardContent>
                </Card>
              )}
            </section>

            {/* Award-Winning Content Section */}
            {awardWinningContent.length > 0 && (
              <section>
                <div className="flex items-center justify-between mb-8">
                  <div className="flex items-center gap-3">
                    <Play className="w-8 h-8 text-purple-500" />
                    <h2 className="text-3xl font-bold text-white">Watch Award Winners</h2>
                  </div>
                  <Button 
                    variant="outline" 
                    onClick={() => navigate('/flixsync')}
                    className="border-purple-500/30 text-purple-400 hover:bg-purple-500/10"
                  >
                    View All
                    <ChevronRight className="w-4 h-4 ml-2" />
                  </Button>
                </div>
                
                <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-5 gap-4">
                  {awardWinningContent.slice(0, 10).map((content, idx) => (
                    <Card 
                      key={idx}
                      className="bg-slate-900/60 border-purple-500/20 hover:border-purple-500/40 transition-all cursor-pointer group overflow-hidden"
                      onClick={() => navigate(`/flixsync/watch/${content.id}`)}
                    >
                      <div className="aspect-[2/3] bg-slate-800 relative">
                        {content.thumbnail ? (
                          <img 
                            src={content.thumbnail} 
                            alt={content.title}
                            className="w-full h-full object-cover group-hover:scale-105 transition-transform"
                          />
                        ) : (
                          <div className="w-full h-full flex items-center justify-center">
                            <Film className="w-12 h-12 text-gray-600" />
                          </div>
                        )}
                        {/* Award Badge Overlay */}
                        <div className="absolute top-2 right-2">
                          <div className="p-1.5 bg-yellow-500 rounded-full">
                            <Trophy className="w-3 h-3 text-black" />
                          </div>
                        </div>
                        {/* Play Overlay */}
                        <div className="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
                          <div className="p-3 bg-white/20 rounded-full backdrop-blur-sm">
                            <Play className="w-8 h-8 text-white" />
                          </div>
                        </div>
                      </div>
                      <CardContent className="p-3">
                        <h4 className="text-sm font-medium text-white truncate">
                          {content.title}
                        </h4>
                        <p className="text-xs text-gray-500 truncate">
                          {content.award_name || 'Award Winner'}
                        </p>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </section>
            )}

            {/* Stats Section */}
            <section className="mt-16 py-12 border-t border-yellow-500/20">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-6 text-center">
                <div>
                  <div className="text-4xl font-bold text-yellow-500 mb-2">
                    {trophyWinners.length || '—'}
                  </div>
                  <div className="text-gray-400">Trophy Winners</div>
                </div>
                <div>
                  <div className="text-4xl font-bold text-slate-400 mb-2">
                    {plaqueWinners.length || '—'}
                  </div>
                  <div className="text-gray-400">Plaque Recipients</div>
                </div>
                <div>
                  <div className="text-4xl font-bold text-purple-500 mb-2">
                    {awardWinningContent.length || '—'}
                  </div>
                  <div className="text-gray-400">Nominated Works</div>
                </div>
                <div>
                  <div className="text-4xl font-bold text-green-500 mb-2">
                    {winners.filter(w => w.boost_active).length || '—'}
                  </div>
                  <div className="text-gray-400">Active Boosts</div>
                </div>
              </div>
            </section>
          </>
        )}
      </div>

      {/* Footer */}
      <footer className="border-t border-yellow-500/20 bg-slate-900/50">
        <div className="max-w-7xl mx-auto px-6 py-8 text-center">
          <div className="flex items-center justify-center gap-2 mb-4">
            <Trophy className="w-6 h-6 text-yellow-500" />
            <span className="text-xl font-semibold text-white">FlixSync Awards</span>
          </div>
          <p className="text-gray-400 text-sm">
            Recognizing outstanding achievement in streaming entertainment
          </p>
        </div>
      </footer>
    </div>
  );
};

export default AwardsHub;
