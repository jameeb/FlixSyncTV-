"""Request and reply between VISTA and the CreatorOne Video Generation Model (version 1)."""
import os
from dataclasses import asdict, dataclass, field

VERSION = 1
TASKS = ("text_to_video", "image_to_video", "video_to_video")
REF_KINDS = ("character", "environment", "object", "motion", "camera", "lighting", "style", "audio", "dialogue")


class ContractError(ValueError):
    pass


@dataclass
class Request:
    output: str                                   # where the .mp4 goes
    task: str = "image_to_video"
    prompt: str = ""                              # scene description
    seconds: float = 4.0                          # video_to_video: 0 = the whole guide (the 3D scene's timeline sets the length)
    start_image: str = ""                         # image_to_video: the first frame
    guide_video: str = ""                         # video_to_video: motion and structure to follow frame by frame (e.g. a 3D Studio render)
    guide_strength: float = 0.5                   # how hard the guide pulls (0 = ignore, 1 = strongest)
    guide_start: float = 0.0                      # seconds into the guide video to start from
    guide_hold: float = 0.0                       # share of the guide's pull kept to the END of every denoising step (0 = fades out, the old C1/C6 behaviour; higher = less drift and melting)
    guide_pool: int = 2                           # 2 = the guide steers broad shapes only; 1 = finer shapes too
    references: list = field(default_factory=list)   # [{"kind": one of REF_KINDS, "path": ..., "name": ...}]
    camera: str = ""                              # camera instruction, words
    motion: str = ""                              # motion requirement, words
    dialogue: str = ""                            # lines, words
    audio: list = field(default_factory=list)       # [{"path", "start": s, "gain_db": 0, "kind": "music|dialogue|ambience|sfx"}]: mixed into the video
    seed: int = 0
    steps: int = 20
    out_width: int = 0                            # 0 = the model's own size
    out_height: int = 0
    version: int = VERSION

    def check(self):
        if self.version != VERSION: raise ContractError("contract version %s, this side speaks %s" % (self.version, VERSION))
        if self.task not in TASKS: raise ContractError("task must be one of %s" % ", ".join(TASKS))
        if self.task == "video_to_video" and float(self.seconds) == 0: pass          # 0 = as long as the 3D guide: the scene's own timeline sets the length
        elif not (0 < float(self.seconds) <= 7200): raise ContractError("seconds must be above 0 and at most 7200 (or 0 with a guide video: the guide's length)")
        if not (0 <= float(self.guide_strength) <= 1): raise ContractError("guide_strength must be 0..1")
        if not (0 <= float(self.guide_hold) <= 1): raise ContractError("guide_hold must be 0..1")
        if int(self.guide_pool) not in (1, 2, 4): raise ContractError("guide_pool must be 1, 2 or 4")
        if not (1 <= int(self.steps) <= 200): raise ContractError("steps must be 1..200")
        if self.task == "image_to_video" and not os.path.isfile(self.start_image): raise ContractError("image_to_video needs start_image that exists")
        if self.task == "video_to_video" and not os.path.isfile(self.guide_video): raise ContractError("video_to_video needs guide_video that exists")
        for r in self.references:
            if r.get("kind") not in REF_KINDS: raise ContractError("reference kind must be one of %s" % ", ".join(REF_KINDS))
            if r.get("path") and not os.path.isfile(r["path"]): raise ContractError("reference %s does not exist" % r["path"])
        for a in self.audio:
            if not os.path.isfile(a.get("path", "")): raise ContractError("audio %s does not exist" % a.get("path"))
        if not self.output.endswith(".mp4"): raise ContractError("output must be an .mp4 path")
        return self

    def to_dict(self): return asdict(self)

    @classmethod
    def from_dict(cls, d):
        known = set(cls.__dataclass_fields__); extra = set(d) - known
        if extra: raise ContractError("unknown request fields: %s" % ", ".join(sorted(extra)))
        return cls(**d).check()


REPLY_FIELDS = {"status", "video", "frames", "fps", "seconds", "width", "height", "native_width", "native_height",
                "frame_times", "timings", "model", "used", "ignored", "error", "version"}


def check_reply(r):
    if set(r) - REPLY_FIELDS: raise ContractError("unknown reply fields: %s" % ", ".join(sorted(set(r) - REPLY_FIELDS)))
    if r.get("status") not in ("ok", "error"): raise ContractError("reply status must be ok or error")
    if r["status"] == "error":
        if not r.get("error"): raise ContractError("an error reply must say what went wrong")
        return r
    for k in ("video", "frames", "fps", "seconds", "width", "height", "frame_times", "timings", "model", "used", "ignored"):
        if k not in r: raise ContractError("ok reply is missing %s" % k)
    if not os.path.isfile(r["video"]): raise ContractError("reply video %s does not exist" % r["video"])
    if len(r["frame_times"]) != r["frames"]: raise ContractError("frame_times must have one time per frame")
    return r
