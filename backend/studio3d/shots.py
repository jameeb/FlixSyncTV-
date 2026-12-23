"""What the tiger can do, and for how many frames (24 a second)."""
SHOTS = dict(wait=168, face=84, stalk=180, coil=54, run=132, front=102)
# The 30 second scene: every act in a row, 720 frames. Ask for it as act "scene"; "start" picks where a slice begins, so many computers can share one film.
SEQ = ("wait", "face", "stalk", "coil", "run", "front")
SCENE = sum(SHOTS[k] for k in SEQ)
def frames_of(act, start=0, n=None):
    """-> [(shot, frame)] in film order"""
    L = [(k, f) for k in SEQ for f in range(SHOTS[k])] if act == "scene" else [(act, f) for f in range(SHOTS[act])]
    return L[start:start + (len(L) if n is None else n)]
