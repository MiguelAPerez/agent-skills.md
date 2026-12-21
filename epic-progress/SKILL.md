---
name: epic-progress
description: Draw an epic's or plan's progress as a visual progress bar in the chat, with each step's state taken from its issues and PRs. Use when the user asks for epic progress, a progress bar, "where are we on the epic", "how far along are we", "show the board/visual again", or types /epic-progress with an issue number or link. Works for any numbered list of steps, with or without a git server. Also keeps the coordinating chat's title showing the same bar, e.g. "No server #1309 ■■■■▣□□□□□□□ 4/12".
---

# Epic progress

Draws one card in the chat: a tile for each state, a segmented bar for each group of steps, and a row for each step. The template is fixed. Only the data changes.

Arguments: an issue number or link (`/epic-progress 1309`). With none, use the epic this conversation is about. If there is none, look for open issues labelled EPIC in the current repository, and ask only if several could be meant.

## 1. Get the facts, fresh every time

Never reuse states from earlier in the conversation: PRs merge and checks finish in between.

1. Read the epic's body. Its step table gives the order, the titles, the groups and what each step needs first. On Gitea use `issue_read` (see the `working-with-gitea` skill); on GitHub use `gh`.
2. For each step with a sub-issue, read the sub-issue's state and find its PR ("Closes #N" in an open PR, or the one that closed it). Read PRs and statuses in parallel.
3. Read the PR: merged, draft, and the result of its checks.

## 2. Give each step one state

| State | When |
|---|---|
| `merged` | Its PR is merged, or its issue was closed as done |
| `review` | Its PR is open and not a draft |
| `draft` | Its PR is a draft |
| `doing` | Someone or a session is working on it and there is no PR yet |
| `todo` | None of these |

- Built isn't merged. Never count a draft or an open PR as done.
- Never invent a percentage. Count steps.
- `note` is the one thing that matters next, in at most 6 words: "UI suite running", "Security review to do", "Waits for 2, 4 and 5". For `todo`, name the steps it waits for that aren't merged yet. If it waits for nothing, write "Ready to start".
- `url` is the step's PR, else its issue. Leave it out when there is neither.

## 3. Draw it

Call the `visualize` server's `read_me` (module `data_viz`) if it hasn't been called in this conversation, then `show_widget` with the code below. Replace only the `D` object and the sentence in the `h2`. Everything goes in as text, so titles from issues are safe, but write `<` as `\u003c` inside the JSON so a title can't close the script.

