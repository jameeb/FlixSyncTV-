import React, { useState, useEffect } from 'react';
import { 
  Upload, 
  Film, 
  CheckCircle, 
  XCircle, 
  Clock, 
  ArrowRight,
  FileVideo,
  Tag,
  Globe,
  Sparkles,
  PlayCircle,
  Scissors,
  Image
} from 'lucide-react';
import { sessionFetch } from '../lib/session';

const API_URL = process.env.REACT_APP_BACKEND_URL;

const IndieFilmUpload = ({ user }) => {
  const [step, setStep] = useState(1);
  const [uploading, setUploading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [uploadData, setUploadData] = useState(null);
  const [analysisResult, setAnalysisResult] = useState(null);
  const [publishResult, setPublishResult] = useState(null);
  const [destinations, setDestinations] = useState([]);
  
  // Form state
  const [formData, setFormData] = useState({
    title: '',
    description: '',
    genre: 'Drama',
    tags: '',
    content_origin: 'live_shot',
    duration_minutes: 90
  });

  const genres = [
    'Drama', 'Comedy', 'Action', 'Horror', 'Thriller', 
    'Romance', 'Sci-Fi', 'Fantasy', 'Documentary', 'Animation'
  ];

  const contentOrigins = [
    { id: 'live_shot', name: 'Live Shot', desc: 'Traditional live-action filming' },
    { id: 'ai_assisted', name: 'AI Assisted', desc: 'Live shot with AI enhancement' },
    { id: 'ai_generated', name: 'AI Generated', desc: 'Fully AI-created content' },
    { id: 'mixed', name: 'Mixed', desc: 'Combination of AI and live elements' }
  ];

  useEffect(() => {
    fetchDestinations();
  }, []);

  const fetchDestinations = async () => {
    try {
      const response = await sessionFetch(`${API_URL}/api/onboarding/destinations`);
      const data = await response.json();
      setDestinations(data.destinations);
    } catch (error) {
      console.error('Failed to fetch destinations:', error);
    }
  };

  const handleUpload = async () => {
    if (!user?.id) return;
    
    setUploading(true);
    try {
      const response = await sessionFetch(`${API_URL}/api/onboarding/film/upload`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          creator_id: user.id,
          title: formData.title,
          description: formData.description,
          genre: formData.genre,
          tags: formData.tags.split(',').map(t => t.trim()).filter(t => t),
          content_origin: formData.content_origin,
          duration_minutes: parseInt(formData.duration_minutes)
        })
      });
      
      const data = await response.json();
      if (response.ok) {
        setUploadData(data);
        setStep(2);
        // Auto-start analysis
        handleAnalyze(data.upload_id);
      }
    } catch (error) {
      console.error('Upload failed:', error);
    } finally {
      setUploading(false);
    }
  };

  const handleAnalyze = async (uploadId) => {
    setAnalyzing(true);
    try {
      const response = await sessionFetch(`${API_URL}/api/onboarding/film/${uploadId}/analyze`, {
        method: 'POST'
      });
      
      const data = await response.json();
      if (response.ok) {
        setAnalysisResult(data);
        setStep(3);
      }
    } catch (error) {
      console.error('Analysis failed:', error);
    } finally {
      setAnalyzing(false);
    }
  };

  const handlePublish = async (destination) => {
    if (!uploadData?.upload_id) return;
    
    try {
      const response = await sessionFetch(`${API_URL}/api/onboarding/film/${uploadData.upload_id}/publish`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          upload_id: uploadData.upload_id,
          destination
        })
      });
      
      const data = await response.json();
      if (response.ok) {
        setPublishResult(data);
        setStep(4);
      }
    } catch (error) {
      console.error('Publish failed:', error);
    }
  };

  const handleCreateTrailer = async () => {
    if (!uploadData?.upload_id) return;
    
    try {
      await sessionFetch(`${API_URL}/api/onboarding/film/${uploadData.upload_id}/trailer`, {
        method: 'POST'
      });
      alert('Trailer creation started!');
    } catch (error) {
      console.error('Trailer creation failed:', error);
    }
  };

  const handleCreateHighlights = async () => {
    if (!uploadData?.upload_id) return;
    
    try {
      await sessionFetch(`${API_URL}/api/onboarding/film/${uploadData.upload_id}/highlights?count=5`, {
        method: 'POST'
      });
      alert('Highlights creation started!');
    } catch (error) {
      console.error('Highlights creation failed:', error);
    }
  };

  return (
    <div className="min-h-screen bg-gray-900 text-white p-6">
      <div className="max-w-4xl mx-auto">
        {/* Header */}
        <div className="flex items-center gap-4 mb-8">
          <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-amber-500 to-orange-600 flex items-center justify-center">
            <Film className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-2xl font-bold">Indie Film Upload</h1>
            <p className="text-gray-400">Upload your film for S.A.C.A.R.R. Analysis and distribution</p>
          </div>
        </div>

        {/* Progress Steps */}
        <div className="flex items-center gap-4 mb-12">
          {['Upload Details', 'S.A.C.A.R.R. Analysis', 'Choose Destination', 'Published'].map((label, idx) => (
            <React.Fragment key={idx}>
              <div className={`flex items-center gap-2 ${step > idx + 1 ? 'text-green-400' : step === idx + 1 ? 'text-cyan-400' : 'text-gray-500'}`}>
                <div className={`w-8 h-8 rounded-full flex items-center justify-center ${
                  step > idx + 1 ? 'bg-green-500' : step === idx + 1 ? 'bg-cyan-500' : 'bg-gray-700'
                } text-white`}>
                  {step > idx + 1 ? <CheckCircle className="w-5 h-5" /> : idx + 1}
                </div>
                <span className="text-sm hidden md:inline">{label}</span>
              </div>
              {idx < 3 && <div className="flex-1 h-px bg-gray-700"></div>}
            </React.Fragment>
          ))}
        </div>

        {/* Step 1: Upload Form */}
        {step === 1 && (
          <div className="bg-gray-800/50 rounded-xl p-8" data-testid="indie-film-upload-form">
            <h2 className="text-xl font-semibold mb-6">Film Details</h2>
            
            <div className="space-y-6">
              <div>
                <label className="block text-sm font-medium mb-2">Title *</label>
                <input
                  type="text"
                  value={formData.title}
                  onChange={(e) => setFormData({...formData, title: e.target.value})}
                  placeholder="Enter film title"
                  className="w-full px-4 py-3 bg-gray-700 border border-gray-600 rounded-lg focus:ring-2 focus:ring-cyan-500"
                  data-testid="film-title-input"
                />
              </div>
              
              <div>
                <label className="block text-sm font-medium mb-2">Description</label>
                <textarea
                  value={formData.description}
                  onChange={(e) => setFormData({...formData, description: e.target.value})}
                  placeholder="Brief description of your film"
                  rows={3}
                  className="w-full px-4 py-3 bg-gray-700 border border-gray-600 rounded-lg focus:ring-2 focus:ring-cyan-500"
                />
              </div>
              
              <div className="grid md:grid-cols-2 gap-6">
                <div>
                  <label className="block text-sm font-medium mb-2">Genre</label>
                  <select
                    value={formData.genre}
                    onChange={(e) => setFormData({...formData, genre: e.target.value})}
                    className="w-full px-4 py-3 bg-gray-700 border border-gray-600 rounded-lg focus:ring-2 focus:ring-cyan-500"
                  >
                    {genres.map(genre => (
                      <option key={genre} value={genre}>{genre}</option>
                    ))}
                  </select>
                </div>
                
                <div>
                  <label className="block text-sm font-medium mb-2">Duration (minutes)</label>
                  <input
                    type="number"
                    value={formData.duration_minutes}
                    onChange={(e) => setFormData({...formData, duration_minutes: e.target.value})}
                    min="1"
                    max="300"
                    className="w-full px-4 py-3 bg-gray-700 border border-gray-600 rounded-lg focus:ring-2 focus:ring-cyan-500"
                  />
                </div>
              </div>
              
              <div>
                <label className="block text-sm font-medium mb-2">Tags (comma separated)</label>
                <input
                  type="text"
                  value={formData.tags}
                  onChange={(e) => setFormData({...formData, tags: e.target.value})}
                  placeholder="indie, drama, emotional"
                  className="w-full px-4 py-3 bg-gray-700 border border-gray-600 rounded-lg focus:ring-2 focus:ring-cyan-500"
                />
              </div>
              
              <div>
                <label className="block text-sm font-medium mb-3">Content Origin</label>
                <div className="grid md:grid-cols-2 gap-3">
                  {contentOrigins.map(origin => (
                    <button
                      key={origin.id}
                      type="button"
                      onClick={() => setFormData({...formData, content_origin: origin.id})}
                      className={`p-4 rounded-lg border-2 text-left transition-all ${
                        formData.content_origin === origin.id
                          ? 'border-cyan-500 bg-cyan-500/10'
                          : 'border-gray-700 hover:border-gray-600'
                      }`}
                    >
                      <div className="font-medium">{origin.name}</div>
                      <div className="text-sm text-gray-400">{origin.desc}</div>
                    </button>
                  ))}
                </div>
              </div>
              
              <button
                onClick={handleUpload}
                disabled={!formData.title || uploading}
                className="w-full py-4 bg-gradient-to-r from-amber-500 to-orange-600 rounded-lg font-semibold flex items-center justify-center gap-2 hover:from-amber-600 hover:to-orange-700 disabled:opacity-50"
                data-testid="upload-submit-btn"
              >
                {uploading ? (
                  <>
                    <div className="animate-spin rounded-full h-5 w-5 border-t-2 border-b-2 border-white"></div>
                    Uploading...
                  </>
                ) : (
                  <>
                    <Upload className="w-5 h-5" /> Upload & Analyze
                  </>
                )}
              </button>
            </div>
          </div>
        )}

        {/* Step 2: Analyzing */}
        {step === 2 && analyzing && (
          <div className="bg-gray-800/50 rounded-xl p-12 text-center">
            <div className="animate-spin rounded-full h-16 w-16 border-t-2 border-b-2 border-cyan-500 mx-auto mb-6"></div>
            <h2 className="text-xl font-semibold mb-2">Running S.A.C.A.R.R. Analysis</h2>
            <p className="text-gray-400">Scene Assessment • Content Analysis • Rating • Rendering</p>
          </div>
        )}

        {/* Step 3: Analysis Results & Destination */}
        {step === 3 && analysisResult && (
          <div className="space-y-6">
            {/* Analysis Results */}
            <div className="bg-gray-800/50 rounded-xl p-6" data-testid="sacarr-analysis-result">
              <div className="flex items-center justify-between mb-6">
                <h2 className="text-xl font-semibold">S.A.C.A.R.R. Analysis Results</h2>
                {analysisResult.approved ? (
                  <span className="flex items-center gap-2 px-4 py-2 bg-green-500/20 text-green-400 rounded-full">
                    <CheckCircle className="w-5 h-5" /> Approved
                  </span>
                ) : (
                  <span className="flex items-center gap-2 px-4 py-2 bg-red-500/20 text-red-400 rounded-full">
                    <XCircle className="w-5 h-5" /> Not Approved
                  </span>
                )}
              </div>
              
              <div className="grid md:grid-cols-3 gap-6 mb-6">
                <div className="bg-gray-700/50 rounded-lg p-4">
                  <div className="text-sm text-gray-400 mb-1">Overall Score</div>
                  <div className="text-3xl font-bold text-cyan-400">{(analysisResult.overall_score * 100).toFixed(0)}%</div>
                </div>
                <div className="bg-gray-700/50 rounded-lg p-4">
                  <div className="text-sm text-gray-400 mb-1">Scene Quality</div>
                  <div className="text-3xl font-bold">{(analysisResult.scene_assessment.quality_score * 100).toFixed(0)}%</div>
                </div>
                <div className="bg-gray-700/50 rounded-lg p-4">
                  <div className="text-sm text-gray-400 mb-1">Suggested Rating</div>
                  <div className="text-3xl font-bold text-amber-400">{analysisResult.rating.suggested}</div>
                </div>
              </div>
              
              <div className="grid md:grid-cols-2 gap-6">
                <div>
                  <h3 className="font-medium mb-3">Content Analysis</h3>
                  <div className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span className="text-gray-400">Violence Level</span>
                      <span>{analysisResult.content_analysis.violence_level}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-gray-400">Adult Content</span>
                      <span>{analysisResult.content_analysis.adult_content ? 'Yes' : 'No'}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-gray-400">Language</span>
                      <span>{analysisResult.content_analysis.language_rating}</span>
                    </div>
                  </div>
                </div>
                <div>
                  <h3 className="font-medium mb-3">Rendering Quality</h3>
                  <div className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span className="text-gray-400">Resolution</span>
                      <span>{analysisResult.rendering_quality.resolution}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-gray-400">Frame Rate</span>
                      <span>{analysisResult.rendering_quality.frame_rate} fps</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-gray-400">Audio</span>
                      <span>{analysisResult.rendering_quality.audio}</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* Optional Editing */}
            {analysisResult.approved && (
              <div className="bg-gray-800/50 rounded-xl p-6">
                <h2 className="text-xl font-semibold mb-4">Optional: Create Marketing Assets</h2>
                <div className="grid md:grid-cols-3 gap-4">
                  <button
                    onClick={handleCreateTrailer}
                    className="p-4 border border-gray-700 rounded-lg hover:border-cyan-500 hover:bg-cyan-500/5 transition-all flex items-center gap-3"
                  >
                    <PlayCircle className="w-8 h-8 text-cyan-400" />
                    <div className="text-left">
                      <div className="font-medium">Auto Trailer</div>
                      <div className="text-sm text-gray-400">2-minute highlight reel</div>
                    </div>
                  </button>
                  <button
                    onClick={handleCreateHighlights}
                    className="p-4 border border-gray-700 rounded-lg hover:border-cyan-500 hover:bg-cyan-500/5 transition-all flex items-center gap-3"
                  >
                    <Scissors className="w-8 h-8 text-purple-400" />
                    <div className="text-left">
                      <div className="font-medium">Highlight Clips</div>
                      <div className="text-sm text-gray-400">5 short clips</div>
                    </div>
                  </button>
                  <button
                    className="p-4 border border-gray-700 rounded-lg hover:border-cyan-500 hover:bg-cyan-500/5 transition-all flex items-center gap-3"
                  >
                    <Image className="w-8 h-8 text-amber-400" />
                    <div className="text-left">
                      <div className="font-medium">Auto Thumbnails</div>
                      <div className="text-sm text-gray-400">Generated from key scenes</div>
                    </div>
                  </button>
                </div>
              </div>
            )}

            {/* Destination Selection */}
            {analysisResult.approved && (
              <div className="bg-gray-800/50 rounded-xl p-6">
                <h2 className="text-xl font-semibold mb-4">Choose Distribution Destination</h2>
                <div className="grid md:grid-cols-3 gap-4">
                  {destinations.map(dest => (
                    <button
                      key={dest.id}
                      onClick={() => handlePublish(dest.id)}
                      className="p-6 border-2 border-gray-700 rounded-xl hover:border-cyan-500 transition-all text-left"
                      data-testid={`publish-destination-${dest.id}`}
                    >
                      <Globe className="w-8 h-8 text-cyan-400 mb-3" />
                      <h3 className="font-semibold mb-1">{dest.name}</h3>
                      <p className="text-sm text-gray-400 mb-3">{dest.description}</p>
                      <div className="flex flex-wrap gap-2">
                        {dest.features.map((feature, idx) => (
                          <span key={idx} className="px-2 py-1 bg-gray-700/50 rounded text-xs">
                            {feature}
                          </span>
                        ))}
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Step 4: Published */}
        {step === 4 && publishResult && (
          <div className="bg-gradient-to-br from-green-500/20 to-cyan-500/20 rounded-xl p-12 text-center" data-testid="publish-success">
            <div className="w-20 h-20 rounded-full bg-green-500 flex items-center justify-center mx-auto mb-6">
              <CheckCircle className="w-10 h-10" />
            </div>
            <h2 className="text-2xl font-bold mb-2">Film Published!</h2>
            <p className="text-gray-300 mb-4">"{publishResult.title}" is now live on {publishResult.destination_description}</p>
            <p className="text-sm text-gray-400">Published at: {new Date(publishResult.published_at).toLocaleString()}</p>
            
            <div className="mt-8 flex justify-center gap-4">
              <button
                onClick={() => {
                  setStep(1);
                  setFormData({
                    title: '',
                    description: '',
                    genre: 'Drama',
                    tags: '',
                    content_origin: 'live_shot',
                    duration_minutes: 90
                  });
                  setUploadData(null);
                  setAnalysisResult(null);
                  setPublishResult(null);
                }}
                className="px-6 py-3 bg-gray-700 rounded-lg hover:bg-gray-600"
              >
                Upload Another Film
              </button>
              <button
                onClick={() => window.location.href = '/creator'}
                className="px-6 py-3 bg-cyan-500 rounded-lg hover:bg-cyan-600"
              >
                Go to Dashboard
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default IndieFilmUpload;
