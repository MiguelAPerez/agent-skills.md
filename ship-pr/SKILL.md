---
name: ship-pr
description: >-
  Ship a change as a pull request the safe way — branch off main, stage only the
  relevant files, sanity-check the diff, run the repo's build/tests, fill out the
  repo's PR template (if any), and open the PR via the project's remote platform.
  Use this whenever the user wants to "ship
  it", "open a PR", "make a PR", "push this up for review", or otherwise turn
  working-tree changes into a reviewable PR — even if they don't say the word
  "ship".
---

# Ship PR

The point of this skill is to get a change onto a branch and into a PR **without
the classic footguns**: committing to `main`, sweeping up stray files (`.env`,
build artifacts, unrelated edits), or pushing something that doesn't build. Go
through the steps in order and don't skip the diff review — that's the step that
catches the expensive mistakes.

Before opening the PR, identify the project's remote platform from the git remote
URL and use the appropriate tooling. Check the project's platform docs for the
exact API calls — e.g. see `working-with-gitea` if the remote is Gitea.

## 1. Create a feature branch — never commit to `main`

Check the current branch first. If you're on `main`, branch before anything else:

```bash
git branch --show-current
git checkout -b <type>/<short-description>   # e.g. refactor/commit-flat-sections
```

Name it for the change, matching the conventional-commit type (`feat/`, `fix/`,
`refactor/`, `chore/`…).

## 2. Stage only the relevant files; verify the diff

Stage explicitly by path — never `git add -A` / `git add .`, which is how `.env`,
local config, and unrelated edits leak in:

```bash
git add <path1> <path2>
git status            # confirm nothing unexpected is staged
git diff --cached     # read the actual diff before committing
```

Scan for: secrets or `.env` files, build artifacts / caches, debug leftovers, and
edits unrelated to this change. If something doesn't belong, unstage it
(`git restore --staged <path>`). Then commit with a conventional message and any
trailer the repo requires (check `CLAUDE.md` — e.g. a `Co-Authored-By:` line).

## 3. Run the build / tests

Use whatever gate the repo defines — check its `CLAUDE.md` / README for the
canonical command — and proceed only when it passes. Don't invent a test command;
if the repo has no test/build gate, say so and continue.

*Example (a SwiftUI iOS app):*

```bash
xcodebuild -project MyApp.xcodeproj -scheme MyApp -configuration Debug \
  -destination 'platform=iOS Simulator,name=iPhone 17' build 2>&1 | tail -4
```

## 4. Compose the PR body, push, and open the PR

**Find any PR template** the repo expects. On the branch you're merging into
(usually `main`), look for:

- `.github/pull_request_template.md`
- `.github/PULL_REQUEST_TEMPLATE.md`
- `.github/PULL_REQUEST_TEMPLATE/` (one or more `*.md` files; use the best fit
  when the host offers multiple)
- `.gitea/pull_request_template.md`
- `docs/pull_request_template.md` or `PULL_REQUEST_TEMPLATE.md` at the repo root

If nothing is in git, the host may still apply a **server default** template when
the PR is created — you won't see it until after open; prefer updating the body
immediately if the opened PR still has obvious placeholders.

**Compose the PR body** before calling the create-PR API:

- **When a template exists:** Start from its structure (headings, prompts,
  checklist). Replace every placeholder with real content from this change and
  step 3 — no `[Describe…]`, no `#[Issue Number]` unless you link a real issue,
  no unchecked boxes that should apply after the gate you ran. Map the diff and
  commit message into Description/Summary; map the exact build/test command and
  result into testing sections.
- **When no template exists:** Use a minimal body with `## Summary` and
  `## Test plan`, derived from the diff and step 3.

Derive `owner` and `repo` from the git remote (`git remote get-url origin`).

Push the branch:

```bash
git push -u origin "$(git branch --show-current)"
```

Open the PR with the composed body via the platform's tooling. **Open it as a
draft when more pushes are clearly coming** (the user plans to test first, or
iteration is expected before review) — repos often gate their expensive CI jobs
on `draft == false`, so draft pushes are cheap. When it's time for review: mark
it ready **and then push** (the final commit, or an empty one) — on Gitea,
marking ready fires no CI event and the draft run's *skipped* required checks
block the merge (details in `working-with-gitea`). A PR that ships finished
work for immediate review opens non-draft, as before.

Report the PR number and URL back to the user.
