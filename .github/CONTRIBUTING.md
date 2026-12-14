# Contributing

Thanks for helping. This page explains how to set up the project, what to check before opening a
pull request, and what CI checks on every pull request. The project itself is described in the
[main README](../README.md); every test is listed in [`tests/README.md`](../tests/README.md).

## Setup

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pre-commit install --hook-type commit-msg   # checks your commit messages (see below)
```

## Commit messages

Commit messages and pull request titles follow
[Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/):

```
type(optional scope): description

optional body

optional footer, e.g. BREAKING CHANGE: connect() no longer accepts a dict
```

| Type | For | Example |
|---|---|---|
| `feat` | A new feature for users | `feat: add Embedded() auto-embedding` |
| `fix` | A bug fix | `fix(qdrant): reject unknown connect options` |
| `docs` | Documentation only | `docs: explain how scores are calculated` |
| `test` | Tests only | `test: pin the 2**63 regression input` |
| `refactor` | Code change that neither fixes a bug nor adds a feature | `refactor: split the Qdrant compiler` |
| `perf` | Faster or lighter, same behaviour | `perf: batch saves in save_many()` |
| `build` | Packaging and dependencies | `build: limit the source package to src/caucel` |
| `ci` | CI workflows | `ci: run the benchmark every Monday` |
| `chore` | Anything else (Dependabot uses `chore(deps)` and `ci(deps)`) | `chore: ignore .hypothesis/` |
| `style` | Formatting only | `style: apply ruff format` |
| `revert` | Undo an earlier commit | `revert: feat: add Embedded()` |

- The type is lowercase and followed by `: ` and a description. A scope in parentheses is
  optional: `fix(qdrant): ...`.
- A breaking change gets a `!` before the colon (`feat(api)!: rename connect()`) or a
  `BREAKING CHANGE:` footer.

**How it's enforced:**

- **On your computer**, the `pre-commit` hook (`.pre-commit-config.yaml`) rejects a commit whose
  message doesn't follow the format. It can be skipped with `git commit --no-verify`, so it's a
  helper, not the guarantee.
- **On GitHub**, pull requests are **squash-merged only**: each one becomes a single commit on
  `main`, whose message is the **pull request title**. The **Conventional pull request title**
  check ([`workflows/pr-title.yml`](workflows/pr-title.yml)) fails until the title follows the
  format, and `main` requires it. Editing the title re-runs only that check.

## Before opening a pull request

1. **Branch from `main`** and open the pull request against `main`. `main` is the source of
   truth: nothing is pushed to it directly. The description starts from
   [`pull_request_template.md`](pull_request_template.md) (why, what changed, how it was tested,
   and a checklist). Pull requests are squash-merged with their title and description, so the
   description becomes the body of the commit on `main`: write it for someone reading the history.
2. **Update the tests and the documentation in the same change.** New or changed behaviour needs
   tests, including the error cases, listed in [`tests/README.md`](../tests/README.md). Any
   document that describes what you changed gets updated, and a new document is linked from the
   main README. Tests check both lists.
   **Fixing a bug? Add a test with the exact input that caused it**, so it can't come back
   unnoticed. If a fuzz test found it, pin that input with `@example(...)` on the fuzz test
   (random inputs change every run, so CI might never try it again).
3. **Run the same checks CI runs:**

   ```bash
   ruff check . && ruff format --check .
   mypy src tests
   npx pyright --pythonpath "$(which python)" src tests
   pytest --cov                                          # in-process Qdrant
   docker compose up -d qdrant                           # optional: a real Qdrant server
   CAUCEL_TEST_URL=http://localhost:6333 pytest
   ```

4. **Never commit secrets.** Read API keys from environment variables. CI scans the whole history
   for them.

Found a security problem? Don't open a public issue or pull request: see
[`SECURITY.md`](SECURITY.md).

## CI pipeline

Defined in [`workflows/ci.yml`](workflows/ci.yml) and [`workflows/codeql.yml`](workflows/codeql.yml). It runs on every pull request to `main`,
and on `main` after each merge. `main` is the source of truth: merge only when **CI passed** is
green.

| Job | Tool | What it catches |
|---|---|---|
| Lint and format | [ruff](https://docs.astral.sh/ruff/) | Style problems, likely bugs, and security issues (ruff's `S` rules are the same as [Bandit](https://bandit.readthedocs.io/)) |
| Type checking | mypy and [pyright](https://github.com/microsoft/pyright) | Type errors, in the library and in tests. pyright is what VS Code uses, so this is what users see |
| Tests | pytest, on Python 3.10 to 3.14 | Broken behavior on any supported Python version. **Fails if coverage drops below 90%** |
| Tests on a real Qdrant server | pytest + Qdrant in Docker | Things in-process Qdrant skips (indexes, sorting rules) |
| Known vulnerabilities in dependencies | [pip-audit](https://github.com/pypa/pip-audit), against [OSV](https://osv.dev) | Any package with a published vulnerability, of any severity. Also audits the `embed` extra (PyTorch...) without installing it. The report shows each CVE number |
| New dependencies in this pull request | [dependency-review](https://github.com/actions/dependency-review-action) | A pull request adding a vulnerable package (pull requests only) |
| Leaked secrets | [gitleaks](https://github.com/gitleaks/gitleaks) | API keys, tokens and passwords anywhere in the git history |
| Code quality | [SonarQube Cloud](https://sonarcloud.io) | Code smells, duplication, security hotspots, coverage of new code. **Off until set up** (below) |
| Security scan | [CodeQL](https://codeql.github.com/) (separate workflow) | Code patterns that lead to vulnerabilities. Also runs every Monday |
| Pull request title | [`workflows/pr-title.yml`](workflows/pr-title.yml) (separate) | A title that doesn't follow Conventional Commits. It becomes the commit message on `main` (see [Commit messages](#commit-messages)) |
| Search quality | [`caucel_bench`](../src/caucel_bench/README.md) on LongMemEval ([`workflows/bench.yml`](workflows/bench.yml), separate) | Search results getting worse (Recall@10 or nDCG@10 below the baseline) or a result from another user. **Not on pull requests** (too heavy): every Monday, and with the "Run workflow" button |

[Dependabot](dependabot.yml) opens a pull request each week when a dependency or a
GitHub Action has a new version, and CI checks it like any other change.

### When CI runs

```
 1. A PULL REQUEST INTO main IS OPENED OR UPDATED
    (every new push to the pull request starts a fresh run)
                         │
        ┌────────────────┴─────────────────┐
        ▼                                  ▼
  CI (ci.yml), jobs in parallel:     CodeQL (codeql.yml)
                                     Pull request title (pr-title.yml)
   • lint, types
   • tests (Python 3.10–3.14, coverage ≥ 90%)
   • tests on a real Qdrant server
   • dependencies, secrets
   • dependency-review   ◄── pull requests only
                         │
                         ▼  after both test jobs
   • SonarQube (skipped until SONAR_TOKEN is set)
                         │
                         ▼  after all of the above
   • CI passed   ✅ or ❌
                         │
                         ▼
   Merge is blocked until CI passed is ✅, the branch is up to
   date, and CodeQL adds no serious alert (see "Protect main")
                         │
                       Merge
                         │
 2. THE MERGE LANDS ON main
        ┌────────────────┴─────────────────┐
        ▼                                  ▼
  CI runs again on main              CodeQL runs again
  (all jobs except dependency-review)
                         │
                         ▼
   Confirms main still works with all merged changes together.
   If it fails, fix it with a new pull request.
   CI only checks: nothing is published or deployed.

 3. RUNS WITHOUT A PULL REQUEST
   • Every Monday: CodeQL scans main again (its rules get updated)
   • Every Monday: the search quality benchmark (bench.yml)
   • Every week: Dependabot opens pull requests for new versions ──► step 1
   • Any time: the "Run workflow" button in the Actions tab (CI or the benchmark)
