import { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Bell, BellOff, Play, Info, Film, Tv, Video, Radio, Calendar, Clock, TrendingUp, ArrowLeft } from 'lucide-react';
import { toast } from 'sonner';

const ComingSoon = () => {
  const { api, user } = useAuth();
  const navigate = useNavigate();
  const [featured, setFeatured] = useState(null);
  const [timeline, setTimeline] = useState([]);
  const [thisWeek, setThisWeek] = useState({});
  const [personalized, setPersonalized] = useState([]);
  const [filter, setFilter] = useState('all');
  const [sortBy, setSortBy] = useState('soonest');
  const [notifications, setNotifications] = useState(new Set());
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadAllData();
  }, [filter, sortBy]);

  const loadAllData = async () => {
    try {
      await Promise.all([
        loadFeatured(),
        loadTimeline(),
        loadThisWeek(),
        loadPersonalized(),
        loadUserNotifications()
      ]);
    } catch (err) {
      console.error('Failed to load coming soon data:', err);
    } finally {
      setLoading(false);
    }
  };

  const loadFeatured = async () => {
    try {
      const res = await api.get('/upcoming/featured');
      setFeatured(res.data);
    } catch (err) {
      console.error('Failed to load featured:', err);
    }
  };

  const loadTimeline = async () => {
    try {
      const params = new URLSearchParams();
      if (filter !== 'all') params.append('content_type', filter);
      params.append('sort_by', sortBy);
      
      const res = await api.get(`/upcoming/timeline?${params}`);
      setTimeline(res.data.content || []);
    } catch (err) {
      console.error('Failed to load timeline:', err);
    }
  };

  const loadThisWeek = async () => {
    try {
      const res = await api.get('/upcoming/this-week');
      setThisWeek(res.data.by_day || {});
    } catch (err) {
      console.error('Failed to load this week:', err);
    }
  };

  const loadPersonalized = async () => {
    if (!user) return;
    try {
      const res = await api.get(`/upcoming/personalized/${user.id}?section=following`);
      setPersonalized(res.data.content || []);
    } catch (err) {
      console.error('Failed to load personalized:', err);
    }
  };

  const loadUserNotifications = async () => {
    if (!user) return;
    try {
      const res = await api.get('/upcoming/user/notifications');
      const notifSet = new Set(res.data.notifications.map(n => n.content_id));
      setNotifications(notifSet);
    } catch (err) {
      console.error('Failed to load notifications:', err);
    }
  };

  const toggleNotify = async (contentId) => {
    if (!user) {
      toast.error('Login to set notifications');
      return;
    }

    try {
      if (notifications.has(contentId)) {
        await api.delete(`/upcoming/${contentId}/notify`);
        setNotifications(prev => {
          const next = new Set(prev);
          next.delete(contentId);
          return next;
        });
        toast.success('Notification removed');
      } else {
        await api.post(`/upcoming/${contentId}/notify`);
        setNotifications(prev => new Set([...prev, contentId]));
        toast.success('🔔 You\'ll be notified when this releases!');
      }
    } catch (err) {
      toast.error('Failed to update notification');
    }
  };

  const getContentIcon = (type) => {
    switch (type) {
      case 'movie': return Film;
      case 'series': return Tv;
      case 'creator_show': return Video;
      case 'live_event': return Radio;
      default: return Film;
    }
  };

  const formatReleaseDate = (dateStr) => {
    const date = new Date(dateStr);
    const month = date.toLocaleDateString('en-US', { month: 'short' }).toUpperCase();
    const day = date.getDate();
    return { month, day };
  };

  const formatFullDate = (dateStr) => {
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' });
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-950 text-white flex items-center justify-center">
        <p>Loading coming soon...</p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950 text-white">
      {/* Top Header */}
      <div className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 py-4">
          <div className="flex items-center justify-between flex-wrap gap-4">
            <div className="flex items-center gap-4">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => navigate('/flixsync')}
                className="text-white hover:bg-white/10"
              >
                <ArrowLeft className="w-5 h-5" />
              </Button>
              <h1 className="text-3xl font-bold">Coming Soon on FlixSyncTV</h1>
            </div>
            
            <div className="flex items-center gap-3 flex-wrap">
              {/* Filter */}
              <select
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
                className="bg-slate-800 border border-slate-700 rounded-lg px-4 py-2 text-sm"
              >
                <option value="all">All Content</option>
                <option value="movie">Movies</option>
                <option value="series">Series</option>
                <option value="creator_show">Creator Shows</option>
                <option value="live_event">Live Events</option>
              </select>

              {/* Sort */}
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
                className="bg-slate-800 border border-slate-700 rounded-lg px-4 py-2 text-sm"
              >
                <option value="soonest">Soonest</option>
                <option value="anticipated">Most Anticipated</option>
                <option value="trending">Trending</option>
              </select>
            </div>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-6 py-8">
        {/* Featured Hero Card */}
        {featured && (
          <div className="mb-12 relative rounded-2xl overflow-hidden bg-gradient-to-r from-purple-900/30 to-blue-900/30 border border-purple-500/30">
            {featured.backdrop_url && (
              <div 
                className="absolute inset-0 bg-cover bg-center opacity-20"
                style={{backgroundImage: `url(${featured.backdrop_url})`}}
              />
            )}
            
            <div className="relative p-8 md:p-12 flex flex-col md:flex-row gap-8 items-center">
              <div className="w-64 flex-shrink-0">
                <img 
                  src={featured.poster_url} 
                  alt={featured.title}
                  className="w-full rounded-lg shadow-2xl"
                />
              </div>
              
              <div className="flex-1">
                <div className="inline-block px-3 py-1 bg-red-600 rounded text-sm font-bold mb-3">
                  FEATURED
                </div>
                <h2 className="text-4xl md:text-5xl font-bold mb-3">{featured.title}</h2>
                <p className="text-xl text-purple-300 mb-4">{formatFullDate(featured.release_date)}</p>
                <p className="text-lg text-gray-300 mb-6 max-w-2xl">{featured.teaser_line}</p>
                
                <div className="flex gap-3 flex-wrap">
                  <Button
                    onClick={() => toggleNotify(featured.id)}
                    className={notifications.has(featured.id) 
                      ? "bg-slate-700 hover:bg-slate-600" 
                      : "bg-purple-600 hover:bg-purple-700"
                    }
                  >
                    {notifications.has(featured.id) ? <BellOff className="w-4 h-4 mr-2" /> : <Bell className="w-4 h-4 mr-2" />}
                    {notifications.has(featured.id) ? 'Notifying' : 'Notify Me'}
                  </Button>
                  
                  {featured.trailer_url && (
                    <Button variant="outline" className="border-white/20">
                      <Play className="w-4 h-4 mr-2" />
                      Watch Trailer
                    </Button>
                  )}
                  
                  <Button variant="ghost">
                    <Info className="w-4 h-4 mr-2" />
                    More Info
                  </Button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* This Week Carousel */}
        {Object.keys(thisWeek).length > 0 && (
          <div className="mb-12">
            <h2 className="text-2xl font-bold mb-4 flex items-center gap-2">
              <Calendar className="w-6 h-6" />
              Coming This Week
            </h2>
            
            <div className="flex gap-4 overflow-x-auto pb-4 scrollbar-hide">
              {Object.entries(thisWeek).map(([day, items]) => (
                <div key={day} className="flex-shrink-0">
                  <div className="bg-slate-800/50 rounded-lg p-3 mb-2 text-center">
                    <p className="font-bold">{day}</p>
                  </div>
                  <div className="flex gap-3">
                    {items.map((item) => {
                      const Icon = getContentIcon(item.content_type);
                      return (
                        <div key={item.id} className="w-32 group cursor-pointer">
                          <div className="relative">
                            <img 
                              src={item.poster_url} 
                              alt={item.title}
                              className="w-full rounded-lg group-hover:scale-105 transition-transform"
                            />
                            <div className="absolute top-2 right-2">
                              <Icon className="w-4 h-4 text-white bg-black/70 p-0.5 rounded" />
                            </div>
                          </div>
                          <p className="text-sm mt-2 line-clamp-2">{item.title}</p>
                          {item.release_time && (
                            <p className="text-xs text-gray-400 flex items-center gap-1">
                              <Clock className="w-3 h-3" />
                              {item.release_time}
                            </p>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Personalized Section */}
        {personalized.length > 0 && (
          <div className="mb-12">
            <h2 className="text-2xl font-bold mb-4">From Creators You Follow</h2>
            <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-4">
              {personalized.slice(0, 6).map((item) => {
                const { month, day } = formatReleaseDate(item.release_date);
                return (
                  <div key={item.id} className="group cursor-pointer">
                    <div className="relative">
                      <img 
                        src={item.poster_url} 
                        alt={item.title}
                        className="w-full rounded-lg group-hover:scale-105 transition-transform"
                      />
                      <div className="absolute top-2 left-2 bg-red-600 px-2 py-1 rounded text-xs font-bold">
                        {month} {day}
                      </div>
                    </div>
                    <p className="text-sm mt-2 line-clamp-2 font-semibold">{item.title}</p>
                    <p className="text-xs text-gray-400">{item.creator_name}</p>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Upcoming Timeline */}
        <div>
          <h2 className="text-2xl font-bold mb-6 flex items-center gap-2">
            <TrendingUp className="w-6 h-6" />
            Upcoming Timeline
          </h2>
          
          <div className="space-y-4">
            {timeline.map((item) => {
              const { month, day } = formatReleaseDate(item.release_date);
              const Icon = getContentIcon(item.content_type);
              const isNotifying = notifications.has(item.id);
              
              return (
                <div key={item.id} className="bg-slate-800/50 rounded-lg p-4 flex gap-4 hover:bg-slate-800 transition-colors">
                  {/* Date Badge */}
                  <div className="flex-shrink-0 w-16 text-center">
                    <div className="bg-red-600 rounded-lg p-2">
                      <p className="text-xs font-bold">{month}</p>
                      <p className="text-2xl font-bold">{day}</p>
                    </div>
                  </div>

                  {/* Poster */}
                  <div className="w-24 flex-shrink-0">
                    <img 
                      src={item.poster_url} 
                      alt={item.title}
                      className="w-full rounded-lg"
                    />
                  </div>

                  {/* Info */}
                  <div className="flex-1">
                    <div className="flex items-center gap-2 mb-2">
                      <Icon className="w-4 h-4 text-gray-400" />
                      <span className="text-xs text-gray-400 uppercase">
                        {item.content_type.replace('_', ' ')}
                      </span>
                    </div>
                    
                    <h3 className="text-xl font-bold mb-1">{item.title}</h3>
                    <p className="text-sm text-gray-400 mb-2">
                      {item.creator_name} 
                      {item.runtime_minutes && ` • ${item.runtime_minutes}min`}
                      {item.episode_count && ` • ${item.episode_count} episodes`}
                    </p>
                    <p className="text-sm text-gray-300 line-clamp-2">{item.teaser_line}</p>
                  </div>

                  {/* Actions */}
                  <div className="flex flex-col gap-2 justify-center">
                    <Button
                      size="sm"
                      onClick={() => toggleNotify(item.id)}
                      variant={isNotifying ? "secondary" : "default"}
                      className={isNotifying ? "bg-slate-700" : "bg-purple-600 hover:bg-purple-700"}
                    >
                      {isNotifying ? <BellOff className="w-4 h-4" /> : <Bell className="w-4 h-4" />}
                    </Button>
                    
                    {item.trailer_url && (
                      <Button size="sm" variant="outline">
                        <Play className="w-4 h-4" />
                      </Button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ComingSoon;