```html
<h2 class="sr-only">SUMMARY: how many steps are merged, in a PR and not started.</h2>
<style>
#ep .tiles{display:flex;flex-wrap:wrap;gap:12px;padding:8px 0 16px}
#ep .tile{flex:1;min-width:108px;border-radius:var(--radius);padding:12px;font-size:13px}
#ep .tile div{font-size:24px;font-weight:500}
#ep .head{display:flex;justify-content:space-between;gap:12px;font-size:14px}
#ep .bar{display:flex;gap:2px;margin:8px 0 12px}
#ep .bar span{flex:1;height:20px;box-sizing:border-box;border:0.5px solid var(--border);border-radius:4px;display:flex;align-items:center;justify-content:center;font-size:12px}
#ep .row{display:grid;grid-template-columns:24px 20px minmax(0,1.2fr) minmax(0,1fr);gap:8px;padding:6px 0;border-top:0.5px solid var(--border);font-size:14px;line-height:1.5}
#ep .sub{color:var(--text-secondary)}
#ep section+section{margin-top:24px}
</style>
<div id="ep"></div>
<script>
const D = {
  "groups": [
    { "title": "Group title", "steps": [
      { "n": "1", "title": "Step title", "state": "draft", "note": "UI suite running", "url": "https://example.com/pulls/1" },
      { "n": "2", "title": "Step title", "state": "todo", "note": "Waits for 1" }
    ] }
  ]
};
const S = {
  merged: ['Merged', 'check', 'success'],
  review: ['In review', 'git-pull-request', 'accent'],
  draft: ['Built, in a draft PR', 'git-pull-request-draft', 'accent'],
  doing: ['Being built', 'hammer', 'warning'],
  todo: ['Not started', 'circle-dashed', null]
};
const root = document.getElementById('ep');
const add = (parent, tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  parent.append(e);
  return e;
};
const icon = (parent, name) => add(parent, 'i', 'ti ti-' + name).setAttribute('aria-hidden', 'true');
const tint = (e, c) => {
  e.style.background = c ? `var(--bg-${c})` : 'var(--bg-neutral)';
  e.style.color = c ? `var(--text-${c})` : 'var(--text-secondary)';
};
const all = D.groups.flatMap(g => g.steps);
const count = (steps, k) => steps.filter(s => s.state === k).length;
const tiles = add(root, 'div', 'tiles');
for (const [k, [label, ic, c]] of Object.entries(S)) {
  if (k !== 'merged' && !count(all, k)) continue;
  const t = add(tiles, 'div', 'tile');
  tint(t, k === 'merged' && !count(all, k) ? null : c);
  icon(t, ic);
  t.append(' ' + label);
  add(t, 'div', '', `${count(all, k)} of ${all.length}`);
}
for (const g of D.groups) {
  const sec = add(root, 'section');
  const head = add(sec, 'div', 'head');
  add(head, 'span', '', g.title).style.fontWeight = 500;
  add(head, 'span', 'sub', `${count(g.steps, 'merged')} of ${g.steps.length} merged`);
  const bar = add(sec, 'div', 'bar');
  bar.setAttribute('role', 'img');
  bar.setAttribute('aria-label', g.steps.map(s => `Step ${s.n}: ${S[s.state][0]}`).join(', '));
  for (const s of g.steps) {
    const [label, ic, c] = S[s.state];
    tint(add(bar, 'span', '', s.n), c);
    const row = add(sec, 'div', 'row');
    add(row, 'span', 'sub', s.n);
    const mark = add(row, 'span');
    mark.title = label;
    if (c) mark.style.color = `var(--text-${c})`;
    icon(mark, ic);
    const title = add(row, 'span');
    const link = /^https:\/\//.test(s.url || '') ? add(title, 'a', '', s.title) : null;
    if (link) link.href = s.url; else title.textContent = s.title;
    add(row, 'span', 'sub', s.note || label);
  }
}
</script>
```

With no `show_widget` tool in the session, write the same facts as text: one line per group such as `■■▣▣□□□□ 2 merged, 2 in a PR, 4 to do` (the symbols in section 5), then a table of the steps.

## 4. Say what it means

Under the drawing, write two or three sentences at most: the headline count, what is blocking the most steps, and the next thing to do. Don't repeat the rows. If a state couldn't be read, say which one instead of guessing.

## 5. Put the bar in the chat's title

The chat that coordinates the epic carries a one-line bar in its title, so its state shows in the sidebar. Every chat that uses this skill writes it the same way:

```
<name> #<number> <bar> <merged>/<total>
<name> <bar> <merged>/<total>              (a plan with no issue)
```

For example: `No server #1309 ■■■■▣□□□□□□□ 4/12`.

- **`<name>`:** the epic in at most three words, from its title. No "Epic" and no colon.
- **`#<number>`:** the epic's issue number. Leave it out, with its space, when the plan has no issue.
- **`<bar>`:** one symbol per step, in step order, every group included, with no spaces:
  - `■` merged
  - `▣` in a PR: `review` or `draft`
  - `□` anything else: `doing` or `todo`
- **`<merged>/<total>`:** the count of `■` over the number of steps.

Set it with `set_session_title` on `"self"`:
- whenever this skill runs in the coordinating chat;
- in the same turn a step's PR opens, merges, or closes without merging (its `▣` goes back to `□`), even when no drawing was asked for.

Rename only the chat that coordinates this epic. Never rename another session, or a chat about something else that merely looked at this epic's progress.
