---
name: working-with-gitea
description: >-
  Reference for interacting with a self-hosted Gitea remote — how to derive
  owner/repo, which MCP tools to use for PR and review operations, and known API
  quirks. Consult this whenever a skill needs to talk to a Gitea remote (creating
  PRs, fetching reviews, posting comments, resolving threads).
---

# Working with Gitea

## Skill location

Scripts live next to this `SKILL.md`, not in the chat workspace. Resolve once:

```bash
GITEA_CURL="$(cd "${HOME}/.claude/skills/working-with-gitea" && pwd -P)/scripts/gitea-curl.sh"
```

Use `"${GITEA_CURL}"` below — never `scripts/...` from the workspace root.

## Environment

All reads and writes go through the **Gitea MCP** (`mcp__gitea__*` tools). `gh`
does not apply — Gitea is not GitHub. Never fall back to `tea`, `gh`, or
hand-rolled `curl` for operations the MCP covers.

If the `mcp__gitea__*` tools aren't present in the session, stop and tell the
user to install/configure the Gitea MCP server before continuing.

## Derive owner and repo

```bash
git remote get-url origin
# e.g. https://git.example.com/alice/my-repo.git  →  owner=alice  repo=my-repo
```

Or use the slug the user gives you directly if you're not inside the target repo.

## Creating a PR

```
mcp__gitea__pull_request_write(
  method: "create",
  owner: <owner>,
  repo: <repo>,
  head: <current branch>,
  base: "main",
  title: "<conventional title>",
  body: "<markdown body>"
)
```

### Draft PRs: marking ready fires no CI run

Pass `draft: true` to create a draft — a Gitea draft is just a `WIP:` title
prefix. Open as a draft when more pushes are likely: repos that gate expensive
CI jobs on `draft == false` (macOS builds, for example) then run only their
cheap jobs on each draft push.

Two measured facts (2026-11-04, probe repo) that make the *order* matter:

- **Marking a draft ready triggers no `pull_request` event** — readiness is a
  title edit (`method: "update"` with the un-prefixed title), so no CI run
  starts.
- The draft runs leave gated required checks reporting **skipped**, and Gitea
  does **not** count a skipped check as passed — a PR marked ready with no
  further push sits unmergeable behind green-looking CI.

So always: mark ready, **then** push (the final commit, or
`git commit --allow-empty -m "chore: trigger ci" && git push`) so a full run
executes and the required checks go green.

## Fetching review feedback

Gitea splits review feedback across three places. Pull all three — the real
substance often lives in per-line comments even when a review's summary body is
empty:

1. Top-level discussion comments:
   ```
   mcp__gitea__issue_read(method: "get_comments", owner, repo, issue_number: <pr-number>)
   ```

2. Reviews and their summary bodies:
   ```
   mcp__gitea__pull_request_read(method: "get_reviews", owner, repo, pull_number: <pr-number>)
   ```

3. Per-line comments for **each** review:
   ```
   mcp__gitea__pull_request_read(method: "get_review_comments", owner, repo, pull_number: <pr-number>, review_id: <id>)
   ```

## Posting a comment

```
mcp__gitea__issue_write(
  method: "add_comment",
  owner: <owner>,
  repo: <repo>,
  issue_number: <pr-number>,
  body: "..."
)
```

## Replying to and resolving review threads

Both go through `mcp__gitea__pull_request_review_write`.

**Reply in-thread** (not a top-level PR comment):

```
mcp__gitea__pull_request_review_write(
  method: "reply_comment",
  owner: <owner>,
  repo: <repo>,
  pull_number: <pr-number>,
  comment_id: <comment_id>,
  body: "..."
)
```

**Resolve / unresolve a thread:**

```
mcp__gitea__pull_request_review_write(
  method: "resolve_thread",   # or "unresolve_thread"
  owner: <owner>,
  repo: <repo>,
  comment_id: <comment_id>
)
# → {"resolved": true}
```

`comment_id` must be the thread's **first** comment — the original reviewer
comment id, not the id of a reply. `pull_number` isn't needed for
resolve/unresolve.

### Fallback: `${GITEA_CURL}`

If the MCP isn't loaded or `resolve_thread` isn't available, use
`"${GITEA_CURL}"` (see **Skill location**), which reads credentials from the
Claude Desktop or Cursor MCP config and delegates to `openstash curl`:

```bash
"${GITEA_CURL}" --operation repoResolvePullReviewComment \
  --param owner=<owner> --param repo=<repo> --param id=<comment_id>
```

**Quirk:** the correct API path is `/repos/{owner}/{repo}/pulls/comments/{id}/resolve`
— no PR index in the path. The path with the index returns **405**; the correct
one returns **204** with an empty body. `openstash curl` resolves this via the
spec so the right path is used automatically.
