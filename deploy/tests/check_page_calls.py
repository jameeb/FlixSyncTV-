"""Finds pages that call something the running site does not have. Compares every server address in the website's own code with the
routes the running API really offers. Usage: check_page_calls.py <frontend/src> <openapi.json or its URL> [out.json]"""
import json, os, re, sys, urllib.request
src, spec = sys.argv[1], sys.argv[2]
d = json.load(urllib.request.urlopen(spec) if spec.startswith("http") else open(spec))
routes = [(re.compile("^" + re.sub(r"\\\{[^}]*?\\\}", "[^/]+", re.escape(p)).rstrip("/") + "/?$"), p, set(m)) for p, m in d["paths"].items()]
found = {}
for root, _, files in os.walk(src):
    for f in files:
        if not re.search(r"\.(jsx?|tsx?)$", f) or ".test." in f: continue
        path = os.path.join(root, f); t = open(path, encoding="utf-8", errors="replace").read()
        base = {}                                   # const API = `${BACKEND}/api`
        for n, v in re.findall(r"(?:const|let|var)\s+(\w+)\s*=\s*`([^`]*)`", t):
            if re.match(r"^(\$\{[^}]+\})?/api\b[\w/\-]*$", v): base[n] = re.sub(r"^\$\{[^}]+\}", "", v)
        for m in re.finditer(r"""[`'"]((?:\$\{[^}]+\})?/?[^`'"\s]*)[`'"]""", t):
            u = m.group(1); k = re.match(r"^\$\{(\w+)\}(/.*)?$", u, re.S)
            if k and k.group(1) in base: u = base[k.group(1)] + (k.group(2) or "")
            else: u = re.sub(r"^\$\{[^}]+\}", "", u)
            if not u.startswith("/api/"): continue
            u = re.sub(r"\$\{[^}]*\}", "X", u.split("?")[0]).rstrip("/")
            if u.count("/") < 2 or "$" in u: continue
            line = t.count("\n", 0, m.start()) + 1
            before = t[max(0, m.start() - 60):m.start()]; meth = re.search(r"\.(get|post|put|patch|delete)\(\s*$", before)
            found.setdefault(u, []).append((os.path.relpath(path, src), line, meth.group(1) if meth else None))
# api.get('/x') style calls: the address is relative to the page's axios client
for root, _, files in os.walk(src):
    for f in files:
        if not re.search(r"\.(jsx?|tsx?)$", f) or ".test." in f: continue
        path = os.path.join(root, f); t = open(path, encoding="utf-8", errors="replace").read()
        own = re.search(r"const api\s*=\s*axios\.create\(\{\s*baseURL:\s*([\w.]+|`[^`]*`)", t)
        if own:
            v = own.group(1); v = (re.search(r"const %s\s*=\s*([^;\n]+)" % re.escape(v), t) or [None, ""])[1] if re.match(r"\w+$", v) else v
            base = "/api" if re.search(r"/api[`'\"]?\s*$", v.strip()) else ""
        elif re.search(r"\{[^}]*\bapi\b[^}]*\}\s*=\s*useAuth\(|import .*\bapi\b", t): base = "/api"     # the shared client in App.js
        else: continue
        for m in re.finditer(r"""\bapi\.(get|post|put|patch|delete)\(\s*[`'"]([^`'"]+)[`'"]""", t):
            u = re.sub(r"\$\{[^}]*\}", "X", m.group(2).split("?")[0]).rstrip("/")
            if u.startswith("/"): found.setdefault(base + u, []).append((os.path.relpath(path, src), t.count("\n", 0, m.start()) + 1, m.group(1)))
        if own:                                     # addresses already counted without the client's base
            pass
missing = {u: w for u, w in found.items() if not any(r.match(u) for r, _, _ in routes)
           and not any(p.startswith(u + "/") for _, p, _ in routes)}          # a bare prefix used to build longer addresses
wrong = {u: w for u, w in found.items() if u not in missing and any(m and not any(r.match(u) and m in ms for r, _, ms in routes) and any(r.match(u) for r, _, _ in routes) for _, _, m in w)}
out = {"addresses_used": len(found), "missing": {u: ["%s:%d" % x[:2] for x in w] for u, w in sorted(missing.items())}, "wrong_method": {u: ["%s:%d %s" % x for x in w] for u, w in sorted(wrong.items())}}
print(json.dumps(out, indent=1))
if len(sys.argv) > 3: json.dump(out, open(sys.argv[3], "w"), indent=1)
