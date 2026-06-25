import React from 'react';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Download, Zap } from 'lucide-react';

export default function ExportJobsList({ jobs, stylePresets, onCreateFirst }) {
  if (jobs.length === 0) {
    return (
      <div className="text-center py-20" data-testid="empty-exports">
        <Download className="w-20 h-20 text-gray-600 mx-auto mb-4" />
        <h3 className="text-2xl font-semibold text-gray-400 mb-2">No exports yet</h3>
        <p className="text-gray-500 mb-6">Create your first professional export</p>
        <Button
          onClick={onCreateFirst}
          className="bg-gradient-to-r from-emerald-600 to-teal-600"
          data-testid="create-first-export-btn"
        >
          <Download className="w-4 h-4 mr-2" />
          Create Export
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-4" data-testid="export-jobs-list">
      {jobs.map((job) => (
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
                <div><span className="font-semibold">Resolution:</span> {job.resolution}</div>
                <div><span className="font-semibold">Codec:</span> {job.video_codec.toUpperCase()}</div>
                <div><span className="font-semibold">Audio:</span> {job.audio_codec}</div>
                <div><span className="font-semibold">Size:</span> ~{job.estimated_file_size_mb}MB</div>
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
  );
}
