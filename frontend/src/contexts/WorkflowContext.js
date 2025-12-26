import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import { toast } from 'sonner';

const API = process.env.REACT_APP_BACKEND_URL;

const WorkflowContext = createContext(null);

export const WORKFLOW_STAGES = [
  { id: 'concept', name: 'Content Creation', icon: 'Film', tool: '/creator' },
  { id: 'character_design', name: 'Character Design', icon: 'Users', tool: '/picture-me' },
  { id: 'storyboard', name: 'Video Generation', icon: 'Video', tool: '/video-gen' },
  { id: 'editing', name: 'Editing', icon: 'Scissors', tool: '/easyedit' },
  { id: 'preview', name: 'Preview', icon: 'Eye', tool: '/preview' },
  { id: 'review', name: 'Content Review', icon: 'CheckCircle', tool: '/review' },
  { id: 'published', name: 'Published', icon: 'Globe', tool: '/published' }
];

export function WorkflowProvider({ children }) {
  const [currentWorkflow, setCurrentWorkflow] = useState(null);
  const [loading, setLoading] = useState(false);
  const [assets, setAssets] = useState({ characters: [], scenes: [], videos: [], storyboards: [] });

  // Load workflow for a project
  const loadWorkflow = useCallback(async (projectId) => {
    if (!projectId) return null;
    
    setLoading(true);
    try {
      const res = await axios.get(`${API}/api/workflow/project/${projectId}`);
      setCurrentWorkflow(res.data);
      return res.data;
    } catch (err) {
      if (err.response?.status !== 404) {
        console.error('Error loading workflow:', err);
      }
      setCurrentWorkflow(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  // Create a new workflow
  const createWorkflow = useCallback(async (projectId, workflowType, title) => {
    setLoading(true);
    try {
      const res = await axios.post(`${API}/api/workflow/create`, {
        project_id: projectId,
        workflow_type: workflowType,
        title: title
      });
      setCurrentWorkflow(res.data);
      toast.success('Workflow created!');
      return res.data;
    } catch (err) {
      console.error('Error creating workflow:', err);
      toast.error(err.response?.data?.detail || 'Failed to create workflow');
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  // Move to next stage
  const nextStage = useCallback(async (notes = '') => {
    if (!currentWorkflow) return null;
    
    setLoading(true);
    try {
      const res = await axios.post(`${API}/api/workflow/${currentWorkflow.id}/next-stage`, {
        stage_notes: notes
      });
      setCurrentWorkflow(res.data);
      toast.success(`Moved to ${res.data.current_stage.replace('_', ' ')}`);
      return res.data;
    } catch (err) {
      console.error('Error moving to next stage:', err);
      toast.error(err.response?.data?.detail || 'Failed to move to next stage');
      return null;
    } finally {
      setLoading(false);
    }
  }, [currentWorkflow]);

  // Skip to specific stage
  const goToStage = useCallback(async (stage) => {
    if (!currentWorkflow) return null;
    
    setLoading(true);
    try {
      const res = await axios.post(`${API}/api/workflow/${currentWorkflow.id}/go-to-stage/${stage}`);
      setCurrentWorkflow(res.data);
      toast.success(`Skipped to ${stage.replace('_', ' ')}`);
      return res.data;
    } catch (err) {
      console.error('Error skipping to stage:', err);
      toast.error(err.response?.data?.detail || 'Failed to skip to stage');
      return null;
    } finally {
      setLoading(false);
    }
  }, [currentWorkflow]);

  // Add asset to workflow
  const addAsset = useCallback(async (assetType, name, url, data = {}) => {
    if (!currentWorkflow) return null;
    
    try {
      const res = await axios.post(`${API}/api/workflow/${currentWorkflow.id}/add-asset`, {
        asset_type: assetType,
        name: name,
        url: url,
        data: data,
        stage: currentWorkflow.current_stage
      });
      
      // Refresh assets
      await loadAssets();
      return res.data;
    } catch (err) {
      console.error('Error adding asset:', err);
      return null;
    }
  }, [currentWorkflow]);

  // Load all assets
  const loadAssets = useCallback(async () => {
    if (!currentWorkflow) return;
    
    try {
      const res = await axios.get(`${API}/api/workflow/${currentWorkflow.id}/all-assets`);
      setAssets({
        characters: res.data.characters || [],
        scenes: res.data.scenes || [],
        videos: res.data.videos || [],
        storyboards: res.data.storyboards || [],
        all: res.data.all_assets || []
      });
    } catch (err) {
      console.error('Error loading assets:', err);
    }
  }, [currentWorkflow]);

  // Submit for review
  const submitForReview = useCallback(async () => {
    if (!currentWorkflow) return null;
    
    setLoading(true);
    try {
      const res = await axios.post(`${API}/api/workflow/${currentWorkflow.id}/submit-for-review`, {
        policy_accepted: true
      });
      setCurrentWorkflow(res.data);
      toast.success('Submitted for content review!');
      return res.data;
    } catch (err) {
      console.error('Error submitting for review:', err);
      toast.error(err.response?.data?.detail || 'Failed to submit for review');
      return null;
    } finally {
      setLoading(false);
    }
  }, [currentWorkflow]);

  // Load assets when workflow changes
  useEffect(() => {
    if (currentWorkflow) {
      loadAssets();
    }
  }, [currentWorkflow, loadAssets]);

  // Get current stage index
  const getCurrentStageIndex = useCallback(() => {
    if (!currentWorkflow) return 0;
    return WORKFLOW_STAGES.findIndex(s => s.id === currentWorkflow.current_stage);
  }, [currentWorkflow]);

  // Check if can proceed to next stage
  const canProceed = useCallback(() => {
    if (!currentWorkflow) return false;
    const stageIdx = getCurrentStageIndex();
    return stageIdx < WORKFLOW_STAGES.length - 1;
  }, [currentWorkflow, getCurrentStageIndex]);

  const value = {
    currentWorkflow,
    loading,
    assets,
    loadWorkflow,
    createWorkflow,
    nextStage,
    goToStage,
    addAsset,
    loadAssets,
    submitForReview,
    getCurrentStageIndex,
    canProceed,
    stages: WORKFLOW_STAGES
  };

  return (
    <WorkflowContext.Provider value={value}>
      {children}
    </WorkflowContext.Provider>
  );
}

export function useWorkflow() {
  const context = useContext(WorkflowContext);
  if (!context) {
    throw new Error('useWorkflow must be used within a WorkflowProvider');
  }
  return context;
}

export default WorkflowContext;
