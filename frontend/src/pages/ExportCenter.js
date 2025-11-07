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

      {/* New Export Modal - Enhanced */}
      <Dialog open={showNewExport} onOpenChange={setShowNewExport}>
        <DialogContent className="bg-slate-900 border-slate-700 max-w-4xl max-h-[90vh] overflow-y-auto" data-testid="new-export-modal">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold text-white flex items-center gap-2">
              <Download className="w-6 h-6 text-emerald-400" />
              Create Filmhub-Ready Export
            </DialogTitle>
          </DialogHeader>
          
          <Tabs defaultValue="format" className="w-full">
            <TabsList className="bg-slate-800 border border-slate-700 grid grid-cols-3 mb-6">
              <TabsTrigger value="format" className="data-[state=active]:bg-emerald-600">
                <Settings className="w-4 h-4 mr-2" />
                Format & Quality
              </TabsTrigger>
              <TabsTrigger value="metadata" className="data-[state=active]:bg-emerald-600">
                <FileText className="w-4 h-4 mr-2" />
                Metadata
              </TabsTrigger>
              <TabsTrigger value="advanced" className="data-[state=active]:bg-emerald-600">
                <Sparkles className="w-4 h-4 mr-2" />
                Advanced
              </TabsTrigger>
            </TabsList>

            {/* Format & Quality Tab */}
            <TabsContent value="format">
              <form onSubmit={handleCreateExport} className="space-y-6">
                {/* Video Settings */}
                <div className="space-y-4">
                  <h3 className="text-lg font-semibold text-white flex items-center gap-2">
                    <Film className="w-5 h-5 text-emerald-400" />
                    Video Settings
                  </h3>
                  
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <Label className="text-gray-300">Resolution</Label>
                      <Select value={exportConfig.resolution} onValueChange={(v) => setExportConfig({...exportConfig, resolution: v})}>
                        <SelectTrigger className="bg-slate-800 border-slate-700 text-white" data-testid="resolution-select">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="1080p">
                            <div className="flex flex-col">
                              <span className="font-semibold">1080p Full HD</span>
                              <span className="text-xs text-gray-400">1920×1080 • Standard</span>
                            </div>
                          </SelectItem>
                          <SelectItem value="4K">
                            <div className="flex flex-col">
                              <span className="font-semibold">4K Ultra HD</span>
                              <span className="text-xs text-gray-400">3840×2160 • Premium</span>
                            </div>
                          </SelectItem>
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
                          <SelectItem value="h264">
                            <div className="flex flex-col">
                              <span className="font-semibold">H.264</span>
                              <span className="text-xs text-gray-400">Standard • Smaller file size</span>
                            </div>
                          </SelectItem>
                          <SelectItem value="prores_hq">
                            <div className="flex flex-col">
                              <span className="font-semibold">ProRes 422 HQ</span>
                              <span className="text-xs text-gray-400">Professional • Filmhub preferred</span>
                            </div>
                          </SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  </div>
                </div>

                {/* Audio Settings */}
                <div className="space-y-4">
                  <h3 className="text-lg font-semibold text-white">Audio Settings</h3>
                  
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <Label className="text-gray-300">Audio Format</Label>
                      <Select value={exportConfig.audio_codec} onValueChange={(v) => setExportConfig({...exportConfig, audio_codec: v})}>
                        <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="aac_stereo">
                            <div className="flex flex-col">
                              <span className="font-semibold">AAC Stereo</span>
                              <span className="text-xs text-gray-400">2 channels • Standard</span>
                            </div>
                          </SelectItem>
                          <SelectItem value="aac_5.1">
                            <div className="flex flex-col">
                              <span className="font-semibold">AAC 5.1 Surround</span>
                              <span className="text-xs text-gray-400">6 channels • Cinema</span>
                            </div>
                          </SelectItem>
                          <SelectItem value="pcm_stereo">
                            <div className="flex flex-col">
                              <span className="font-semibold">PCM Stereo</span>
                              <span className="text-xs text-gray-400">Uncompressed • Highest quality</span>
                            </div>
                          </SelectItem>
                          <SelectItem value="pcm_5.1">
                            <div className="flex flex-col">
                              <span className="font-semibold">PCM 5.1 Surround</span>
                              <span className="text-xs text-gray-400">Uncompressed • Cinema quality</span>
                            </div>
                          </SelectItem>
                        </SelectContent>
                      </Select>
                    </div>

                    <div>
                      <Label className="text-gray-300">Subtitle Format</Label>
                      <Select value={exportConfig.subtitle_format} onValueChange={(v) => setExportConfig({...exportConfig, subtitle_format: v})}>
                        <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="srt">
                            <div className="flex flex-col">
                              <span className="font-semibold">SRT (SubRip)</span>
                              <span className="text-xs text-gray-400">Universal support</span>
                            </div>
                          </SelectItem>
                          <SelectItem value="vtt">
                            <div className="flex flex-col">
                              <span className="font-semibold">VTT (WebVTT)</span>
                              <span className="text-xs text-gray-400">Web standard</span>
                            </div>
                          </SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  </div>

                  <div className="flex items-center space-x-2 p-3 bg-slate-800 rounded-lg border border-slate-700">
                    <Checkbox 
                      id="subtitles" 
                      checked={exportConfig.include_subtitles}
                      onCheckedChange={(checked) => setExportConfig({...exportConfig, include_subtitles: checked})}
                    />
                    <label htmlFor="subtitles" className="text-white text-sm cursor-pointer">
                      Auto-sync subtitles (Filmhub requirement)
                    </label>
                  </div>
                </div>

                <Button type="submit" className="w-full bg-gradient-to-r from-emerald-600 to-teal-600" data-testid="create-export-submit-btn">
                  <Download className="w-4 h-4 mr-2" />
                  Continue to Metadata
                </Button>
              </form>
            </TabsContent>

            {/* Metadata Tab */}
            <TabsContent value="metadata">
              <div className="space-y-4">
                <h3 className="text-lg font-semibold text-white flex items-center gap-2">
                  <FileText className="w-5 h-5 text-emerald-400" />
                  Filmhub Metadata (Auto-filled)
                </h3>
                
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <Label className="text-gray-300">Title *</Label>
                    <Input
                      value={metadata.title}
                      onChange={(e) => setMetadata({...metadata, title: e.target.value})}
                      placeholder="Your content title"
                      className="bg-slate-800 border-slate-700 text-white"
                      required
                    />
                  </div>

                  <div>
                    <Label className="text-gray-300">Year *</Label>
                    <Input
                      type="number"
                      value={metadata.year}
                      onChange={(e) => setMetadata({...metadata, year: e.target.value})}
                      className="bg-slate-800 border-slate-700 text-white"
                      required
                    />
                  </div>
                </div>

                <div>
                  <Label className="text-gray-300">Description *</Label>
                  <Textarea
                    value={metadata.description}
                    onChange={(e) => setMetadata({...metadata, description: e.target.value})}
                    placeholder="Compelling synopsis for distributors..."
                    className="bg-slate-800 border-slate-700 text-white min-h-[100px]"
                    required
                  />
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <Label className="text-gray-300">Genre *</Label>
                    <Select value={metadata.genre} onValueChange={(v) => setMetadata({...metadata, genre: v})}>
                      <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
                        <SelectValue placeholder="Select genre" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="drama">Drama</SelectItem>
                        <SelectItem value="comedy">Comedy</SelectItem>
                        <SelectItem value="action">Action</SelectItem>
                        <SelectItem value="thriller">Thriller</SelectItem>
                        <SelectItem value="horror">Horror</SelectItem>
                        <SelectItem value="sci-fi">Sci-Fi</SelectItem>
                        <SelectItem value="documentary">Documentary</SelectItem>
                        <SelectItem value="animation">Animation</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>

                  <div>
                    <Label className="text-gray-300">Language *</Label>
                    <Select value={metadata.language} onValueChange={(v) => setMetadata({...metadata, language: v})}>
                      <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="English">English</SelectItem>
                        <SelectItem value="Spanish">Spanish</SelectItem>
                        <SelectItem value="French">French</SelectItem>
                        <SelectItem value="German">German</SelectItem>
                        <SelectItem value="Japanese">Japanese</SelectItem>
                        <SelectItem value="Korean">Korean</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                </div>

                <div>
                  <Label className="text-gray-300">Director(s)</Label>
                  <Input
                    value={metadata.director}
                    onChange={(e) => setMetadata({...metadata, director: e.target.value})}
                    placeholder="John Doe"
                    className="bg-slate-800 border-slate-700 text-white"
                  />
                </div>

                <div>
                  <Label className="text-gray-300">Cast (comma-separated)</Label>
                  <Input
                    value={metadata.cast}
                    onChange={(e) => setMetadata({...metadata, cast: e.target.value})}
                    placeholder="Actor 1, Actor 2, Actor 3"
                    className="bg-slate-800 border-slate-700 text-white"
                  />
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <Label className="text-gray-300">Rating</Label>
                    <Select value={metadata.rating} onValueChange={(v) => setMetadata({...metadata, rating: v})}>
                      <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
                        <SelectValue placeholder="Select rating" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="G">G - General Audiences</SelectItem>
                        <SelectItem value="PG">PG - Parental Guidance</SelectItem>
                        <SelectItem value="PG-13">PG-13</SelectItem>
                        <SelectItem value="R">R - Restricted</SelectItem>
                        <SelectItem value="NC-17">NC-17</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>

                  <div>
                    <Label className="text-gray-300">Runtime (minutes)</Label>
                    <Input
                      type="number"
                      value={metadata.runtime}
                      onChange={(e) => setMetadata({...metadata, runtime: e.target.value})}
                      placeholder="90"
                      className="bg-slate-800 border-slate-700 text-white"
                    />
                  </div>
                </div>

                <div>
                  <Label className="text-gray-300">Keywords (comma-separated)</Label>
                  <Input
                    value={metadata.keywords}
                    onChange={(e) => setMetadata({...metadata, keywords: e.target.value})}
                    placeholder="keyword1, keyword2, keyword3"
                    className="bg-slate-800 border-slate-700 text-white"
                  />
                </div>

                <div className="p-4 bg-blue-900/20 border border-blue-800 rounded-lg">
                  <p className="text-blue-300 text-sm">
                    ℹ️ All metadata fields are auto-filled from your project settings. 
                    Edit here to customize for this export.
                  </p>
                </div>
              </div>
            </TabsContent>

            {/* Advanced Tab */}
            <TabsContent value="advanced">
              <div className="space-y-6">
                <h3 className="text-lg font-semibold text-white flex items-center gap-2">
                  <Sparkles className="w-5 h-5 text-emerald-400" />
                  Advanced Options
                </h3>

                <div>
                  <Label className="text-gray-300">Style Preset (Optional)</Label>
                  <Select value={exportConfig.style_preset} onValueChange={(v) => setExportConfig({...exportConfig, style_preset: v})}>
                    <SelectTrigger className="bg-slate-800 border-slate-700 text-white" data-testid="style-preset-select">
                      <SelectValue placeholder="None - Use original style" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="">None</SelectItem>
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

                <div className="flex items-center space-x-2 p-4 bg-gradient-to-r from-purple-900/20 to-blue-900/20 border border-purple-800 rounded-lg">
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
                    <p className="text-xs text-gray-400 mt-1">
                      Auto-retarget character motion and facial performance using Mocha Pro technology
                    </p>
                  </div>
                </div>

                <div className="p-4 bg-slate-800 rounded-lg space-y-3">
                  <h4 className="text-white font-semibold">Export Summary</h4>
                  <div className="grid grid-cols-2 gap-4 text-sm">
                    <div>
                      <span className="text-gray-400">Format:</span>
                      <span className="text-white ml-2 font-medium">
                        {exportConfig.resolution} • {exportConfig.video_codec.toUpperCase()}
                      </span>
                    </div>
                    <div>
                      <span className="text-gray-400">Audio:</span>
                      <span className="text-white ml-2 font-medium">{exportConfig.audio_codec}</span>
                    </div>
                    <div>
                      <span className="text-gray-400">Subtitles:</span>
                      <span className="text-white ml-2 font-medium">
                        {exportConfig.subtitle_format.toUpperCase()} {exportConfig.include_subtitles ? '✓' : '✗'}
                      </span>
                    </div>
                    <div>
                      <span className="text-gray-400">Credits Required:</span>
                      <span className="text-emerald-400 ml-2 font-medium">1× {exportConfig.resolution}</span>
                    </div>
                  </div>
                </div>

                <Button 
                  onClick={handleCreateExport}
                  className="w-full bg-gradient-to-r from-emerald-600 to-teal-600" 
                  data-testid="create-export-final-btn"
                >
                  <Download className="w-4 h-4 mr-2" />
                  Create Export Job
                </Button>
              </div>
            </TabsContent>
          </Tabs>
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
