"""Files. Every read and write goes through a Scope tied to one mode, so a mistake elsewhere cannot cross the wall.

LocalStore keeps Lite and Core under separate folders. MinIO and Ceph both speak the S3 protocol, so they will be ONE adapter
with the same four methods (separate buckets and separate keys per mode)."""
import os
import re
import shutil
import uuid

from .policy import CORE, LITE, Denied

_PART = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$')


class LocalStore:
    def __init__(self, root=None, core_root=None):
        root = root or os.environ.get('OMNIRENDER_STORE') or '/app/omnirender_data'
        self.roots = {LITE: os.path.join(root, LITE), CORE: core_root or os.environ.get('OMNIRENDER_STORE_CORE') or os.path.join(root, CORE)}

    def scope(self, mode, *prefix):
        if mode not in self.roots:
            raise Denied('No such storage', 404)
        return Scope(self.roots[mode], prefix)

    def free(self, mode):
        os.makedirs(self.roots[mode], mode=0o700, exist_ok=True)
        return shutil.disk_usage(self.roots[mode]).free


class Scope:
    def __init__(self, root, prefix):
        self.base = self._join(os.path.realpath(root), prefix)

    @staticmethod
    def _join(base, parts):
        for p in parts:
            if not _PART.match(str(p)) or '..' in str(p):
                raise Denied('Bad file name', 400)
            base = os.path.join(base, str(p))
        return base

    def path(self, *parts):
        p = self._join(self.base, parts)
        if os.path.realpath(p) != p:                         # a link pointing somewhere else
            raise Denied('Bad file name', 400)
        return p

    def put(self, data, *parts):
        p = self.path(*parts); os.makedirs(os.path.dirname(p), mode=0o700, exist_ok=True)
        tmp = p + '.' + uuid.uuid4().hex[:8] + '.part'
        with open(tmp, 'wb') as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, p)                                   # a half-written file never has the real name
        return p

    def get(self, *parts):
        try:
            with open(self.path(*parts), 'rb') as f:
                return f.read()
        except (FileNotFoundError, IsADirectoryError):
            raise Denied('Not found', 404)

    def names(self, *parts):
        try:
            return sorted(n for n in os.listdir(self.path(*parts)) if not n.endswith('.part'))
        except FileNotFoundError:
            return []

    def drop(self, *parts):
        shutil.rmtree(self.path(*parts), ignore_errors=True)
