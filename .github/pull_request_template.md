## Why
<!-- The problem or goal. Link an issue if there is one: Closes #12 -->

## What changed
<!-- The main changes, in plain words. -->

## How it was tested
<!-- New or changed tests, and anything checked by hand. -->

## Checklist
- [ ] The title follows Conventional Commits (`feat: ...`, `fix(qdrant): ...`)
- [ ] Tests added or updated, including error cases, and listed in `tests/README.md`
- [ ] Docs updated (api-reference, README, CONTRIBUTING... whatever describes the change)
- [ ] Checks run locally: ruff, mypy, pyright, pytest (in-process and on a real Qdrant server)
- [ ] Breaking change? Then the title has `!` and the description says what users must change
