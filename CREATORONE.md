# Coolify for CreatorOne

This branch is a copy of Coolify (https://github.com/coollabsio/coolify), Apache License 2.0 (see LICENSE).
Copied from upstream commit 077debbb7ba728a12332f3243424d8cc425e1121 (Dec 30, 2026), so Claude sessions working in this repository can read,
run and adapt Coolify for the FlixSyncTV + CreatorOne Studios one site.

How it is used for the one site (branch ecosystem-arch-dec21):
- deploy/flixsynctv/docker-compose.coolify.yml: the one-site stack Coolify deploys (Coolify generates the secrets).
- .github/workflows/coolify-ci.yml + deploy/flixsynctv/coolify_ci_deploy.py: installs real Coolify on GitHub,
  deploys the one site through Coolify's API and runs the full end-to-end test through Coolify's proxy (87/87).

Left out of this copy: .github/ (Coolify's own release workflows, which would otherwise run in this repository),
tests/, .dev/ and scripts/transfer-test/. The last three hold Coolify's sample SSH keys for its own
tests, and GitHub's secret blocker refuses those. They are only for testing Coolify itself and stay upstream. For the same reason, the one sample key written into
database/seeders/PrivateKeySeeder.php and database/factories/PrivateKeyFactory.php (development data only) is replaced
by a key made fresh each time. Nothing else differs from upstream.

To update this copy: replace the tree with a newer upstream commit and record the commit above. Any change we make
to Coolify itself goes in its own commit, so upstream code and our changes stay easy to tell apart.
