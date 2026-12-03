# Git workflow

## Branches

- `main` contains the stable, integrated project.
- `dev` is the normal integration branch.
- Create a topic branch from `dev` for a larger feature or fix, then open a pull request back to `dev`.
- Integrate `dev` into `main` through a reviewed pull request.

## Microcommits

Make each commit a small, reviewable logical change. Use this format:

```text
<authorized emoji> <type>: <short description in English>
```

Stage only the files for that change. Review `git diff --cached` before committing, run the related tests, and check `git show --stat --oneline HEAD` afterwards. Do not rewrite published history or force-push.

## Experiments and sensitive files

Keep compact manifests, CSV metrics, and technical reports under `experiments/runs/`. Generated damaged copies and recovery candidates are ignored because the scripts can recreate them from the preserved synthetic references. Do not add user documents, secrets, credentials, local environments, or unrelated binaries.

## Continuous integration

`.github/workflows/tests.yml` runs the standard-library `unittest` suite on pushes to `main`/`dev` and pull requests to `main`. It requests read-only repository contents permission and does not run the corruptor or destructive experiments.

## Repository and license status

The local project has no configured remote yet. Configure `origin` only after its exact repository URL has been supplied and the intended files have been reviewed for publication. The current `pyproject.toml` declares no runtime dependencies; the test suite uses the Python standard library.

The upstream `RamsisDev/nurgles-gift` repository has a GPL-3.0 `LICENSE`. This lab has not vendored its C++ source files. Keep the implementation independent; do not copy or adapt upstream code into this repository without first checking license compatibility and preserving required notices. This repository currently has no declared project license. Do not add one until the project owner decides how the independent code and any future dependencies should be licensed.
