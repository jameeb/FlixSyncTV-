import { useState, useEffect, useCallback, useMemo } from 'react';
import { useAuth } from '@/App';
import { useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import StudioTopBar from './studio/StudioTopBar';
import AssetLibrary from './studio/AssetLibrary';
import ShotTimeline from './studio/ShotTimeline';
import CinemaPreview from './studio/CinemaPreview';
import ControlTabs from './studio/ControlTabs';
import ProjectsDrawer from './studio/ProjectsDrawer';
import RenderNodesModal from './studio/RenderNodesModal';
import { DEFAULT_SHOT, RESOLUTIONS } from './studio/constants';
import { creditsForSeconds } from '@/lib/credits';

const StudioWorkspace = () => {
  const { api, user } = useAuth();
  const navigate = useNavigate();

  // ── Project / scene ──
  const [projectId, setProjectId] = useState(null);
  const [projectName, setProjectName] = useState('My Cinema Project');
  const [sceneTitle, setSceneTitle] = useState('Opening Scene');
  const [sceneText, setSceneText] = useState(
    'A lone protagonist walks through a rain-soaked alley at dusk. Neon signs reflect off puddles. A shadow follows from the rooftops.'
  );

  // ── Cast (Asset Library) ──
  const [actors, setActors] = useState([]);
  const [actorsLoading, setActorsLoading] = useState(false);
  const [cast, setCast] = useState([]); // [{actor, role, locks:{face,body,clothing,features}}]

  // ── Shot timeline ──
  const [shots, setShots] = useState([]);
  const [selectedShotId, setSelectedShotId] = useState(null);
  const [breaking, setBreaking] = useState(false);

  // ── Preview ──
  const [previewMode, setPreviewMode] = useState('Frame');
  const [previewJob, setPreviewJob] = useState(null);
  const [rendering, setRendering] = useState(false);

  // ── Audio / FX / packshot (project-scope) ──
  const [audio, setAudio] = useState({
    native_sound: true, dialogue: true, music: true, ambience: true, effects: false,
  });
  const [activeFx, setActiveFx] = useState(new Set(['film-grain']));
  const [packshotZones, setPackshotZones] = useState(new Set());

  // ── Projects drawer ──
  const [showProjects, setShowProjects] = useState(false);
  const [projectsList, setProjectsList] = useState([]);
  const [projectsLoading, setProjectsLoading] = useState(false);
  const [showNodes, setShowNodes] = useState(false);
  const ownerId = user?.email || user?.id || 'anon';

  // Load actors
  useEffect(() => {
    (async () => {
      setActorsLoading(true);
      try {
        const r = await api.get('/cast/actors');
        setActors(r.data.actors || []);
      } catch (e) {
        console.error('Failed to load actors:', e);
      } finally {
        setActorsLoading(false);
      }
    })();
  }, [api]);

  const selectedShot = useMemo(
    () => shots.find((s) => s.shot_id === selectedShotId) || null,
    [shots, selectedShotId]
  );

  // ── Cast operations ──
  const addToCast = (actor) => {
    if (cast.some((c) => c.actor.id === actor.id)) return;
    setCast([...cast, {
      actor,
      role: actor.archetype?.[0] || 'lead',
      locks: { face: true, body: true, clothing: true, features: true },
    }]);
    toast.success(`Cast ${actor.name}`);
  };
  const removeFromCast = (actorId) => setCast(cast.filter((c) => c.actor.id !== actorId));
  const toggleLock = (actorId, key) =>
    setCast(cast.map((c) => c.actor.id === actorId
      ? { ...c, locks: { ...c.locks, [key]: !c.locks[key] } }
      : c
    ));

  // ── Shot operations ──
  const addShot = () => {
    const shot = { ...DEFAULT_SHOT(), shot_label: `Shot ${shots.length + 1}` };
    setShots([...shots, shot]);
    setSelectedShotId(shot.shot_id);
  };
  const removeShot = (id) => {
    const next = shots.filter((s) => s.shot_id !== id);
    setShots(next);
    if (selectedShotId === id) setSelectedShotId(next[0]?.shot_id || null);
  };
  const extendShot = (id) => {
    setShots(shots.map((s) => s.shot_id === id ? { ...s, duration_seconds: s.duration_seconds + 5 } : s));
    toast.success('Shot extended by 5s');
  };
  const patchShot = (patch) => {
    if (!selectedShotId) return;
    setShots(shots.map((s) => s.shot_id === selectedShotId ? { ...s, ...patch } : s));
  };

  // ── AI scene breakdown ──
  const breakdownScene = useCallback(async () => {
    if (!sceneText.trim()) {
      toast.error('Add scene text first');
      return;
    }
    setBreaking(true);
    try {
      const res = await api.post('/storyboard/breakdown', {
        scene_title: sceneTitle,
        scene_text: sceneText,
        resolution: '3840x2160',
        art_style: 'cinematic, photoreal, film grain',
      });
      const parseLens = (v) => {
        if (typeof v === 'number') return v;
        const m = String(v || '').match(/\d+/);
        return m ? parseInt(m[0], 10) : 35;
      };
      const next = (res.data.frames || []).map((f, i) => ({
        shot_id: f.shot_id || crypto.randomUUID(),
        shot_label: f.shot_label || `Shot ${i + 1}`,
        duration_seconds: 8,
        camera_body: 'digital-cinema',
        lens_mm: parseLens(f.lens_mm),
        movement: (f.movement || 'tracking').replace(/^\w/, (c) => c.toUpperCase()),
        character_id: cast[0]?.actor.id || null,
        emotion: f.emotion || 'neutral',
        resolution: '1080p',
        style: 'arri',
        image_url: f.image_url || null,
      }));
      setShots(next);
      setSelectedShotId(next[0]?.shot_id || null);
      toast.success(`Scene broken into ${next.length} shots`);
    } catch (err) {
      const raw = err.response?.data?.detail;
      const msg = Array.isArray(raw)
        ? raw.map((e) => e.msg || JSON.stringify(e)).join(', ')
        : (typeof raw === 'string' ? raw : 'Breakdown failed');
      toast.error(msg);
    } finally {
      setBreaking(false);
    }
  }, [api, sceneTitle, sceneText, cast]);

  // ── Render selected shot ──
  const renderPreview = useCallback(async (renderMode = 'standard') => {
    if (!selectedShot) {
      toast.error('Select a shot first');
      return;
    }
    setRendering(true);
    try {
      const char = cast.find((c) => c.actor.id === selectedShot.character_id);
      const fxList = Array.from(activeFx).join(', ') || 'none';
      const audioLayers = Object.entries(audio).filter(([, v]) => v).map(([k]) => k).join(', ');
      const composed =
        `${selectedShot.shot_label} of "${sceneTitle}": ${sceneText} | ` +
        `${selectedShot.camera_body} · ${selectedShot.lens_mm}mm · ${selectedShot.movement} · ${selectedShot.style} · ${selectedShot.emotion}` +
        (char ? ` | cast: ${char.actor.name}` : '') +
        ` | audio: ${audioLayers}` +
        ` | fx: ${fxList}`;
      // Director engine accepts: resolution in {720p, 1080p}, mode in {standard, fast}, duration 2..15
      const dirRes = selectedShot.resolution === '1080p' ? '1080p' : selectedShot.resolution === '720p' ? '720p' : '1080p';
      const dirDuration = Math.max(2, Math.min(15, selectedShot.duration_seconds));
      const res = await api.post('/director/generate', {
        prompt: composed,
        aspect_ratio: '16:9',
        resolution: dirRes,
        duration_seconds: dirDuration,
        mode: renderMode === 'fast' ? 'fast' : 'standard',
        references: [],
      });
      setPreviewJob(res.data);
      setPreviewMode('Final Preview');

      if (res.data.status === 'completed') {
        toast.success('Preview rendered');
        setRendering(false);
        return;
      }

      // Standard mode: poll until the routing pipeline finishes.
      toast.info('CreatorOne pipeline queued — routing 10 subsystems.');
      const jobId = res.data.job_id;
      const started = Date.now();
      const MAX_MS = 8 * 60 * 1000; // 8 min hard ceiling
      const POLL_MS = 2000;
      const poll = async () => {
        while (Date.now() - started < MAX_MS) {
          await new Promise((r) => setTimeout(r, POLL_MS));
          try {
            const j = await api.get(`/director/jobs/${jobId}`);
            setPreviewJob(j.data);
            if (j.data.status === 'completed') {
              toast.success(`Render complete · ${Math.round((Date.now() - started) / 1000)}s`);
              setRendering(false);
              return;
            }
            if (j.data.status === 'failed' || j.data.status === 'fallback') {
              const msg = j.data.status === 'fallback'
                ? 'Motion Engine node unavailable — placeholder MP4 shown.'
                : `Render failed: ${j.data.error || 'unknown'}`;
              (j.data.status === 'fallback' ? toast.warning : toast.error)(msg);
              setRendering(false);
              return;
            }
          } catch (pollErr) {
            console.error('Poll error', pollErr);
          }
        }
        toast.error('Render timed out. Try again or use Fast mode.');
        setRendering(false);
      };
      poll();
    } catch (err) {
      const raw = err.response?.data?.detail;
      const msg = Array.isArray(raw)
        ? raw.map((e) => e.msg || JSON.stringify(e)).join(', ')
        : (typeof raw === 'string' ? raw : 'Render failed');
      toast.error(msg);
      setRendering(false);
    }
  }, [api, selectedShot, cast, audio, activeFx, sceneTitle, sceneText]);

  // ── FX / packshot toggles ──
  const toggleFx = (id) => {
    const next = new Set(activeFx);
    if (next.has(id)) next.delete(id); else next.add(id);
    setActiveFx(next);
  };
  const togglePackshot = (id) => {
    const next = new Set(packshotZones);
    if (next.has(id)) next.delete(id); else next.add(id);
    setPackshotZones(next);
  };

  // ── Cost estimate ──
  const cost = useMemo(() => {
    if (!selectedShot) return { credits: 0, time_seconds: 0, shot_count: shots.length, total_duration: 0 };
    const resMul = RESOLUTIONS.find((r) => r.id === selectedShot.resolution)?.cost || 1;
    const time_seconds = Math.max(5, selectedShot.duration_seconds * 3 * resMul);
    const total_duration = shots.reduce((acc, s) => acc + s.duration_seconds, 0);
    // Final export cost: 1 credit per minute of final video, 2 decimals (previews stay free)
    const credits = creditsForSeconds(total_duration);
    return { credits, time_seconds, shot_count: shots.length, total_duration };
  }, [selectedShot, shots]);

  // ── Top bar actions ──
  const onScript = () => navigate('/creator/script-intel');
  const onBudget = () => toast.info(`Estimated render time: ~${cost.time_seconds}s per shot · total ${shots.length} shots · ${cost.total_duration}s duration — previews are FREE.`);

  const collectPayload = useCallback(() => ({
    owner_id: ownerId,
    project_name: projectName,
    scene_title: sceneTitle,
    scene_text: sceneText,
    cast,
    shots,
    audio,
    active_fx: Array.from(activeFx),
    packshot_zones: Array.from(packshotZones),
  }), [ownerId, projectName, sceneTitle, sceneText, cast, shots, audio, activeFx, packshotZones]);

  const onSave = useCallback(async () => {
    const payload = collectPayload();
    try {
      if (projectId) {
        const res = await api.put(`/studio/projects/${projectId}`, payload);
        setProjectId(res.data.project_id);
        toast.success('Project updated');
      } else {
        const res = await api.post('/studio/projects', payload);
        setProjectId(res.data.project_id);
        toast.success('Project saved to cloud');
      }
    } catch (err) {
      const raw = err.response?.data?.detail;
      const msg = Array.isArray(raw)
        ? raw.map((e) => e.msg || JSON.stringify(e)).join(', ')
        : (typeof raw === 'string' ? raw : 'Save failed');
      toast.error(msg);
    }
  }, [api, projectId, collectPayload]);

  const openProjects = useCallback(async () => {
    setShowProjects(true);
    setProjectsLoading(true);
    try {
      const res = await api.get(`/studio/projects?owner_id=${encodeURIComponent(ownerId)}`);
      setProjectsList(res.data.projects || []);
    } catch (err) {
      toast.error('Failed to load projects');
    } finally {
      setProjectsLoading(false);
    }
  }, [api, ownerId]);

  const loadProject = useCallback((p) => {
    setProjectId(p.project_id);
    setProjectName(p.project_name);
    setSceneTitle(p.scene_title || '');
    setSceneText(p.scene_text || '');
    setCast(p.cast || []);
    setShots(p.shots || []);
    setSelectedShotId(p.shots?.[0]?.shot_id || null);
    setAudio(p.audio || { native_sound: true, dialogue: true, music: true, ambience: true, effects: false });
    setActiveFx(new Set(p.active_fx || []));
    setPackshotZones(new Set(p.packshot_zones || []));
    setShowProjects(false);
    toast.success(`Loaded "${p.project_name}"`);
  }, []);

  const deleteProject = useCallback(async (pid) => {
    try {
      await api.delete(`/studio/projects/${pid}`);
      setProjectsList((prev) => prev.filter((p) => p.project_id !== pid));
      if (pid === projectId) setProjectId(null);
      toast.success('Project deleted');
    } catch (err) {
      toast.error('Delete failed');
    }
  }, [api, projectId]);

  const onExport = () => navigate('/creator/export');

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-slate-950 text-white">
      <StudioTopBar
        projectName={projectName}
        setProjectName={setProjectName}
        onDashboard={() => navigate('/creator/dashboard')}
        onScript={onScript}
        onBudget={onBudget}
        onGenerate={renderPreview}
        onSave={onSave}
        onLoad={openProjects}
        onNodes={() => setShowNodes(true)}
        onStatus={() => navigate('/creator/status')}
        onExport={onExport}
        isLive={rendering}
      />

      <main className="max-w-[1800px] mx-auto px-4 py-4 space-y-4">
        {/* 3-pane working area */}
        <div className="grid grid-cols-1 lg:grid-cols-[300px_minmax(0,1fr)_380px] gap-4" data-testid="studio-three-pane">
          <AssetLibrary
            actors={actors}
            loading={actorsLoading}
            cast={cast}
            onAddToCast={addToCast}
            onRemoveFromCast={removeFromCast}
            onToggleLock={toggleLock}
          />

          <ShotTimeline
            sceneTitle={sceneTitle}
            setSceneTitle={setSceneTitle}
            sceneText={sceneText}
            setSceneText={setSceneText}
            shots={shots}
            selectedShotId={selectedShotId}
            onSelectShot={setSelectedShotId}
            onBreakdown={breakdownScene}
            onAddShot={addShot}
            onRemoveShot={removeShot}
            onExtendShot={extendShot}
            breaking={breaking}
            cast={cast}
          />

          <CinemaPreview
            mode={previewMode}
            setMode={setPreviewMode}
            selectedShot={selectedShot}
            previewJob={previewJob}
            rendering={rendering}
            onRender={() => renderPreview('standard')}
            onRenderFast={() => renderPreview('fast')}
            cost={cost}
          />
        </div>

        {/* Bottom: 5-tab control */}
        <ControlTabs
          shot={selectedShot}
          onPatchShot={patchShot}
          audio={audio}
          onPatchAudio={(patch) => setAudio({ ...audio, ...patch })}
          activeFx={activeFx}
          onToggleFx={toggleFx}
          packshotZones={packshotZones}
          onTogglePackshot={togglePackshot}
          onExport={onExport}
        />
      </main>

      <ProjectsDrawer
        open={showProjects}
        onOpenChange={setShowProjects}
        projects={projectsList}
        loading={projectsLoading}
        onLoad={loadProject}
        onDelete={deleteProject}
      />

      <RenderNodesModal open={showNodes} onOpenChange={setShowNodes} api={api} />
    </div>
  );
};

export default StudioWorkspace;
