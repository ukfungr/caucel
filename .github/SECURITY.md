# Security policy

caucel stores and searches other people's data, often private data like an AI assistant's memories
of its users. Security problems are taken seriously, and reports are welcome.

## Supported versions

caucel is in early development (version 0.0.x) and hasn't been released on PyPI yet. Only the latest
code on the `main` branch receives security fixes.

| Version | Supported |
|---|---|
| `main` (latest) | ✅ |
| Anything older | ❌ |

## Reporting a vulnerability

**Please don't open a public issue, pull request or discussion for a vulnerability**: that shows it
to everyone before a fix exists.

Report it privately instead:

1. Go to the repository's **Security** tab.
2. Click **Report a vulnerability**.
3. Describe the problem: what an attacker can do, the steps or code to reproduce it, the caucel
   version (or commit), the database and its version, and your Python version.

Only the maintainers can see the report. You can discuss it with them there, privately.

### What happens next

| Step | Target |
|---|---|
| We confirm we received your report | Within 7 days |
| We tell you whether we consider it a vulnerability, and how severe | Within 14 days |
| A fix is released | As soon as possible, within 90 days; critical problems first |

We'll keep you updated, agree on when the problem is made public (after the fix), and credit you
in the advisory unless you'd rather stay anonymous.

## What counts as a vulnerability

**In scope**: problems in caucel's own code, for example:

- Reading, changing or deleting records the code didn't ask for: a filter that matches more than
  it should, or (from phase 3) a search that crosses a data isolation boundary (`IsolationKey()`)
  without `.across_all()`.
- Values written by users ending up as part of a database query (injection), for example into
  SQL with the pgvector adapter (phase 5).
- Secrets (API keys, passwords in connection URLs) appearing in error messages, logs or
  `repr()` output.
- Bulk changes running without the safety checks: `update()` or `delete()` without a condition,
  `drop_collection()` without `confirm=True`.
- Data silently stored differently from what was saved.

**Out of scope**: please report these elsewhere:

- Vulnerabilities in a database itself (Qdrant, Postgres...): report them to that project.
- Vulnerabilities in a dependency: report them to that project. If caucel needs to change because
  of one, an ordinary issue is fine once the dependency's advisory is public.
- The benchmark and example scripts (`src/caucel_bench/`, `scripts/`), which aren't part of the
  library.

## How the code is checked

Every pull request is scanned for vulnerable dependencies (against the public CVE and GitHub
advisory databases), leaked secrets, and insecure code patterns; and fuzz tests throw hostile
inputs at the public API. Details: [`CONTRIBUTING.md`](CONTRIBUTING.md#ci-pipeline).

## Using caucel safely

- Read API keys and passwords from environment variables, never write them in code:
  `caucel.connect(url, api_key=os.environ["QDRANT_API_KEY"])`.
- Use `https://` whenever you send an API key: over `http://` anyone on the network can read it.
  Qdrant's client warns about this.
- If several users share a collection, filter every search by user. From phase 3, mark the field
  with `IsolationKey()` and caucel enforces it.
- Keep caucel and your database's client up to date.
