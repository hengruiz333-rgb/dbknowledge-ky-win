# Agent Instructions (Codex)

This file defines Codex-specific behavior for this repository.
Common business rules live in `docs/PLAYBOOK.md`.

---

## Primary References

1. `docs/PLAYBOOK.md` (shared source of truth)
2. `docs/RUN_PROFILE.md` (safe/auto execution)
3. `docs/FRONTMATTER.md` (metadata for new docs)
4. `docs/DB_ACCESS.md` (credential and DB access rules)

---

## Codex Execution Rules

- Default to `safe` run mode unless user explicitly requests `auto` and environment supports it.
- Do not store plaintext credentials in repository files.
- For new docs under `tables/`, `procedures/`, `rules/`, include frontmatter fields from `docs/FRONTMATTER.md`.
- Before commit, run `bash scripts/preflight.sh`.

---

## Practical Workflow

1. Generate new doc with `python3 scripts/new_doc.py ...`
2. Fill business content and update `index.md`
3. Run `python3 scripts/lint_kb.py --staged`
4. Commit with message style in `docs/RUN_PROFILE.md`