```

Why run again after the merge? Two pull requests can each pass on their own and still break
`main` when combined.

### Which vulnerability databases are used

All of these are **passive**: they compare what we use against lists of known problems, or read our code. None of them attacks running software (that's DAST, which needs a web app; caucel is a library, so the fuzz tests play that role).

| Tool | Checks against | Severity | Fails CI on |
|---|---|---|---|
| pip-audit | **OSV**, which collects GitHub's advisories, the PyPA advisory database and **CVEs** | Shows CVE numbers, not severity | Any known vulnerability |
| dependency-review | **GitHub Advisory Database** | Critical / high / moderate / low | Moderate or worse, added by the pull request |
| Dependabot alerts | GitHub Advisory Database | Critical / high / moderate / low | Nothing: opens alerts and fix pull requests (once turned on) |
| CodeQL | Code patterns, classified with **CWE** (MITRE's list of weakness types) | Its own security severity | Shown in the Security tab |
| gitleaks | Patterns of keys and tokens | — | Any secret found |

**CVE** is the worldwide numbering of vulnerabilities (run by MITRE, sponsored by the US agency CISA). The **NVD** (US National Vulnerability Database, run by NIST) scores each CVE from 0 to 10 with **CVSS**: 9–10 critical, 7–8.9 high, 4–6.9 medium (GitHub calls it moderate), below 4 low. The GitHub Advisory Database and OSV import those CVEs with their scores, and add Python-specific advisories that sometimes appear before NVD has scored them.

### Coverage

The minimum is set in [`pyproject.toml`](../pyproject.toml) (`fail_under = 90`). Today: **93%** (in-process). Lines that
only run against a server are covered by the real-server job. See which lines aren't covered:

```bash
pytest --cov --cov-report=html    # then open htmlcov/index.html
```

## One-time setup on GitHub

These are repository settings, not files, so they're done by hand:

1. **Protect `main`** with a ruleset (done for this repository). Settings → Rules → Rulesets →
   New branch ruleset, named `Protect main`:
   - Enforcement status **Active**, and an **empty bypass list**, so the rules apply to admins too.
   - Target branches: **Include default branch**.
   - **Restrict deletions** and **Block force pushes**.
   - **Require a pull request before merging**, with **0 required approvals**: GitHub doesn't let
     you approve your own pull request, so a single maintainer could never merge otherwise.
   - **Require status checks to pass**: the checks **CI passed** (it covers every CI job) and
     **Conventional pull request title**, and **Require branches to be up to date before merging**.
   - Allowed merge methods (under *Require a pull request*): **Squash** only.
   - **Require code scanning results**: CodeQL, with security alerts "High or higher" and alerts
     "Errors". CodeQL runs in its own workflow, so CI passed doesn't include it.
   - Leave *Require code quality results* off: it waits for GitHub Code Quality, which isn't set
     up, so every pull request would get stuck.

   Then Settings → General → Pull Requests: allow **only squash merging**, with the default
   commit message **Pull request title and description**; turn on *Always suggest updating pull
   request branches* and *Automatically delete head branches*.

   Nobody, the owner included, can then push to `main` directly or merge a pull request that is
   red, out of date, badly titled, or adds a serious CodeQL alert. People without write access can open pull
   requests but never merge them; GitHub asks before running CI for a first-time contributor.
   On a Dependabot pull request that is behind `main`, comment `@dependabot rebase` instead of
   using *Update branch*: once someone else adds a commit, Dependabot stops updating it.
2. **Secret scanning.** Settings → Code security: turn on *Secret scanning* and *Push protection*
   (free for public repositories). GitHub then blocks a push that contains a known kind of key.
3. **Dependency graph and Dependabot alerts.** Same page: turn on *Dependency graph*, then
   *Dependabot alerts* and *Dependabot security updates*. Without the dependency graph, the
   "New dependencies in this pull request" check fails with `Forbidden`.
4. **Private vulnerability reporting.** Same page: turn on *Private vulnerability reporting*.
   This adds the **Report a vulnerability** button that [`SECURITY.md`](SECURITY.md) asks people
   to use.
5. **SonarQube Cloud** (optional):
   1. Sign in at [sonarcloud.io](https://sonarcloud.io) with GitHub and import `caucel`.
   2. In the project: Administration → Analysis Method → turn **off** *Automatic Analysis* (CI does it).
   3. Check that the organization and project keys match `sonar-project.properties`.
   4. Create a token (My Account → Security) and add it to GitHub: Settings → Secrets and
      variables → Actions → New secret, named `SONAR_TOKEN`.
