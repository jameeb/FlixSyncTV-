import React, { useState, useEffect, useCallback } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Checkbox } from '@/components/ui/checkbox';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Label } from '@/components/ui/label';
import { Upload, Film, Music, Image, Video, FileVideo, Home, CheckCircle, AlertCircle, Loader2, ShieldCheck } from 'lucide-react';
import { toast } from 'sonner';
import AgeVerificationModal from '@/components/AgeVerificationModal';
import ContentPolicyModal from '@/components/ContentPolicyModal';

const ContentUpload = () => {
  const { api } = useAuth();
  const navigate = useNavigate();
  const [uploadLimits, setUploadLimits] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState({});
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [dragActive, setDragActive] = useState(false);
  
  // Content Policy & Compliance
  const [contentRating, setContentRating] = useState('PG');
  const [ownsRights, setOwnsRights] = useState(false);
  const [policyAccepted, setPolicyAccepted] = useState(false);
  const [showPolicyModal, setShowPolicyModal] = useState(false);
  const [showAgeVerification, setShowAgeVerification] = useState(false);
  const [userVerified18, setUserVerified18] = useState(false);

  useEffect(() => {
    loadUploadLimits();
  }, []);

  const loadUploadLimits = async () => {
    try {
      const res = await api.get('/upload/limits');
      setUploadLimits(res.data);
    } catch (err) {
      toast.error('Failed to load upload limits');
    }
  };

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = useCallback((e, uploadType) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileUpload(e.dataTransfer.files[0], uploadType);
    }
  }, []);

  const handleFileSelect = (e, uploadType) => {
    if (e.target.files && e.target.files[0]) {
      handleFileUpload(e.target.files[0], uploadType);
    }
  };

  const handleFileUpload = async (file, uploadType) => {
    // Check compliance before upload
    if (!ownsRights) {
      toast.error('You must confirm you own the rights to this content');
      return;
    }
    
    if (!policyAccepted) {
      setShowPolicyModal(true);
      return;
    }
    
    // Check age verification for NSFW content
    if (['NC-17', 'NSFW/18+'].includes(contentRating) && !userVerified18) {
      setShowAgeVerification(true);
      return;
    }
    
    setUploading(true);
    const fileId = Date.now().toString();
    
    try {
      // Create progress entry
      setUploadProgress(prev => ({
        ...prev,
        [fileId]: { name: file.name, progress: 0, status: 'uploading' }
      }));

      const formData = new FormData();
      formData.append('file', file);

      // Simulate progress (in real implementation, use XHR with progress events)
      const progressInterval = setInterval(() => {
        setUploadProgress(prev => {
          const current = prev[fileId]?.progress || 0;
          if (current < 90) {
            return {
              ...prev,
              [fileId]: { ...prev[fileId], progress: current + 10 }
            };
          }
          return prev;
        });
      }, 200);

      const res = await api.post(`/upload/${uploadType}`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });

      clearInterval(progressInterval);

      setUploadProgress(prev => ({
        ...prev,
        [fileId]: { ...prev[fileId], progress: 100, status: 'complete' }
      }));

      setUploadedFiles(prev => [res.data, ...prev]);
      toast.success(`${uploadType} uploaded successfully!`);

      // Clear progress after 2 seconds
      setTimeout(() => {
        setUploadProgress(prev => {
          const newProgress = { ...prev };
          delete newProgress[fileId];
          return newProgress;
        });
      }, 2000);

    } catch (err) {
      setUploadProgress(prev => ({
        ...prev,
        [fileId]: { ...prev[fileId], status: 'error' }
      }));
      toast.error(err.response?.data?.detail || 'Upload failed');
    } finally {
      setUploading(false);
    }
  };

  const UploadZone = ({ type, accept, icon: Icon, title, description }) => (
    <div
      className={`border-2 border-dashed rounded-lg p-8 text-center transition-all ${
        dragActive ? 'border-purple-500 bg-purple-500/10' : 'border-slate-700 hover:border-purple-500/50'
      }`}
      onDragEnter={handleDrag}
      onDragLeave={handleDrag}
      onDragOver={handleDrag}
      onDrop={(e) => handleDrop(e, type)}
    >
      <Icon className="w-12 h-12 mx-auto mb-4 text-purple-400" />
      <h3 className="text-xl font-semibold text-white mb-2">{title}</h3>
      <p className="text-gray-400 mb-4">{description}</p>
      <input
        type="file"
        accept={accept}
        onChange={(e) => handleFileSelect(e, type)}
        className="hidden"
        id={`file-input-${type}`}
      />
      <Button
        onClick={() => document.getElementById(`file-input-${type}`).click()}
        disabled={uploading}
        className="bg-gradient-to-r from-purple-600 to-blue-600"
      >
        <Upload className="w-4 h-4 mr-2" />
        Choose File
      </Button>
      <p className="text-sm text-gray-500 mt-2">or drag and drop</p>
    </div>
  );

  const formatFileSize = (bytes) => {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
    return (bytes / (1024 * 1024 * 1024)).toFixed(1) + ' GB';
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm">
        <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
          <div className="flex items-center gap-2">
            <Upload className="w-7 h-7 text-purple-400" />
            <span className="text-2xl font-bold text-white">Content Upload</span>
          </div>
          <div className="flex items-center gap-4">
            <Button variant="ghost" onClick={() => navigate('/')}>
              <Home className="w-4 h-4 mr-2" />
              Home
            </Button>
            <Button variant="ghost" onClick={() => navigate('/creator')}>
              <Film className="w-4 h-4 mr-2" />
              Dashboard
            </Button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-12">
        {/* Content Policy & Compliance */}
        <Card className="bg-slate-900/50 border-slate-800 mb-8">
          <CardHeader>
            <CardTitle className="text-white flex items-center gap-2">
              <ShieldCheck className="w-5 h-5 text-blue-400" />
              Content Policy & Compliance
            </CardTitle>
            <CardDescription className="text-gray-400">
              Required information for all uploads
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div>
                <Label className="text-gray-300 mb-2 block">Content Rating *</Label>
                <Select value={contentRating} onValueChange={setContentRating}>
                  <SelectTrigger className="bg-slate-800 border-slate-700 text-white">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="G">G - General Audiences</SelectItem>
                    <SelectItem value="PG">PG - Parental Guidance</SelectItem>
                    <SelectItem value="PG-13">PG-13 - Parents Cautioned (13+)</SelectItem>
                    <SelectItem value="R">R - Restricted (17+)</SelectItem>
                    <SelectItem value="NC-17">NC-17 - Adults Only (18+)</SelectItem>
                    <SelectItem value="NSFW/18+">NSFW/18+ - Adult Content</SelectItem>
                  </SelectContent>
                </Select>
                {['NC-17', 'NSFW/18+'].includes(contentRating) && !userVerified18 && (
                  <p className="text-yellow-400 text-xs mt-1">
                    ⚠️ Age verification required for this rating
                  </p>
                )}
              </div>

              <div className="space-y-3">
                <div className="flex items-start space-x-2">
                  <Checkbox
                    id="owns-rights"
                    checked={ownsRights}
                    onCheckedChange={setOwnsRights}
                  />
                  <label htmlFor="owns-rights" className="text-sm text-white cursor-pointer">
                    I own all rights to this content and have permission to upload it
                  </label>
                </div>

                <div className="flex items-start space-x-2">
                  <Checkbox
                    id="policy-accepted"
                    checked={policyAccepted}
                    onCheckedChange={setPolicyAccepted}
                  />
                  <label htmlFor="policy-accepted" className="text-sm text-white cursor-pointer">
                    I agree to the{' '}
                    <span
                      className="text-blue-400 hover:underline cursor-pointer"
                      onClick={() => setShowPolicyModal(true)}
                    >
                      Content Policy & Guidelines
                    </span>
                  </label>
                </div>
              </div>
            </div>

            {!ownsRights || !policyAccepted ? (
              <div className="p-3 bg-yellow-900/20 border border-yellow-800 rounded-lg">
                <p className="text-yellow-400 text-sm">
                  ⚠️ Please complete all required compliance checks before uploading
                </p>
              </div>
            ) : (
              <div className="p-3 bg-green-900/20 border border-green-800 rounded-lg">
                <p className="text-green-400 text-sm flex items-center gap-2">
                  <CheckCircle className="w-4 h-4" />
                  Compliance verified - Ready to upload
                </p>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Upload Limits */}
        {uploadLimits && (
          <Card className="bg-slate-900/50 border-slate-800 mb-8">
            <CardHeader>
              <CardTitle className="text-white">Upload Limits</CardTitle>
              <CardDescription className="text-gray-400">
                Your current plan allows these upload limits
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="bg-slate-800/50 p-4 rounded-lg">
                  <p className="text-gray-400 text-sm">Max File Size</p>
                  <p className="text-2xl font-bold text-white">
                    {uploadLimits.premium.max_file_size_mb} MB
                  </p>
                </div>
                <div className="bg-slate-800/50 p-4 rounded-lg">
                  <p className="text-gray-400 text-sm">Total Storage</p>
                  <p className="text-2xl font-bold text-white">
                    {uploadLimits.premium.max_total_storage_gb} GB
                  </p>
                </div>
                <div className="bg-slate-800/50 p-4 rounded-lg">
                  <p className="text-gray-400 text-sm">Format Support</p>
                  <p className="text-2xl font-bold text-white">
                    {uploadLimits.premium.allowed_formats}
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>
        )}

        {/* Upload Progress */}
        {Object.keys(uploadProgress).length > 0 && (
          <Card className="bg-slate-900/50 border-slate-800 mb-8">
            <CardHeader>
              <CardTitle className="text-white">Upload Progress</CardTitle>
            </CardHeader>
            <CardContent>
              {Object.entries(uploadProgress).map(([id, { name, progress, status }]) => (
                <div key={id} className="mb-4 last:mb-0">
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center gap-2">
                      {status === 'complete' && <CheckCircle className="w-5 h-5 text-green-500" />}
                      {status === 'error' && <AlertCircle className="w-5 h-5 text-red-500" />}
                      {status === 'uploading' && <Loader2 className="w-5 h-5 text-purple-500 animate-spin" />}
                      <span className="text-white">{name}</span>
                    </div>
                    <span className="text-gray-400">{progress}%</span>
                  </div>
                  <div className="w-full bg-slate-800 rounded-full h-2">
                    <div
                      className={`h-2 rounded-full transition-all ${
                        status === 'error' ? 'bg-red-500' : 'bg-gradient-to-r from-purple-600 to-blue-600'
                      }`}
                      style={{ width: `${progress}%` }}
                    />
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        )}

        {/* Upload Tabs */}
        <Tabs defaultValue="video" className="w-full">
          <TabsList className="bg-slate-900/50 border border-slate-800">
            <TabsTrigger value="video" className="data-[state=active]:bg-purple-600">
              <FileVideo className="w-4 h-4 mr-2" />
              Video
            </TabsTrigger>
            <TabsTrigger value="audio" className="data-[state=active]:bg-purple-600">
              <Music className="w-4 h-4 mr-2" />
              Audio
            </TabsTrigger>
            <TabsTrigger value="image" className="data-[state=active]:bg-purple-600">
              <Image className="w-4 h-4 mr-2" />
              Image
            </TabsTrigger>
            <TabsTrigger value="animation" className="data-[state=active]:bg-purple-600">
              <Video className="w-4 h-4 mr-2" />
              Animation
            </TabsTrigger>
          </TabsList>

          <TabsContent value="video" className="mt-6">
            <UploadZone
              type="video"
              accept="video/*"
              icon={FileVideo}
              title="Upload Video"
              description="MP4, MOV, AVI, MKV, WebM"
            />
          </TabsContent>

          <TabsContent value="audio" className="mt-6">
            <UploadZone
              type="audio"
              accept="audio/*"
              icon={Music}
              title="Upload Audio"
              description="MP3, WAV, AAC, FLAC, OGG"
            />
          </TabsContent>

          <TabsContent value="image" className="mt-6">
            <UploadZone
              type="image"
              accept="image/*"
              icon={Image}
              title="Upload Image"
              description="JPG, PNG, WebP, GIF"
            />
          </TabsContent>

          <TabsContent value="animation" className="mt-6">
            <UploadZone
              type="animation"
              accept=".gif,.webm,.apng"
              icon={Video}
              title="Upload Animation"
              description="GIF, WebM, APNG"
            />
          </TabsContent>
        </Tabs>

        {/* Uploaded Files */}
        {uploadedFiles.length > 0 && (
          <Card className="bg-slate-900/50 border-slate-800 mt-8">
            <CardHeader>
              <CardTitle className="text-white">Recently Uploaded</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {uploadedFiles.map((file) => (
                  <div
                    key={file.file_id}
                    className="flex items-center justify-between p-4 bg-slate-800/50 rounded-lg"
                  >
                    <div className="flex items-center gap-3">
                      <CheckCircle className="w-5 h-5 text-green-500" />
                      <div>
                        <p className="text-white font-medium">{file.filename}</p>
                        <p className="text-sm text-gray-400">
                          {file.file_type} • {formatFileSize(file.size_bytes)}
                        </p>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}
      </main>

      {/* Age Verification Modal */}
      <AgeVerificationModal
        open={showAgeVerification}
        onOpenChange={setShowAgeVerification}
        onVerified={() => setUserVerified18(true)}
        api={api}
      />

      {/* Content Policy Modal */}
      <ContentPolicyModal
        open={showPolicyModal}
        onOpenChange={setShowPolicyModal}
        onAccept={() => setPolicyAccepted(true)}
        api={api}
      />
    </div>
  );
};

export default ContentUpload;
