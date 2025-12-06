import React, { useState } from 'react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent } from '@/components/ui/card';
import { toast } from 'sonner';
import {
  Upload, Download, Clock, Languages, FileText,
  Plus, Minus, Save, Trash2, Edit2, Check, X
} from 'lucide-react';

const SubtitleEditor = ({ api }) => {
  const [subtitles, setSubtitles] = useState([]);
  const [currentFormat, setCurrentFormat] = useState('srt');
  const [editingIndex, setEditingIndex] = useState(null);
  const [editText, setEditText] = useState('');
  const [syncOffset, setSyncOffset] = useState(0);

  const handleFileUpload = async (event) => {
    const file = event.target.files[0];
    if (!file) return;

    try {
      const formData = new FormData();
      formData.append('file', file);

      toast.info('Parsing subtitle file...');
      const res = await api.post('/subtitles/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });

      setSubtitles(res.data.subtitles);
      setCurrentFormat(res.data.format);
      toast.success(`Loaded ${res.data.subtitle_count} subtitles`);
    } catch (err) {
      console.error('Upload failed:', err);
      toast.error('Failed to parse subtitle file');
    }
  };

  const handleSync = async () => {
    if (subtitles.length === 0) {
      toast.error('No subtitles loaded');
      return;
    }

    try {
      toast.info('Syncing subtitles...');
      const res = await api.post('/subtitles/sync', {
        subtitles: subtitles,
        offset_ms: syncOffset
      });

      setSubtitles(res.data.subtitles);
      toast.success(`Subtitles ${res.data.sync_info.direction} by ${Math.abs(syncOffset)}ms`);
      setSyncOffset(0);
    } catch (err) {
      console.error('Sync failed:', err);
      toast.error('Failed to sync subtitles');
    }
  };

  const handleExport = async (format) => {
    if (subtitles.length === 0) {
      toast.error('No subtitles to export');
      return;
    }

    try {
      toast.info(`Exporting as ${format.toUpperCase()}...`);
      const res = await api.post('/subtitles/export', {
        subtitles: subtitles,
        format: format
      });

      // Download file
      const blob = new Blob([res.data.content], { type: 'text/plain' });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = res.data.filename;
      a.click();
      window.URL.revokeObjectURL(url);

      toast.success(`Exported as ${format.toUpperCase()}`);
    } catch (err) {
      console.error('Export failed:', err);
      toast.error('Failed to export subtitles');
    }
  };

  const startEdit = (index) => {
    setEditingIndex(index);
    setEditText(subtitles[index].text);
  };

  const saveEdit = () => {
    if (editingIndex === null) return;

    const updated = [...subtitles];
    updated[editingIndex].text = editText;
    setSubtitles(updated);
    setEditingIndex(null);
    setEditText('');
    toast.success('Subtitle updated');
  };

  const cancelEdit = () => {
    setEditingIndex(null);
    setEditText('');
  };

  const deleteSubtitle = (index) => {
    if (!confirm('Delete this subtitle?')) return;

    const updated = subtitles.filter((_, i) => i !== index);
    // Reindex
    updated.forEach((sub, i) => {
      sub.index = i + 1;
    });
    setSubtitles(updated);
    toast.success('Subtitle deleted');
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-white">Subtitle Editor</h2>
          <p className="text-gray-400 text-sm">
            Edit, sync, and convert subtitles (SRT, VTT, SSA/ASS)
          </p>
        </div>
        {subtitles.length > 0 && (
          <Badge className="bg-blue-600">{subtitles.length} Subtitles</Badge>
        )}
      </div>

      {/* Upload Section */}
      <Card className="bg-gray-800 border-gray-700">
        <CardContent className="p-6">
          <div className="flex items-center gap-4">
            <input
              type="file"
              id="subtitle-upload"
              accept=".srt,.vtt,.ssa,.ass"
              onChange={handleFileUpload}
              className="hidden"
            />
            <label htmlFor="subtitle-upload">
              <Button asChild className="bg-blue-600 hover:bg-blue-700">
                <span className="cursor-pointer">
                  <Upload className="w-4 h-4 mr-2" />
                  Upload Subtitle File
                </span>
              </Button>
            </label>
            <div className="text-sm text-gray-400">
              Supported: SRT, VTT, SSA, ASS
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Tools */}
      {subtitles.length > 0 && (
        <Card className="bg-gray-800 border-gray-700">
          <CardContent className="p-6 space-y-4">
            {/* Sync Controls */}
            <div>
              <label className="text-white font-semibold mb-2 block flex items-center gap-2">
                <Clock className="w-4 h-4" />
                Sync Timing
              </label>
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setSyncOffset(syncOffset - 1000)}
                >
                  <Minus className="w-4 h-4 mr-1" />
                  -1s
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setSyncOffset(syncOffset - 100)}
                >
                  -100ms
                </Button>
                <input
                  type="number"
                  value={syncOffset}
                  onChange={(e) => setSyncOffset(parseInt(e.target.value) || 0)}
                  className="bg-gray-700 text-white px-3 py-2 rounded w-32 text-center"
                  placeholder="Offset (ms)"
                />
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setSyncOffset(syncOffset + 100)}
                >
                  +100ms
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setSyncOffset(syncOffset + 1000)}
                >
                  <Plus className="w-4 h-4 mr-1" />
                  +1s
                </Button>
                <Button onClick={handleSync} className="bg-green-600 hover:bg-green-700">
                  Apply Sync
                </Button>
              </div>
              <p className="text-xs text-gray-500 mt-2">
                Positive = delay (subtitles appear later), Negative = advance (subtitles appear earlier)
              </p>
            </div>

            {/* Export Controls */}
            <div>
              <label className="text-white font-semibold mb-2 block flex items-center gap-2">
                <Download className="w-4 h-4" />
                Export As
              </label>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => handleExport('srt')}
                >
                  <FileText className="w-4 h-4 mr-1" />
                  SRT
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => handleExport('vtt')}
                >
                  <FileText className="w-4 h-4 mr-1" />
                  VTT
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => handleExport('ass')}
                >
                  <FileText className="w-4 h-4 mr-1" />
                  ASS
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Subtitle List */}
      {subtitles.length > 0 ? (
        <div className="space-y-2">
          <h3 className="text-lg font-semibold text-white">Subtitle Entries</h3>
          <div className="space-y-2 max-h-[500px] overflow-y-auto">
            {subtitles.map((sub, index) => (
              <Card key={index} className="bg-gray-800 border-gray-700 hover:border-blue-500 transition-colors">
                <CardContent className="p-4">
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-2">
                        <Badge variant="outline" className="text-xs">
                          #{sub.index}
                        </Badge>
                        <span className="text-xs text-gray-400">
                          {sub.start} → {sub.end}
                        </span>
                      </div>
                      
                      {editingIndex === index ? (
                        <div className="space-y-2">
                          <textarea
                            value={editText}
                            onChange={(e) => setEditText(e.target.value)}
                            className="w-full bg-gray-700 text-white px-3 py-2 rounded resize-none"
                            rows={3}
                          />
                          <div className="flex gap-2">
                            <Button size="sm" onClick={saveEdit} className="bg-green-600">
                              <Check className="w-4 h-4 mr-1" />
                              Save
                            </Button>
                            <Button size="sm" variant="outline" onClick={cancelEdit}>
                              <X className="w-4 h-4 mr-1" />
                              Cancel
                            </Button>
                          </div>
                        </div>
                      ) : (
                        <p className="text-white whitespace-pre-wrap">{sub.text}</p>
                      )}
                    </div>
                    
                    {editingIndex !== index && (
                      <div className="flex gap-1">
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => startEdit(index)}
                        >
                          <Edit2 className="w-4 h-4" />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => deleteSubtitle(index)}
                          className="text-red-400 hover:text-red-300"
                        >
                          <Trash2 className="w-4 h-4" />
                        </Button>
                      </div>
                    )}
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      ) : (
        <Card className="bg-gray-800 border-gray-700">
          <CardContent className="p-12 text-center">
            <FileText className="w-16 h-16 mx-auto mb-4 text-gray-600" />
            <p className="text-gray-400">Upload a subtitle file to start editing</p>
            <p className="text-gray-500 text-sm mt-2">
              Supported formats: SRT, VTT, SSA, ASS
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  );
};

export default SubtitleEditor;
