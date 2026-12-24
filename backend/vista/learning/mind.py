"""VISTA's one learned brain.

One network looks at a clip in three ways at once - what is in the picture (CLIP), what 23 plain measurements say, and how ten of them run from frame to frame - and turns them into ONE understanding, 128 numbers.
Everything VISTA has learned is read from that same understanding:
  seeing     what kind of footage it is, its genre, how much is going on
  judging    which of six known mistakes is in it, and whether a video model made it
  directing  how a real film would shoot this: camera speed, movement, light, colour, shot length. It learns this by being shown only the picture and having to predict the rest, so the same brain that judges a clip can plan one from words
All of it is trained together, from real clips and made ones, and tested on films that were kept out. It is not the video model and never touches its weights. It is a small network, and it understands only what is listed here.
"""
import io
import json
import time

import numpy as np
import torch
from torch import nn
from torch.nn import functional as T

from .corpus import FAULTS
from .measures import FPS, KEYS, NAMES, W
from .numbers import _x, auc, norms, outside

PACES = ("still", "medium", "action")
CRAFT = ("camera.speed", "motion.local", "camera.shake", "light.level", "light.contrast", "light.warmth", "light.colour", "light.palette", "detail.sharp")
N = 32                                                                          # moments of the running signal kept


class Net(nn.Module):
    def __init__(self, kinds, genres, d=128):
        super().__init__(); self.sig = nn.Sequential(nn.Conv1d(20, 48, 5, padding=2), nn.GELU(), nn.Conv1d(48, 64, 3, padding=1), nn.GELU()); self.a = nn.Linear(192, d); self.b = nn.Sequential(nn.Linear(len(KEYS), 96), nn.GELU(), nn.Linear(96, d)); self.c = nn.Linear(1024, d)
        self.no = nn.Parameter(torch.zeros(3, d)); self.trunk = nn.Sequential(nn.LayerNorm(d), nn.Linear(d, 2 * d), nn.GELU(), nn.Dropout(.25), nn.Linear(2 * d, d)); self.out = nn.LayerNorm(d)
        self.heads = nn.ModuleDict(dict(faults=nn.Linear(d, len(FAULTS)), made=nn.Linear(d, 1), pace=nn.Linear(d, 3), kind=nn.Linear(d, len(kinds)), genre=nn.Linear(d, len(genres)), craft=nn.Linear(d, len(CRAFT) + 1)))

    def understand(self, sig, num, see, have):
        """have: (n, 3) which of the three ways of looking are present"""
        h = self.sig(sig); a = self.a(torch.cat([h.mean(2), h.amax(2), h.std(2)], 1)); x = torch.stack([a, self.b(num), self.c(see)], 1); x = x * have[..., None] + self.no * (1 - have[..., None]); x = x.sum(1); return self.out(x + self.trunk(x))

    def forward(self, *a): z = self.understand(*a); return z, {k: h(z) for k, h in self.heads.items()}


def _signal(s):
    """A clip of any length to 32 moments, with its frame-to-frame jumps beside it (a jump is lost if it is only averaged)."""
    if s is None or s.shape[1] < 3: return np.zeros((20, N), np.float32)
    d = np.abs(np.diff(s, axis=1, prepend=s[:, :1])); i = np.linspace(0, s.shape[1] - 1, N); j = np.clip(np.round(i).astype(int), 0, s.shape[1] - 1); return np.concatenate([s[:, j], d[:, j]], 0).astype(np.float32)


def _see(e): return np.zeros(1024, np.float32) if e is None else np.concatenate([e.mean(0), (e[-1] - e[0]) * 2]).astype(np.float32) * 8


