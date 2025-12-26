import React from 'react';
import { useNavigate } from 'react-router-dom';
import { useWorkflow, WORKFLOW_STAGES } from '../contexts/WorkflowContext';
import { Button } from './ui/button';
import { 
  Film, Users, Video, Scissors, Eye, CheckCircle, Globe, 
  ChevronRight, ArrowRight, Loader2 
} from 'lucide-react';

const iconMap = {
  Film, Users, Video, Scissors, Eye, CheckCircle, Globe
};

export function WorkflowBar({ projectId, showNextButton = true }) {
  const navigate = useNavigate();
  const { 
    currentWorkflow, 
    loading, 
    nextStage, 
    canProceed,
    getCurrentStageIndex 
  } = useWorkflow();

  if (!currentWorkflow || currentWorkflow.project_id !== projectId) {
    return null;
  }

  const currentStageIndex = getCurrentStageIndex();

  const handleNextStage = async () => {
    const result = await nextStage();
    if (result) {
      // Navigate to the appropriate tool
      const nextStageData = WORKFLOW_STAGES[currentStageIndex + 1];
      if (nextStageData?.tool) {
        navigate(`/creator${nextStageData.tool}?project=${projectId}`);
      }
    }
  };

  const handleStageClick = (stage, index) => {
    // Allow clicking on completed stages or current stage
    if (index <= currentStageIndex) {
      navigate(`/creator${stage.tool}?project=${projectId}`);
    }
  };

  return (
    <div className="bg-slate-900/80 backdrop-blur-sm border-b border-purple-500/20 px-4 py-3">
      <div className="max-w-7xl mx-auto">
        {/* Workflow Progress Bar */}
        <div className="flex items-center justify-between gap-2 overflow-x-auto pb-2">
          {WORKFLOW_STAGES.map((stage, index) => {
            const Icon = iconMap[stage.icon] || Film;
            const isCompleted = index < currentStageIndex;
            const isCurrent = index === currentStageIndex;
            const isFuture = index > currentStageIndex;

            return (
              <React.Fragment key={stage.id}>
                <button
                  onClick={() => handleStageClick(stage, index)}
                  disabled={isFuture}
                  className={`
                    flex items-center gap-2 px-3 py-2 rounded-lg transition-all min-w-fit
                    ${isCompleted ? 'bg-green-500/20 text-green-400 hover:bg-green-500/30 cursor-pointer' : ''}
                    ${isCurrent ? 'bg-purple-500/30 text-purple-300 ring-2 ring-purple-500' : ''}
                    ${isFuture ? 'bg-slate-800/50 text-gray-500 cursor-not-allowed' : ''}
                  `}
                >
                  <Icon className={`w-4 h-4 ${isCompleted ? 'text-green-400' : isCurrent ? 'text-purple-400' : ''}`} />
                  <span className="text-sm font-medium whitespace-nowrap">{stage.name}</span>
                  {isCompleted && <CheckCircle className="w-3 h-3 text-green-400" />}
                </button>
                
                {index < WORKFLOW_STAGES.length - 1 && (
                  <ChevronRight className={`w-4 h-4 flex-shrink-0 ${index < currentStageIndex ? 'text-green-400' : 'text-gray-600'}`} />
                )}
              </React.Fragment>
            );
          })}
        </div>

        {/* Next Step Button */}
        {showNextButton && canProceed() && (
          <div className="flex justify-end mt-3 pt-3 border-t border-slate-700/50">
            <Button
              onClick={handleNextStage}
              disabled={loading}
              className="bg-gradient-to-r from-purple-600 to-pink-600 hover:from-purple-500 hover:to-pink-500"
            >
              {loading ? (
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
              ) : (
                <ArrowRight className="w-4 h-4 mr-2" />
              )}
              Next Step: {WORKFLOW_STAGES[currentStageIndex + 1]?.name}
            </Button>
          </div>
        )}
      </div>
    </div>
  );
}

// Compact version for smaller spaces
export function WorkflowBadge({ projectId }) {
  const { currentWorkflow, getCurrentStageIndex } = useWorkflow();

  if (!currentWorkflow || currentWorkflow.project_id !== projectId) {
    return null;
  }

  const currentStageIndex = getCurrentStageIndex();
  const currentStage = WORKFLOW_STAGES[currentStageIndex];
  const Icon = iconMap[currentStage?.icon] || Film;

  return (
    <div className="inline-flex items-center gap-2 px-3 py-1.5 bg-purple-500/20 rounded-full text-purple-300 text-sm">
      <Icon className="w-4 h-4" />
      <span>{currentStage?.name}</span>
      <span className="text-purple-500">•</span>
      <span className="text-gray-400">{currentStageIndex + 1}/{WORKFLOW_STAGES.length}</span>
    </div>
  );
}

// Next Step Button standalone
export function NextStepButton({ projectId, className = '' }) {
  const navigate = useNavigate();
  const { currentWorkflow, loading, nextStage, canProceed, getCurrentStageIndex } = useWorkflow();

  if (!currentWorkflow || currentWorkflow.project_id !== projectId || !canProceed()) {
    return null;
  }

  const currentStageIndex = getCurrentStageIndex();

  const handleClick = async () => {
    const result = await nextStage();
    if (result) {
      const nextStageData = WORKFLOW_STAGES[currentStageIndex + 1];
      if (nextStageData?.tool) {
        navigate(`/creator${nextStageData.tool}?project=${projectId}`);
      }
    }
  };

  return (
    <Button
      onClick={handleClick}
      disabled={loading}
      className={`bg-gradient-to-r from-purple-600 to-pink-600 hover:from-purple-500 hover:to-pink-500 ${className}`}
    >
      {loading ? (
        <Loader2 className="w-4 h-4 mr-2 animate-spin" />
      ) : (
        <ArrowRight className="w-4 h-4 mr-2" />
      )}
      Next: {WORKFLOW_STAGES[currentStageIndex + 1]?.name}
    </Button>
  );
}

export default WorkflowBar;
