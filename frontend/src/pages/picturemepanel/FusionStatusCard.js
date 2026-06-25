import React from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { CheckCircle2, AlertCircle, Loader2 } from 'lucide-react';
import { humanizeModelName } from '@/utils/layerLabels';

export default function FusionStatusCard({ fusionStatus }) {
  const borderClass =
    fusionStatus.status === 'completed' ? 'border-green-500 bg-green-950/10' :
    fusionStatus.status === 'failed' ? 'border-red-500 bg-red-950/10' :
    fusionStatus.status === 'processing' ? 'border-pink-500 bg-pink-950/10' :
    'border-gray-500';

  const barClass =
    fusionStatus.status === 'completed' ? 'bg-green-500' :
    fusionStatus.status === 'failed' ? 'bg-red-500' :
    'bg-pink-500';

  return (
    <Card className={`mb-6 border-2 ${borderClass}`} data-testid="pictureme-fusion-status-card">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          {fusionStatus.status === 'completed' && <CheckCircle2 className="h-5 w-5 text-green-500" />}
          {fusionStatus.status === 'failed' && <AlertCircle className="h-5 w-5 text-red-500" />}
          {fusionStatus.status === 'processing' && <Loader2 className="h-5 w-5 text-pink-500 animate-spin" />}
          Image Generation {fusionStatus.status === 'completed' ? 'Complete' :
                            fusionStatus.status === 'failed' ? 'Failed' : 'In Progress'}
        </CardTitle>
        <CardDescription>Fusion ID: {fusionStatus.fusion_id}</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="mb-6">
          <div className="flex justify-between text-sm mb-2">
            <span>Processing model {fusionStatus.current_model_index + 1} of {fusionStatus.total_models}</span>
            <span>{Math.round(fusionStatus.progress_percentage)}%</span>
          </div>
          <div className="w-full bg-gray-200 rounded-full h-4">
            <div
              className={`h-4 rounded-full transition-all duration-500 ${barClass}`}
              style={{ width: `${fusionStatus.progress_percentage}%` }}
            />
          </div>
        </div>

        <div className="space-y-2 mb-4">
          <h3 className="font-semibold text-sm mb-2">Model Pipeline:</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {fusionStatus.analysis.selected_models.map((model, index) => {
              const isCompleted = index < fusionStatus.current_model_index;
              const isCurrent = index === fusionStatus.current_model_index;
              return (
                <div
                  key={index}
                  className={`p-3 rounded-lg border flex items-center gap-3 ${
                    isCompleted ? 'border-green-500 bg-green-50/10' :
                    isCurrent ? 'border-pink-500 bg-pink-50/10 animate-pulse' :
                    'border-gray-300 bg-gray-50/10'
                  }`}
                >
                  <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${
                    isCompleted ? 'bg-green-500 text-white' :
                    isCurrent ? 'bg-pink-500 text-white' :
                    'bg-gray-300 text-gray-600'
                  }`}>
                    {index + 1}
                  </div>
                  <div className="flex-1">
                    <p className="font-semibold text-sm">{humanizeModelName(model)}</p>
                    <p className="text-xs text-gray-500">
                      {isCompleted ? 'Completed' : isCurrent ? 'Processing...' : 'Pending'}
                    </p>
                  </div>
                  {isCompleted && <CheckCircle2 className="h-4 w-4 text-green-500" />}
                  {isCurrent && <Loader2 className="h-4 w-4 text-pink-500 animate-spin" />}
                </div>
              );
            })}
          </div>
        </div>

        {fusionStatus.status === 'completed' && fusionStatus.final_output && (
          <div className="mt-4 p-4 bg-green-50/10 border border-green-500 rounded-lg">
            <p className="font-semibold text-green-700 mb-2 flex items-center gap-2">
              <CheckCircle2 className="h-5 w-5" />
              Image Generation Complete!
            </p>
            <p className="text-sm text-gray-600 mb-2">Your cinematic image has been created successfully.</p>
            <p className="text-xs text-gray-500">Output: {fusionStatus.final_output}</p>
          </div>
        )}

        {fusionStatus.status === 'failed' && fusionStatus.error_message && (
          <div className="mt-4 p-4 bg-red-50/10 border border-red-500 rounded-lg">
            <p className="font-semibold text-red-700 mb-2 flex items-center gap-2">
              <AlertCircle className="h-5 w-5" />
              Generation Failed
            </p>
            <p className="text-sm text-gray-600">{fusionStatus.error_message}</p>
            <p className="text-xs text-gray-500 mt-2">
              Note: Models require proper installation and configuration.
            </p>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
