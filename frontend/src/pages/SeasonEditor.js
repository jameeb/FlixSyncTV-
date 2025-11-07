import { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useParams, useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { ArrowLeft, Plus, Film, Edit, Trash2, PlayCircle } from 'lucide-react';
import { toast } from 'sonner';

const SeasonEditor = () => {
  const { projectId, seasonId } = useParams();
  const { api } = useAuth();
  const navigate = useNavigate();
  
  const [season, setSeason] = useState(null);
  const [project, setProject] = useState(null);
  const [episodes, setEpisodes] = useState([]);
  const [showNewEpisode, setShowNewEpisode] = useState(false);
  const [newEpisode, setNewEpisode] = useState({
    episode_number: 1,
    title: '',
    description: ''
  });

  useEffect(() => {
    loadData();
  }, [seasonId]);

  const loadData = async () => {
    await Promise.all([
      loadProject(),
      loadSeason(),
      loadEpisodes()
    ]);
  };

  const loadProject = async () => {
    try {
      const res = await api.get(`/creator/projects/${projectId}`);
      setProject(res.data);
    } catch (err) {
      toast.error('Failed to load project');
    }
  };

  const loadSeason = async () => {
    try {
      const res = await api.get(`/creator/projects/${projectId}/seasons`);
      const foundSeason = res.data.find(s => s.id === seasonId);
      if (foundSeason) {
        setSeason(foundSeason);
      }
    } catch (err) {
      toast.error('Failed to load season');
    }
  };

  const loadEpisodes = async () => {
    try {
      const res = await api.get(`/creator/seasons/${seasonId}/episodes`);
      setEpisodes(res.data);
      // Auto-increment episode number for new episode
      if (res.data.length > 0) {
        const maxEpisodeNum = Math.max(...res.data.map(e => e.episode_number));
        setNewEpisode(prev => ({ ...prev, episode_number: maxEpisodeNum + 1 }));
      }
    } catch (err) {
      console.error('Failed to load episodes:', err);
    }
  };

  const handleCreateEpisode = async (e) => {
    e.preventDefault();
    try {
      await api.post(`/creator/seasons/${seasonId}/episodes`, newEpisode);
      toast.success('Episode created!');
      setShowNewEpisode(false);
      setNewEpisode({
        episode_number: newEpisode.episode_number + 1,
        title: '',
        description: ''
      });
      loadEpisodes();
    } catch (err) {
      toast.error('Failed to create episode');
    }
  };

  const handleDeleteEpisode = async (episodeId) => {
    if (!confirm('Are you sure you want to delete this episode?')) return;
    
    try {
      await api.delete(`/creator/episodes/${episodeId}`);
      toast.success('Episode deleted');
      loadEpisodes();
    } catch (err) {
      toast.error('Failed to delete episode');
    }
  };

  if (!season || !project) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center text-white">
        Loading...
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm">
        <div className="max-w-7xl mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <Button 
                variant="ghost" 
                onClick={() => navigate(`/creator/project/${projectId}`)}
              >
                <ArrowLeft className="w-4 h-4 mr-2" />
                Back to Project
              </Button>
              <div>
                <h1 className="text-2xl font-bold text-white">{season.title}</h1>
                <p className="text-sm text-gray-400">
                  {project.title} • Season {season.season_number}
                </p>
              </div>
            </div>
            <Button 
              onClick={() => setShowNewEpisode(true)}
              className="bg-gradient-to-r from-purple-600 to-blue-600"
            >
              <Plus className="w-4 h-4 mr-2" />
              New Episode
            </Button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        <Card className="bg-slate-900/50 border-slate-800 mb-8">
          <CardHeader>
            <CardTitle className="text-white">Season Overview</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-3 gap-6">
              <div>
                <p className="text-sm text-gray-400 mb-1">Total Episodes</p>
                <p className="text-3xl font-bold text-white">{episodes.length}</p>
              </div>
              <div>
                <p className="text-sm text-gray-400 mb-1">Season Number</p>
                <p className="text-3xl font-bold text-white">{season.season_number}</p>
              </div>
              <div>
                <p className="text-sm text-gray-400 mb-1">Status</p>
                <p className="text-3xl font-bold text-white">
                  {episodes.length > 0 ? 'In Progress' : 'Empty'}
                </p>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Episodes List */}
        <div className="mb-6">
          <h2 className="text-2xl font-bold text-white mb-4">Episodes</h2>
        </div>

        {episodes.length === 0 ? (
          <Card className="bg-slate-900/50 border-slate-800">
            <CardContent className="text-center py-12">
              <Film className="w-16 h-16 mx-auto mb-4 text-gray-600" />
              <p className="text-gray-400 mb-4">No episodes yet. Create your first episode to get started.</p>
              <Button 
                onClick={() => setShowNewEpisode(true)}
                className="bg-gradient-to-r from-purple-600 to-blue-600"
              >
                <Plus className="w-4 h-4 mr-2" />
                Create First Episode
              </Button>
            </CardContent>
          </Card>
        ) : (
          <div className="space-y-3">
            {episodes.map((episode) => (
              <Card 
                key={episode.id}
                className="bg-slate-900/50 border-slate-800 hover:border-purple-500/50 transition-all cursor-pointer"
              >
                <CardContent className="p-6">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-4 flex-1">
                      <div className="w-16 h-16 rounded-lg bg-gradient-to-br from-purple-600 to-blue-600 flex items-center justify-center">
                        <span className="text-white font-bold text-lg">
                          E{episode.episode_number}
                        </span>
                      </div>
                      <div className="flex-1">
                        <h3 className="text-lg font-semibold text-white mb-1">
                          Episode {episode.episode_number}: {episode.title}
                        </h3>
                        <p className="text-sm text-gray-400 line-clamp-2">
                          {episode.description || 'No description'}
                        </p>
                        <div className="flex items-center gap-4 mt-2 text-xs text-gray-500">
                          <span>Status: {episode.status || 'Draft'}</span>
                          {episode.duration && <span>• Duration: {episode.duration}min</span>}
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => navigate(`/creator/episode/${episode.id}`)}
                      >
                        <Edit className="w-4 h-4 mr-1" />
                        Edit
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => handleDeleteEpisode(episode.id)}
                        className="text-red-400 hover:text-red-300"
                      >
                        <Trash2 className="w-4 h-4" />
                      </Button>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </main>

      {/* New Episode Modal */}
      <Dialog open={showNewEpisode} onOpenChange={setShowNewEpisode}>
        <DialogContent className="bg-slate-900 border-slate-700">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold text-white">
              Create New Episode
            </DialogTitle>
          </DialogHeader>
          <form onSubmit={handleCreateEpisode} className="space-y-4">
            <div>
              <Label htmlFor="episode-number" className="text-gray-300">
                Episode Number
              </Label>
              <Input
                id="episode-number"
                type="number"
                min="1"
                value={newEpisode.episode_number}
                onChange={(e) => setNewEpisode({
                  ...newEpisode,
                  episode_number: parseInt(e.target.value)
                })}
                className="bg-slate-800 border-slate-700 text-white"
                required
              />
            </div>
            <div>
              <Label htmlFor="episode-title" className="text-gray-300">
                Episode Title
              </Label>
              <Input
                id="episode-title"
                placeholder="The Pilot"
                value={newEpisode.title}
                onChange={(e) => setNewEpisode({
                  ...newEpisode,
                  title: e.target.value
                })}
                className="bg-slate-800 border-slate-700 text-white"
                required
              />
            </div>
            <div>
              <Label htmlFor="episode-description" className="text-gray-300">
                Description
              </Label>
              <Textarea
                id="episode-description"
                placeholder="Describe this episode..."
                value={newEpisode.description}
                onChange={(e) => setNewEpisode({
                  ...newEpisode,
                  description: e.target.value
                })}
                className="bg-slate-800 border-slate-700 text-white min-h-[100px]"
              />
            </div>
            <Button 
              type="submit" 
              className="w-full bg-gradient-to-r from-purple-600 to-blue-600"
            >
              <Plus className="w-4 h-4 mr-2" />
              Create Episode
            </Button>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default SeasonEditor;
