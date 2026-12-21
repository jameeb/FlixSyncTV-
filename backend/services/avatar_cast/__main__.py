import argparse, json, sys
from . import server
from .store import CastStore


def main():
    ap = argparse.ArgumentParser(prog='python -m avatar_cast')
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('serve'); s.add_argument('--host', default='127.0.0.1'); s.add_argument('--port', type=int, default=8740)
    sub.add_parser('seed')
    e = sub.add_parser('export'); e.add_argument('--out', required=True)
    a = ap.parse_args()
    if a.cmd == 'serve':
        server.serve(a.host, a.port)
    elif a.cmd == 'seed':
        st = CastStore(); print(json.dumps({'avatars': len(st.avatars()), 'db': st.path}))
    elif a.cmd == 'export':
        st = CastStore(); json.dump(st.avatars(), open(a.out, 'w'), ensure_ascii=False, indent=1); print(a.out)


if __name__ == '__main__':
    sys.exit(main())
