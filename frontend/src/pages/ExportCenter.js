import { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Card } from '@/components/ui/card';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Checkbox } from '@/components/ui/checkbox';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { ArrowLeft, Download, Film, Check, Package, Sparkles, Zap, FileText, Settings } from 'lucide-react';
import { toast } from 'sonner';

const ExportCenter = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  
  const [exportJobs, setExportJobs] = useState([]);
  const [exportPacks, setExportPacks] = useState({});
  const [stylePresets, setStylePresets] = useState({});
  const [credits, setCredits] = useState({ '1080p_remaining': 0, '4k_remaining': 0 });
  const [showNewExport, setShowNewExport] = useState(false);
  const [showPurchase, setShowPurchase] = useState(false);
  
  const [exportConfig, setExportConfig] = useState({
    project_id: '',
    resolution: '1080p',
    video_codec: 'h264',
    audio_codec: 'aac_stereo',
    include_subtitles: true,
    subtitle_format: 'srt',
    apply_mocha_transfer: false,
    mocha_source_video: '',
    style_preset: ''
  });

  // Metadata state
  const [metadata, setMetadata] = useState({
    title: '',
    description: '',
    genre: '',
    language: 'English',
    year: new Date().getFullYear(),
    director: '',
    cast: '',
    keywords: '',
    rating: '',
    runtime: ''
  });

  useEffect(() => {
    loadExportJobs();
    loadExportPacks();
    loadStylePresets();
    loadCredits();
  }, []);

  const loadExportJobs = async () => {
    try {
      const res = await api.get('/export/jobs');
      setExportJobs(res.data);
    } catch (err) {
      console.error('Failed to load export jobs:', err);
    }
  };

  const loadExportPacks = async () => {
    try {
      const res = await api.get('/export/packs');
      setExportPacks(res.data);
    } catch (err) {
      console.error('Failed to load export packs:', err);
    }
  };

  const loadStylePresets = async () => {
    try {
      const res = await api.get('/export/styles');
      setStylePresets(res.data);
    } catch (err) {
      console.error('Failed to load style presets:', err);
    }
  };

  const loadCredits = async () => {
    try {
      const res = await api.get('/export/credits');
      setCredits(res.data);
    } catch (err) {
      console.error('Failed to load credits:', err);
    }
  };

  const handleCreateExport = async (e) => {
    e.preventDefault();
    try {
      await api.post('/export/jobs', exportConfig);
      toast.success('Export job created!');
      setShowNewExport(false);
      loadExportJobs();
      loadCredits();
    } catch (err) {
      if (err.response?.status === 402) {
        toast.error('No export credits remaining! Please purchase an export pack.');
        setShowPurchase(true);
      } else {
        toast.error('Failed to create export');
      }
    }
  };

  const handlePurchasePack = async (packId) => {
    try {
      await api.post('/export/purchase', { pack_id: packId });
      toast.success('Export pack purchased!');
      setShowPurchase(false);
      loadCredits();
    } catch (err) {
      toast.error('Failed to purchase pack');
    }
  };

  const animeStyles = Object.entries(stylePresets).filter(([_, s]) => s.category === 'anime');
  const realisticStyles = Object.entries(stylePresets).filter(([_, s]) => s.category === 'realistic');

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm">
        <div className="max-w-7xl mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <Button variant="ghost" onClick={() => navigate('/creator')} data-testid="back-btn">
                <ArrowLeft className="w-4 h-4 mr-2" />
                Back
              </Button>
              <div>
                <h1 className="text-2xl font-bold text-white">Export Center</h1>
                <p className="text-sm text-gray-400">Filmhub-ready professional exports</p>
              </div>
            </div>
            <div className="flex gap-2">
              <Button onClick={() => setShowPurchase(true)} variant="outline" data-testid="buy-exports-btn">
                <Package className="w-4 h-4 mr-2" />
                Buy Exports
              </Button>
              <Button onClick={() => setShowNewExport(true)} className="bg-gradient-to-r from-emerald-600 to-teal-600" data-testid="new-export-btn">
                <Download className="w-4 h-4 mr-2" />
                New Export
              </Button>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        {/* Export Credits */}
        <Card className="p-6 bg-slate-900/50 border-slate-700 mb-8">
          <h3 className="text-lg font-semibold text-white mb-4">Export Credits</h3>
          <div className="grid grid-cols-2 gap-6">
            <div className="flex items-center justify-between p-4 bg-slate-800 rounded-lg">
              <div>
                <p className="text-gray-400 text-sm">1080p Exports</p>
                <p className="text-2xl font-bold text-white">{credits['1080p_remaining']}</p>
              </div>
              <Film className="w-8 h-8 text-blue-400" />
            </div>
            <div className="flex items-center justify-between p-4 bg-slate-800 rounded-lg">
              <div>
                <p className="text-gray-400 text-sm">4K Exports</p>
                <p className="text-2xl font-bold text-white">{credits['4k_remaining']}</p>
              </div>
              <Sparkles className="w-8 h-8 text-purple-400" />
            </div>
          </div>
        </Card>

        {/* Export Jobs */}
        <div>
          <h2 className="text-2xl font-bold text-white mb-4">Export History</h2>
          
          {exportJobs.length === 0 ? (
            <div className="text-center py-20" data-testid="empty-exports">
              <Download className="w-20 h-20 text-gray-600 mx-auto mb-4" />
              <h3 className="text-2xl font-semibold text-gray-400 mb-2">No exports yet</h3>
              <p className="text-gray-500 mb-6">Create your first professional export</p>
              <Button onClick={() => setShowNewExport(true)} className="bg-gradient-to-r from-emerald-600 to-teal-600" data-testid="create-first-export-btn">
                <Download className="w-4 h-4 mr-2" />
                Create Export
              </Button>
            </div>
          ) : (
            <div className="space-y-4" data-testid="export-jobs-list">
              {exportJobs.map((job) => (
                <Card key={job.id} className="p-6 bg-slate-900/50 border-slate-700" data-testid={`export-job-${job.id}`}>
                  <div className="flex items-start justify-between">
                    <div className="flex-1">
                      <div className="flex items-center gap-3 mb-2">
                        <h3 className="text-xl font-semibold text-white">{job.metadata.title}</h3>
                        <span className={`px-3 py-1 rounded-full text-xs font-semibold ${
                          job.status === 'completed' ? 'bg-green-900/40 text-green-300' :
                          job.status === 'processing' ? 'bg-blue-900/40 text-blue-300 animate-pulse' :
                          job.status === 'failed' ? 'bg-red-900/40 text-red-300' :
                          'bg-gray-800 text-gray-400'
                        }`}>
                          {job.status.toUpperCase()}
                        </span>
                      </div>
                      
                      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm text-gray-400 mb-3">
                        <div>
                          <span className="font-semibold">Resolution:</span> {job.resolution}
                        </div>
                        <div>
                          <span className="font-semibold">Codec:</span> {job.video_codec.toUpperCase()}
                        </div>
                        <div>
                          <span className="font-semibold">Audio:</span> {job.audio_codec}
                        </div>
                        <div>
                          <span className="font-semibold">Size:</span> ~{job.estimated_file_size_mb}MB
                        </div>
                      </div>

                      {job.apply_mocha_transfer && (
                        <div className="flex items-center gap-2 text-sm text-purple-400 mb-2">
                          <Zap className="w-4 h-4" />
                          <span>Mocha Transfer Applied</span>
                        </div>
                      )}

                      {job.style_preset && (
                        <div className="text-sm text-blue-400">
                          Style: {stylePresets[job.style_preset]?.name || job.style_preset}
                        </div>
                      )}
                    </div>

                    {job.status === 'completed' && (
                      <Button size="sm" className="bg-emerald-600 hover:bg-emerald-700" data-testid={`download-${job.id}`}>
                        <Download className="w-4 h-4 mr-1" />
                        Download
                      </Button>
                    )}
                  </div>
                </Card>
              ))}
            </div>
          )}
        </div>
      </main>

      {/* New Export Modal */}
      <Dialog open={showNewExport} onOpenChange={setShowNewExport}>
        <DialogContent className="bg-slate-900 border-slate-700 max-w-2xl" data-testid="new-export-modal">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold text-white">Create Export</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleCreateExport} className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div>
                <Label className="text-gray-300">Resolution</Label>
                <Select value={exportConfig.resolution} onValueChange={(v) => setExportConfig({...exportConfig, resolution: v})}>
                  <SelectTrigger className="bg-slate-800 border-slate-700 text-white" data-testid="resolution-select">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="1080p">1080p Full HD</SelectItem>
                    <SelectItem value="4K">4K Ultra HD</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div>
                <Label className="text-gray-300">Video Codec</Label>
                <Select value={exportConfig.video_codec} onValueChange={(v) => setExportConfig({...exportConfig, video_codec: v})}>
                  <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="h264">H.264 (Standard)</SelectItem>
                    <SelectItem value="prores_hq">ProRes 422 HQ</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <Label className="text-gray-300">Audio</Label>
                <Select value={exportConfig.audio_codec} onValueChange={(v) => setExportConfig({...exportConfig, audio_codec: v})}>
                  <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="aac_stereo">AAC Stereo</SelectItem>
                    <SelectItem value="aac_5.1">AAC 5.1</SelectItem>
                    <SelectItem value="pcm_stereo">PCM Stereo</SelectItem>
                    <SelectItem value="pcm_5.1">PCM 5.1</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div>
                <Label className="text-gray-300">Subtitles</Label>
                <Select value={exportConfig.subtitle_format} onValueChange={(v) => setExportConfig({...exportConfig, subtitle_format: v})}>
                  <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="srt">SRT</SelectItem>
                    <SelectItem value="vtt">VTT (WebVTT)</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>

            <div>
              <Label className="text-gray-300">Style Preset</Label>
              <Select value={exportConfig.style_preset} onValueChange={(v) => setExportConfig({...exportConfig, style_preset: v})}>
                <SelectTrigger className="bg-slate-800 border-slate-700 text-white" data-testid="style-preset-select">
                  <SelectValue placeholder="Select style..." />
                </SelectTrigger>
                <SelectContent>
                  <div className="px-2 py-1.5 text-xs font-semibold text-gray-400">Anime Styles</div>
                  {animeStyles.map(([key, style]) => (
                    <SelectItem key={key} value={key}>{style.name}</SelectItem>
                  ))}
                  <div className="px-2 py-1.5 text-xs font-semibold text-gray-400 mt-2">Realistic Styles</div>
                  {realisticStyles.map(([key, style]) => (
                    <SelectItem key={key} value={key}>{style.name}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="flex items-center space-x-2 p-4 bg-slate-800 rounded-lg">
              <Checkbox 
                id="mocha" 
                checked={exportConfig.apply_mocha_transfer}
                onCheckedChange={(checked) => setExportConfig({...exportConfig, apply_mocha_transfer: checked})}
                data-testid="mocha-transfer-checkbox"
              />
              <div className="flex-1">
                <label htmlFor="mocha" className="text-white font-semibold cursor-pointer flex items-center gap-2">
                  <Zap className="w-4 h-4 text-purple-400" />
                  Apply Mocha Transfer
                </label>
                <p className="text-xs text-gray-400">Auto-retarget character motion and facial performance</p>
              </div>
            </div>

            <Button type="submit" className="w-full" data-testid="create-export-submit-btn">
              <Download className="w-4 h-4 mr-2" />
              Create Export
            </Button>
          </form>
        </DialogContent>
      </Dialog>

      {/* Purchase Packs Modal */}
      <Dialog open={showPurchase} onOpenChange={setShowPurchase}>
        <DialogContent className="bg-slate-900 border-slate-700 max-w-4xl" data-testid="purchase-modal">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold text-white">Export Packs</DialogTitle>
          </DialogHeader>
          <div className="grid grid-cols-2 gap-4">
            {Object.entries(exportPacks).map(([packId, pack]) => (
              <Card key={packId} className="p-6 bg-slate-800 border-slate-700" data-testid={`pack-${packId}`}>
                <div className="text-center mb-4">
                  <h3 className="text-2xl font-bold text-white mb-2">{pack.count}× {pack.resolution}</h3>
                  <div className="text-4xl font-bold text-emerald-400 mb-1">${pack.price}</div>
                  <p className="text-sm text-gray-400">${(pack.price / pack.count).toFixed(2)} per export</p>
                </div>
                <ul className="space-y-2 mb-4 text-sm text-gray-300">
                  <li className="flex items-center gap-2">
                    <Check className="w-4 h-4 text-emerald-400" />
                    <span>{pack.resolution} exports</span>
                  </li>
                  <li className="flex items-center gap-2">
                    <Check className="w-4 h-4 text-emerald-400" />
                    <span>Filmhub-ready</span>
                  </li>
                  <li className="flex items-center gap-2">
                    <Check className="w-4 h-4 text-emerald-400" />
                    <span>Auto metadata</span>
                  </li>
                  <li className="flex items-center gap-2">
                    <Check className="w-4 h-4 text-emerald-400" />
                    <span>Subtitles included</span>
                  </li>
                </ul>
                <Button 
                  onClick={() => handlePurchasePack(packId)} 
                  className="w-full"
                  data-testid={`buy-pack-${packId}`}
                >
                  Purchase Pack
                </Button>
              </Card>
            ))}
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default ExportCenter;
