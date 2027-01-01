"""Audio editing on the server (ffmpeg): trim, fade, gain, normalise, speed, join with crossfades, remix stems.
Every edit writes a new file; the original is never changed."""
import subprocess

OPS = {"trim": lambda s, e: "atrim=start=%g:end=%g,asetpts=PTS-STARTPTS" % (s, e), "fade_in": lambda d: "afade=t=in:d=%g" % d,
       "gain_db": lambda g: "volume=%gdB" % g, "normalize": lambda lufs=-14: "loudnorm=I=%g:TP=-1.5" % lufs, "speed": lambda r: "atempo=%g" % r,
       "reverb": lambda wet=.3: "aecho=0.8:%g:60|120:0.4|0.25" % (0.5 + wet)}


def edit(src, out, steps):
    """steps: [["trim", 2, 12], ["fade_in", 1], ["fade_out", 2], ["gain_db", -3], ["normalize"], ["speed", 1.1], ["reverb", .3]]"""
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src]).decode().strip()); f = []
    for st in steps:
        op, args = st[0], st[1:]
        if op == "trim": dur = min(dur, args[1]) - args[0]
        if op == "speed": dur /= args[0]
        if op == "fade_out": f.append("afade=t=out:st=%g:d=%g" % (max(0, dur - args[0]), args[0])); continue
        if op not in OPS: raise ValueError("unknown edit %s (have: %s, fade_out)" % (op, ", ".join(OPS)))
        f.append(OPS[op](*args))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src] + (["-af", ",".join(f)] if f else []) + [out], check=True); return out


def remix(stems, out, gains):
    """stems {name: path}, gains {name: dB or None to mute} -> one mix (e.g. the instrumental: vocals muted)."""
    use = [(n, p) for n, p in stems.items() if gains.get(n, 0) is not None]
    if not use: raise ValueError("every stem is muted")
    args = sum([["-i", p] for _, p in use], []); flt = ";".join("[%d]volume=%gdB[s%d]" % (i, gains.get(n, 0) or 0, i) for i, (n, _) in enumerate(use))
    flt += ";" + "".join("[s%d]" % i for i in range(len(use))) + "amix=inputs=%d:normalize=0[o]" % len(use)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + args + ["-filter_complex", flt, "-map", "[o]", out], check=True); return out