class Mind:
    def __init__(self, store): self.s, self._m = store, None

    # ------------------------------------------------------------ learning
    def _data(self, C):
        sp = [c["engine"].split(":") if c["engine"].startswith("spoil:") else None for c in C]; f = np.array([[float(q is not None and q[1] == k) for k in FAULTS] for q in sp], np.float32); strong = np.array([float(q[2]) if q else 0. for q in sp])
        real = np.array([c["role"] in ("reference", "approved") for c in C]); model = np.array([c["role"] != "reference" and q is None and bool(c["engine"]) for c, q in zip(C, sp)]); fact = lambda k, L: np.array([L.index(c["facts"][k]) if c["facts"].get(k) in L else -1 for c in C])
        return dict(sig=np.stack([_signal(c["signal"]) for c in C]), num=_x([c["measures"] for c in C]).astype(np.float32), see=np.stack([_see(c["sight"]) for c in C]), have=np.array([[c["signal"] is not None, True, c["sight"] is not None] for c in C], np.float32), faults=f, strong=strong, real=real, model=model, spoiled=np.array([q is not None for q in sp]), pace=fact("pace", list(PACES)), genre=fact("genre", self.genres), kind=np.array([self.kinds.index(c["kind"]) if c["kind"] in self.kinds else -1 for c in C]), shot=np.log(np.array([c["facts"].get("shot", 0) or 0 for c in C]) + 1e-9), film=np.array([c["film"] for c in C]), role=np.array([c["role"] for c in C]))

    def _fit(self, D, seed=0, epochs=60, say=None):
        torch.manual_seed(seed); rng = np.random.RandomState(seed); torch.set_num_threads(2); net = Net(self.kinds, self.genres); t = lambda a: torch.from_numpy(np.asarray(a, np.float32)); r = D["real"]; mu, sd = D["num"][r].mean(0), D["num"][r].std(0) + 1e-3; smu = D["sig"][r].mean((0, 2), keepdims=True)[0]; ssd = D["sig"][r].std((0, 2), keepdims=True)[0] + 1e-3; num, sig, see = t(((D["num"] - mu) / sd).clip(-6, 6)), t(((D["sig"] - smu) / ssd).clip(-6, 6)), t(D["see"])
        ci = [KEYS.index(k) for k in CRAFT]; sh = D["shot"]; ok = sh > -5; m0, s0 = (sh[ok & r].mean(), sh[ok & r].std() + 1e-3) if (ok & r).any() else (0., 1.); craft = torch.cat([num[:, ci], t(((sh - m0) / s0).clip(-4, 4))[:, None]], 1); hasshot = t(ok & r)
        n = len(num); faulty = D["faults"].any(1); use = t(r | D["spoiled"]); wpos = lambda y, m: float(np.clip(((~y) & m).sum() / max((y & m).sum(), 1), 1, 12)); pw = t([wpos(D["faults"][:, k] > 0, r | D["spoiled"]) for k in range(len(FAULTS))]) ** .7; mw = t([wpos(D["model"], r | D["model"])]) ** .7; mild = t(1 - (faulty & (D["strong"] < .25)))
        cw = lambda y, k: t((1 / np.maximum(np.bincount(y[(y >= 0) & r], minlength=k), 1)) ** .5 * 10); W_ = {k: cw(D[k], c) for k, c in (("pace", 3), ("kind", len(self.kinds)), ("genre", len(self.genres)))}; Y = {k: torch.from_numpy(np.where(r, D[k], -1)).long() for k in W_}
        opt = torch.optim.AdamW(net.parameters(), 2e-3, weight_decay=.05); B = 128; steps = epochs * (n // B + 1); sched = torch.optim.lr_scheduler.OneCycleLR(opt, 3e-3, steps, pct_start=.15); net.train(); H = t(D["have"])
        for e in range(epochs):
            P = rng.permutation(n); tot = 0.
            for a in range(0, n, B):
                i = torch.from_numpy(P[a:a + B]); 
                if len(i) < 8: sched.step(); continue
                have = H[i].clone(); u = torch.rand(len(i)); blind = u < .35; have[blind, 0] = 0; have[blind, 1] = 0; have[(u > .92), 2] = 0; have[blind, 2] = H[i][blind, 2]; full = t(~blind); z, o = net(sig[i] + .05 * torch.randn_like(sig[i]), num[i] + .05 * torch.randn_like(num[i]), see[i] + .10 * torch.randn_like(see[i]), have); q = use[i] * full * mild[i]
                L = (T.binary_cross_entropy_with_logits(o["faults"], t(D["faults"])[i], pos_weight=pw, reduction="none").mean(1) * q).sum() / q.sum().clamp(1) * 2; g = t(r | D["model"])[i] * full; L = L + (T.binary_cross_entropy_with_logits(o["made"][:, 0], t(D["model"])[i], pos_weight=mw, reduction="none") * g).sum() / g.sum().clamp(1)
                for k, w in (("pace", 1.), ("kind", .5), ("genre", .5)):
                    if (Y[k][i] >= 0).any(): L = L + w * T.cross_entropy(o[k], Y[k][i], weight=W_[k], ignore_index=-1, label_smoothing=.05)
                b = blind.float() * t(r)[i] * H[i][:, 2]; d = T.smooth_l1_loss(o["craft"], craft[i], reduction="none"); L = L + ((d[:, :-1].mean(1) * b).sum() + (d[:, -1] * b * hasshot[i]).sum() * .3) / b.sum().clamp(1) * 2
                opt.zero_grad(); L.backward(); nn.utils.clip_grad_norm_(net.parameters(), 1.); opt.step(); sched.step(); tot += float(L)
            if say and e % 10 == 9: say(f"round {e + 1} of {epochs}: {tot / (n // B + 1):.3f}")
        net.eval(); return dict(net=net, mu=mu, sd=sd, smu=smu, ssd=ssd, m0=float(m0), s0=float(s0))

    def _look(self, m, D, only_sight=False):
        t = lambda a: torch.from_numpy(np.asarray(a, np.float32)); h = D["have"].copy()
        if only_sight: h[:, :2] = 0
        with torch.no_grad(): z, o = m["net"](t(((D["sig"] - m["smu"]) / m["ssd"]).clip(-6, 6)), t(((D["num"] - m["mu"]) / m["sd"]).clip(-6, 6)), t(D["see"]), t(h))
        return z.numpy(), {k: v.numpy() for k, v in o.items()}

    @staticmethod
    def _part(D, i): return {k: v[i] for k, v in D.items()}

    def learn(self, say=None, epochs=60, engine="v5a"):
        """Train the one brain on everything there is, test every skill on films it never saw, and keep it only if every skill holds and none got worse."""
        A = [c for c in self.s.clips() if c["signal"] is not None and c["measures"]["cut.rate"] < 1.2 and (c["split"] in ("learn", "test")) and (c["role"] != "generated" or c["engine"].startswith("spoil:") or c["engine"] == engine)]; R = [c for c in A if c["role"] == "reference" and c["split"] == "learn"]
        if len(R) < 100: raise ValueError(f"not enough real footage to learn from: {len(R)} clips")
        self.kinds = sorted({c["kind"] for c in R if c["kind"]}); self.genres = sorted({c["facts"]["genre"] for c in R if c["facts"].get("genre")}); D = self._data(A); split = np.array([c["split"] for c in A]); shared = sorted(set(D["film"][D["model"]])); t0 = time.time()
        # films that have both a real and a made version take turns: each is judged only by a brain that saw neither
        inshared = np.isin(D["film"], shared); learnable = (split == "learn") | (inshared & (D["model"] | (D["real"] & (split == "test")))); made = np.full(len(A), np.nan); turns = [shared[k::3] for k in range(3)] if len(shared) >= 4 else []
        for k, hold in enumerate(turns):
            out = np.isin(D["film"], hold); m = self._fit(self._part(D, learnable & ~out), k, max(20, epochs // 2)); made[out] = self._look(m, self._part(D, out))[1]["made"][:, 0]
            if say: say(f"made-or-real, turn {k + 1} of 3 done")
        # the brain that is kept, and the films it is examined on
        tr = learnable; te = (split == "test") & ~inshared; m = self._fit(self._part(D, tr), 0, epochs, say); E = self._part(D, te); z, o = self._look(m, E); _, os_ = self._look(m, E, True); r = E["real"]; res = {}; lims = {}
        # the point where 1 real clip in 20 is wrongly blamed is set on learning films held out in turn, never on the examination
        L = self._part(D, (split == "learn") & (D["real"] | D["spoiled"])); fl = sorted(set(L["film"])); keep = np.isin(L["film"], fl[::5]); half = self._fit(self._part(L, ~keep), 7, epochs); ho = self._look(half, self._part(L, keep))[1]["faults"]; hy = L["faults"][keep] > 0
        for j, f in enumerate(FAULTS): lims[f] = float(np.quantile(ho[~hy[:, j], j], .95))
        bf = {}
        for j, f in enumerate(FAULTS):
            y = E["faults"][:, j] > 0; st = y & (E["strong"] >= .5); s = o["faults"][:, j]; bf[f] = dict(auc=round(auc(s, y), 3), found_when_strong=round(float((s[st] > lims[f]).mean()), 3) if st.any() else None, false_alarms=round(float((s[r] > lims[f]).mean()), 3), n=int(y.sum()))
        res["mistakes"] = dict(mean_auc=round(float(np.mean([b["auc"] for b in bf.values()])), 3), each=bf); acc = lambda k, h: (E[k] >= 0) & r
        for k in ("pace", "kind", "genre"):
            q = acc(k, None); y = E[k][q]; p = o[k][q].argmax(1); p2 = os_[k][q].argmax(1); common = np.bincount(D[k][tr & D["real"] & (D[k] >= 0)]).argmax(); res[k] = dict(right=round(float((p == y).mean()), 3), from_the_picture_alone=round(float((p2 == y).mean()), 3), always_guessing_the_commonest=round(float((y == common).mean()), 3), n=int(q.sum()))
        ci = [KEYS.index(k) for k in CRAFT]; q = r & (E["have"][:, 2] > 0); tr_ = ((E["num"][:, ci] - m["mu"][ci]) / m["sd"][ci])[q]; pr = os_["craft"][q]; base = 0.; cr = {k: round(1 - float(((tr_[:, j] - pr[:, j]) ** 2).mean() / ((tr_[:, j] - base) ** 2).mean()), 3) for j, k in enumerate(CRAFT)}; sh = E["shot"][q]; ys = (sh - m["m0"]) / m["s0"]; cr["shot length"] = round(1 - float(((ys - pr[:, -1]) ** 2).mean() / (ys ** 2).mean()), 3) if (sh > -5).all() else None
        res["craft"] = dict(share_of_the_difference_between_films_it_predicts=cr, mean=round(float(np.mean([v for v in cr.values() if v is not None])), 3)); d = ~np.isnan(made) & (D["real"] | D["model"])
        if d.any(): y = D["model"][d]; res["made"] = dict(auc=round(auc(made[d], y), 3), n=int(d.sum()), films=len(shared)); lims["made"] = float(np.quantile(made[d][~y], .95))
        zr = self._look(m, self._part(D, tr & D["real"]))[0]; c0 = zr.mean(0); Ci = np.linalg.inv(np.cov(zr.T) + .1 * np.eye(zr.shape[1])); far = lambda z: np.sqrt(np.einsum("ij,jk,ik->i", z - c0, Ci, z - c0)); lims["far"] = float(np.quantile(far(zr), .95)); res["real_called_strange"] = round(float((far(z[r]) > lims["far"]).mean()), 3)
        ok = {"names mistakes": res["mistakes"]["mean_auc"] >= .85 and min(b["auc"] for b in bf.values()) >= .7, "sees how much is going on": res["pace"]["right"] >= max(.7, res["pace"]["always_guessing_the_commonest"] + .2), "tells kinds of footage apart": res["kind"]["right"] >= res["kind"]["always_guessing_the_commonest"], "knows how real films shoot": res["craft"]["mean"] > .05}
        if "made" in res: ok["tells made from real"] = res["made"]["auc"] >= .8
        if len(self.genres) > 1: ok["knows genres better than guessing"] = res["genre"]["right"] >= res["genre"]["always_guessing_the_commonest"] + .1
        good = all(ok.values()); why = "every skill holds on films it never saw" if good else "not good enough yet at: " + ", ".join(k for k, v in ok.items() if not v); old = self.s.runs("mind", True)
        if good and old:
            o_ = old[-1]["result"]["skills"]; now = self.levels(res); lost = [k for k, v in self.levels(o_).items() if k in now and now[k] < v - .03]
            if lost: good, why = False, "worse than before at " + ", ".join(lost) + "; the older brain stays"
        raw = io.BytesIO(); np.savez_compressed(raw, **{"w:" + k: v.numpy().astype(np.float32) for k, v in m["net"].state_dict().items()}, mu=m["mu"], sd=m["sd"], smu=m["smu"], ssd=m["ssd"], shot=np.array([m["m0"], m["s0"]]), kinds=np.array(self.kinds), genres=np.array(self.genres), lim_names=np.array(list(lims)), lims=np.array(list(lims.values())), c0=c0, Ci=Ci, norms=np.array(json.dumps(norms([c["measures"] for c in R]))), sight0=np.mean([c["sight"].mean(0) for c in R if c["sight"] is not None] or [np.zeros(512)], 0))
        data = dict(real=int(D["real"][tr].sum()), with_known_faults=int(D["spoiled"][tr].sum()), made=int(D["model"][tr].sum()), films=len(set(D["film"][tr])), examined_on=int(te.sum()), films_kept_out=len(set(D["film"][te])), size=sum(p.numel() for p in m["net"].parameters())); i = self.s.run("mind", data, dict(skills=res, holds=ok, seconds=round(time.time() - t0)), good, why, raw.getvalue()); self._m = None; return dict(run=i, accepted=good, why=why, data=data, skills=res, holds=ok)

    @staticmethod
    def levels(r): out = {"mistakes": r["mistakes"]["mean_auc"], "pace": r["pace"]["right"], "kind": r["kind"]["right"], "genre": r["genre"]["right"], "craft": r["craft"]["mean"]}; out.update({"made": r["made"]["auc"]} if "made" in r else {}); return out

    # ------------------------------------------------------------ using it
    def _load(self):
        run, raw = self.s.model("mind")
        if not run: raise RuntimeError("VISTA's brain has not been trained yet: run learn() first")
        if self._m is None or self._m["run"] != run["id"]:
            z = np.load(io.BytesIO(raw)); self.kinds, self.genres = [str(k) for k in z["kinds"]], [str(k) for k in z["genres"]]; net = Net(self.kinds, self.genres); net.load_state_dict({k[2:]: torch.from_numpy(z[k]) for k in z.files if k.startswith("w:")}); net.eval(); self._m = dict(run=run["id"], net=net, mu=z["mu"], sd=z["sd"], smu=z["smu"], ssd=z["ssd"], m0=float(z["shot"][0]), s0=float(z["shot"][1]), lims=dict(zip([str(k) for k in z["lim_names"]], z["lims"].tolist())), c0=z["c0"], Ci=z["Ci"], sight0=z["sight0"], norms=json.loads(str(z["norms"])))
        return self._m

    def understand(self, clips):
        """clips: [{measures, signal, sight}] -> one understanding each, and everything read from it"""
        m = self._load(); D = self._data([dict(dict(engine="", role="generated", kind="", facts={}, film=""), **c) for c in clips]); z, o = self._look(m, D); far = np.sqrt(np.einsum("ij,jk,ik->i", z - m["c0"], m["Ci"], z - m["c0"])); sg = lambda x: 1 / (1 + np.exp(-x)); soft = lambda x: np.exp(x - x.max()) / np.exp(x - x.max()).sum(); out = []
        for i in range(len(clips)): out.append(dict(z=z[i], faults=sorted([dict(fault=f, sure=round(float(sg(o["faults"][i, j] - m["lims"][f])), 2)) for j, f in enumerate(FAULTS) if o["faults"][i, j] > m["lims"][f]], key=lambda q: -q["sure"]), looks_made=bool(o["made"][i, 0] > m["lims"].get("made", 1e9)), pace=PACES[int(o["pace"][i].argmax())], kind=self.kinds[int(o["kind"][i].argmax())] if self.kinds else "", genre=[(self.genres[k], round(float(soft(o["genre"][i])[k]), 2)) for k in np.argsort(-o["genre"][i])[:2]] if self.genres else [], strange=round(float(far[i] / m["lims"]["far"]), 2), outside=outside(m["norms"], clips[i]["measures"])))
        return out

    def imagine(self, sight):
        """From a picture or from words alone (as CLIP numbers): how a real film would shoot it. -> camera, movement, light, shot length and pace, in plain units"""
        m = self._load(); e = np.asarray(sight, np.float32).reshape(-1, 512); D = dict(sig=np.zeros((1, 20, N), np.float32) + m["smu"], num=m["mu"][None].astype(np.float32), see=_see(e)[None], have=np.array([[0, 0, 1.]], np.float32)); _, o = self._look(m, D); c = o["craft"][0]; v = {}
        for j, k in enumerate(CRAFT):
            x = c[j] * m["sd"][KEYS.index(k)] + m["mu"][KEYS.index(k)]; v[k] = float(np.exp(x) - .02) if k not in ("light.warmth", "light.level", "light.palette") else float(x)
        p = np.exp(o["pace"][0] - o["pace"][0].max()); return dict(pace=PACES[int(p.argmax())], sure=round(float(p.max() / p.sum()), 2), shot_length=round(float(np.exp(c[-1] * m["s0"] + m["m0"])), 2), camera_widths_per_second=round(max(0., v["camera.speed"]) / W * FPS, 3), movement_widths_per_second=round(max(0., v["motion.local"]) / W * FPS, 3), brightness=round(v["light.level"]), contrast=round(v["light.contrast"]), warmth=round(v["light.warmth"], 1), colour=round(v["light.colour"], 1))
