# Releasing CodeWard

Two ways to publish to PyPI: automated (recommended) or manual.

## One-time setup

**PyPI account + trusted publisher (recommended, no tokens):**
1. Create a free account at https://pypi.org.
2. Go to your account → Publishing → "Add a pending publisher":
   - PyPI Project Name: `codeward`
   - Owner: `aircmastercode`
   - Repository: `codeward`
   - Workflow name: `release.yml`
   - Environment: `pypi`
3. In the GitHub repo → Settings → Environments → create an environment named `pypi`.

**GitHub Pages (landing page):**
- Repo → Settings → Pages → Source: **GitHub Actions**. The `pages.yml` workflow
  then deploys `site/` on every push to main. Your site will be at
  `https://aircmastercode.github.io/codeward/` (or your custom domain).

## Automated release (recommended)

```bash
# 1. bump the version in pyproject.toml AND src/codeward/__init__.py
# 2. commit, then tag and push the tag:
git commit -am "Release v0.1.0"
git tag v0.1.0
git push origin main --tags
```

Pushing the `v0.1.0` tag triggers `.github/workflows/release.yml`, which builds
and publishes to PyPI automatically. After it finishes, `pip install codeward`
works worldwide.

## Manual release (fallback)

```bash
pip install build twine
python -m build                              # creates dist/*.whl and *.tar.gz
twine check dist/*
twine upload --repository testpypi dist/*    # test on TestPyPI first
pip install -i https://test.pypi.org/simple/ codeward   # verify it installs
twine upload dist/*                          # then the real PyPI
```

(TestPyPI needs a separate account at https://test.pypi.org.)

## Version checklist

- [ ] `version` bumped in `pyproject.toml` and `src/codeward/__init__.py` (keep in sync)
- [ ] `CHANGELOG.md` updated
- [ ] `pytest -q` and `ruff check src tests` pass
- [ ] `python -m build && twine check dist/*` clean
- [ ] Tag matches the version (`v0.1.0`)
