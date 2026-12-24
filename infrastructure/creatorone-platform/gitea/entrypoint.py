"""CreatorOne Git container start: write the config once from secrets, run
database migrations, keep the CreatorOne push-policy hook installed in every
repo, then run Gitea in the foreground."""
import json
import os
import subprocess
import sys
import threading
import time

CONF = "/data/gitea/conf/app.ini"
SECRETS = "/run/secrets"
GITEA = ["/usr/local/bin/gitea", "--config", CONF, "--work-path", "/data/gitea"]


def secret(n):
    return open(os.path.join(SECRETS, n)).read().strip()


def gen(kind):
    return subprocess.run(["/usr/local/bin/gitea", "generate", "secret", kind], capture_output=True, text=True, check=True).stdout.strip()


def render():
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    pol = json.load(open("/opt/c1/hooks/policy.json"))
    pol["log_path"] = "/data/gitea/log/c1-policy.jsonl"
    json.dump(pol, open("/data/gitea/conf/c1-policy.json", "w"), indent=1)   # always current, also after a restore
    if os.path.exists(CONF):
        return
    t = open("/opt/c1/app.ini.tmpl").read()
    vals = {"ROOT_URL": os.environ.get("C1_GIT_ROOT_URL", "https://git.localhost/"), "DOMAIN": os.environ.get("C1_DOMAIN", "localhost"),
            "SSH_PORT": os.environ.get("C1_SSH_PORT", "2222"), "PG_PASSWORD": secret("postgres_password"),
            "SECRET_KEY": gen("SECRET_KEY"), "INTERNAL_TOKEN": gen("INTERNAL_TOKEN"), "JWT_SECRET": gen("JWT_SECRET")}
    for k, v in vals.items():
        t = t.replace("{{%s}}" % k, v)
    with open(CONF, "w") as f:
        f.write(t)
    os.chmod(CONF, 0o600)


def hook_loop():
    """Install the policy hook into any repo that lacks it (new repos), every 5 s."""
    src = open("/opt/c1/hooks/c1-policy").read().replace('os.environ.get("C1_POLICY")', 'os.environ.get("C1_POLICY") or "/data/gitea/conf/c1-policy.json"', 1)
    root = "/data/git/repositories"
    while True:
        try:
            for owner in os.listdir(root) if os.path.isdir(root) else []:
                for repo in os.listdir(os.path.join(root, owner)):
                    d = os.path.join(root, owner, repo, "hooks", "pre-receive.d")
                    dst = os.path.join(d, "c1-policy")
                    if os.path.isdir(d) and not os.path.exists(dst):
                        with open(dst, "w") as f:
                            f.write(src)
                        os.chmod(dst, 0o755)
        except Exception as e:
            print("hook loop:", e, file=sys.stderr, flush=True)
        time.sleep(5)


def main():
    render()
    for _ in range(60):
        if subprocess.run(GITEA + ["migrate"], capture_output=True).returncode == 0:
            break
        time.sleep(2)
    # The hook installer must outlive the exec below (threads do not survive exec),
    # so it runs in its own small child process next to Gitea.
    if os.fork() == 0:
        hook_loop()
        os._exit(0)
    os.execv(GITEA[0], GITEA[:1] + ["web"] + GITEA[1:])


if __name__ == "__main__":
    main()
