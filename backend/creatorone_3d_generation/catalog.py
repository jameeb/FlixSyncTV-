"""What CreatorOne's 3D generation can use, and why.

LOCAL adapters run inside the one CreatorOne 3D Runtime on this machine (runtime/adapters/).
EXTERNAL lists every outside project that was looked at, with its licence as read from the
project itself, what it would need, and the decision taken under the rule "no commercial
licence -> CreatorOne builds its own". An external engine can only be used through an optional
remote CreatorOne 3D Runtime (CREATORONE_3D_RUNTIME_URL) that reports it ready; it is never
reported ready because its repository is known.

Licences were read from each repository's own licence file on 2026-12-28. Model weights often
carry a different licence from the code; where a project downloads other models, each of those
must be checked before commercial use.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

# decision values
OPTIONAL_REMOTE = "optional_remote_engine"     # allowed licence; heavy/GPU; only via a remote runtime
BUILT_OWN = "built_own_instead"                # licence does not allow commercial use (or none): own code covers it
REFERENCE_ONLY = "reference_only"              # useful ideas; nothing taken
NOT_3D = "not_a_3d_engine"                     # tooling, not a generation engine


@dataclass(frozen=True)
class External:
    id: str
    repo: str
    code_license: str
    decision: str
    capability: str
    hardware: str
    covered_by: str
    note: str


EXTERNAL: tuple[External, ...] = (
    External("assetfurnace", "https://github.com/Bingeljell/image-to-3dlab", "Apache-2.0", OPTIONAL_REMOTE,
             "sentence/picture -> rigged, animated character and props", "Apple Silicon or NVIDIA/AMD GPU",
             "object_from_picture (props)", "Its engines download third-party models with their own licences; each must be checked. Client kept in assetfurnace.py."),
    External("hunyuan3d", "https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1", "Tencent Hunyuan 3D 2.1 Community License", BUILT_OWN,
             "picture -> mesh with PBR textures", "NVIDIA GPU",
             "object_from_picture", "Licence excludes the EU, UK and South Korea and sets its own use conditions; not a plain commercial licence. Client kept in hunyuan3d.py, off unless a lawyer clears it."),
    External("voyager", "https://github.com/Tencent-Hunyuan/HunyuanWorld-Voyager", "Tencent HunyuanWorld-Voyager Community License", BUILT_OWN,
             "picture -> explorable world (RGB-D video along a camera path)", "large NVIDIA GPU",
             "depth_world + scene_from_video", "Same licence family as Hunyuan3D (territory exclusions)."),
    External("make_it_3d", "https://github.com/junshutang/Make-It-3D", "none found", BUILT_OWN,
             "single picture -> textured 3D object", "NVIDIA GPU (CUDA-only stack)",
             "object_from_picture", "No licence file: no right to use the code."),
    External("worldgen", "https://github.com/ZiYang-xie/WorldGen", "Apache-2.0", OPTIONAL_REMOTE,
             "text/picture -> 360-degree scene", "NVIDIA GPU",
             "depth_world (one view, CPU)", "Code is Apache-2.0 but it downloads diffusion/panorama models whose licences differ (some non-commercial)."),
    External("threestudio", "https://github.com/threestudio-project/threestudio", "Apache-2.0", OPTIONAL_REMOTE,
             "text/picture -> 3D by score distillation", "NVIDIA GPU, long runs",
             "object_from_picture", "Methods rely on diffusion weights with their own licences."),
    External("img2threejs", "https://github.com/img2threejs/img2threejs", "Apache-2.0", REFERENCE_ONLY,
             "photo -> editable procedural Three.js model (agent-written code)", "CPU",
             "-", "Its main path is an AI agent writing Three.js code; its fast path calls paid outside services (Hyper3D, Tripo). Candidate for a later procedural mode."),
    External("fastscene", "https://github.com/Mr-Ma-yikun/FastScene", "none found", BUILT_OWN,
             "text -> panoramic 3D scene", "NVIDIA GPU", "depth_world", "No licence file."),
    External("creator_generalist", "https://github.com/codepawl/creator-generalist", "MIT", NOT_3D,
             "agent skill pack for 2D/3D content", "-", "-", "Prompting skills for coding agents, not an engine."),
    External("fast3r", "https://github.com/facebookresearch/fast3r", "FAIR Noncommercial Research License", BUILT_OWN,
             "many pictures -> 3D points and cameras in one pass", "NVIDIA GPU",
             "scene_from_video", "Non-commercial."),
    External("map_anything", "https://github.com/facebookresearch/map-anything", "Apache-2.0 (code)", OPTIONAL_REMOTE,
             "pictures -> metric 3D geometry and cameras", "GPU recommended",
             "scene_from_video", "Code Apache-2.0; check the licence of the specific checkpoint used (some are non-commercial)."),
    External("openmvs", "https://github.com/cdcseacave/openMVS", "AGPL-3.0", BUILT_OWN,
             "dense reconstruction, mesh refinement, texturing", "CPU", "geometry.py (mesh cleanup, points->mesh)",
             "AGPL would oblige publishing the source of the whole served service; ideas only."),
    External("multiview_calib", "https://github.com/cvlab-epfl/multiview_calib", "none found", BUILT_OWN,
             "multi-camera calibration", "CPU", "scene_from_video (lens search)", "No licence file."),
    External("pointcloud_to_mesh", "https://github.com/J2on/PointCloudToMesh_Open3D", "none found", BUILT_OWN,
             "point cloud -> mesh with Open3D", "CPU", "geometry.points_to_mesh", "No licence file."),
    External("3d_from_video", "https://github.com/razekmh/3D-from-video", "none found", BUILT_OWN,
             "video -> keyframes -> reconstruction", "CPU", "scene_from_video", "No licence file."),
    External("rasterlab", "https://github.com/Benditebacteriophagous32/Rasterlab", "AGPL-3.0", BUILT_OWN,
             "raster image tools", "CPU", "-", "AGPL."),
    External("deepvision_frames", "https://github.com/ShadyNikooei/DeepVision-Frame-Reconstruction-System", "CC BY-NC-ND 4.0", BUILT_OWN,
             "frame reconstruction / interpolation", "-", "-", "Non-commercial, no derivatives."),
    External("dx_toolkit", "https://github.com/dreamingechoes/dx-toolkit", "MIT", NOT_3D,
             "developer-experience agents and templates", "-", "-", "Not graphics tooling (no relation to Microsoft DirectX)."),
    External("texturize", "https://github.com/texturedesign/texturize", "AGPL-3.0", BUILT_OWN,
             "texture synthesis", "CPU/GPU", "-", "AGPL."),
    External("materials_dataset", "https://github.com/texturedesign/materials-dataset", "AGPL-3.0", BUILT_OWN,
             "material texture dataset", "-", "-", "AGPL data; not used."),
    External("flashworld", "https://arxiv.org/abs/2510.13678", "paper (no code licence stated on the abstract page)", REFERENCE_ONLY,
             "picture/text -> 3D Gaussian-splat scene in ~9 s", "data-centre GPU (built on a 5B video model)",
             "-", "Far beyond a CPU budget; a direction for a future GPU worker."),
)


def external() -> list[dict]:
    return [asdict(e) for e in EXTERNAL]


def catalog(runtime=None) -> dict:
    """Local adapters with live readiness, plus every external engine with its decision."""
    if runtime is None:
        from .runtime import get_runtime
        runtime = get_runtime()
    return {"local": runtime.capabilities(), "external": external()}
