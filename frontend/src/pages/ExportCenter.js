import { useState, useEffect } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { ArrowLeft, Download, Package } from 'lucide-react';
import { toast } from 'sonner';
import CreditsCard from './exportcenter/CreditsCard';
import ExportJobsList from './exportcenter/ExportJobsList';
import NewExportDialog from './exportcenter/NewExportDialog';
import PurchaseDialog from './exportcenter/PurchaseDialog';
import VaultBrowserCard from './exportcenter/VaultBrowserCard';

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
    style_preset: '',
  });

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
    runtime: '',
  });

  const loadCredits = async () => {
    try {
      const res = await api.get('/export/credits');
      setCredits(res.data);
    } catch (err) {
      console.error('Failed to load credits:', err);
    }
  };

  const loadExportJobs = async () => {
    try {
      const res = await api.get('/export/jobs');
      setExportJobs(res.data);
    } catch (err) {
      console.error('Failed to load export jobs:', err);
    }
  };

  useEffect(() => {
    (async () => {
      try {
        const [jobs, packs, styles, creds] = await Promise.all([
          api.get('/export/jobs'),
          api.get('/export/packs'),
          api.get('/export/styles'),
          api.get('/export/credits'),
        ]);
        setExportJobs(jobs.data);
        setExportPacks(packs.data);
        setStylePresets(styles.data);
        setCredits(creds.data);
      } catch (err) {
        console.error('Failed to load Export Center data:', err);
      }
    })();
  }, [api]);

  const handleCreateExport = async (e) => {
    if (e && e.preventDefault) e.preventDefault();
    try {
      await api.post('/export/jobs', exportConfig);
      toast.success('Export job created!');
      setShowNewExport(false);
      loadExportJobs();
      loadCredits();
    } catch (err) {
      if (err.response?.status === 402) {
        toast.error(err.response?.data?.detail || 'Not enough export credits. Please purchase an export pack.');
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

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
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
                <p className="text-sm text-gray-400">Studio-ready professional exports</p>
              </div>
            </div>
            <div className="flex gap-2">
              <Button onClick={() => setShowPurchase(true)} variant="outline" data-testid="buy-exports-btn">
                <Package className="w-4 h-4 mr-2" />
                Buy Exports
              </Button>
              <Button
                onClick={() => setShowNewExport(true)}
                className="bg-gradient-to-r from-emerald-600 to-teal-600"
                data-testid="new-export-btn"
              >
                <Download className="w-4 h-4 mr-2" />
                New Export
              </Button>
            </div>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-8">
        <CreditsCard credits={credits} />

        <VaultBrowserCard api={api} />

        <div>
          <h2 className="text-2xl font-bold text-white mb-4">Export History</h2>
          <ExportJobsList
            jobs={exportJobs}
            stylePresets={stylePresets}
            onCreateFirst={() => setShowNewExport(true)}
          />
        </div>
      </main>

      <NewExportDialog
        open={showNewExport}
        onOpenChange={setShowNewExport}
        exportConfig={exportConfig}
        setExportConfig={setExportConfig}
        metadata={metadata}
        setMetadata={setMetadata}
        stylePresets={stylePresets}
        onSubmit={handleCreateExport}
      />

      <PurchaseDialog
        open={showPurchase}
        onOpenChange={setShowPurchase}
        packs={exportPacks}
        onPurchase={handlePurchasePack}
      />
    </div>
  );
};

export default ExportCenter;
