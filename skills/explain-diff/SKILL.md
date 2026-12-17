---
name: explain-diff
description: Show what changed in files as a visual side-by-side before/after view with a short plain-English explanation of each change and why it was made, instead of a raw git diff. Use whenever the user asks to see, review, or understand what changed, "show me the diff", "what did you change", "walk me through the changes", or wants a readable summary of edits to one or more files, even if they don't say "diff".
---

# explain-diff

A raw git diff shows *what* lines moved but not *why*. This skill produces a standalone HTML page: for each changed file, a side-by-side before/after with each change block paired with a short note explaining the change and its reason. Reviewers get intent, not just text.

## Workflow

1. **Pick the files.** Use the ones the user named; otherwise the files you changed this session (or `git status` / `git diff --name-only` in a repo).
2. **Find the "before" version.** In a git repo the script reads `HEAD` automatically. Outside git, give a `before` path to a saved copy, or `"before_text"` inline. If you edited a file with no snapshot available, say so rather than guessing the original.
3. **Write the notes.** For each meaningful change, write a note anchored to a line number in the *new* file (or, for pure deletions, the old file's line, with `"side": "old"`):
   - `what`: one sentence, plain language, what changed.
   - `why`: one sentence, the reason or effect. Draw this from the conversation (the user's request, the bug being fixed). If the reason isn't known, say what the change achieves instead of inventing motives.
   Keep notes brief; the code is right next to them. A file-level `summary` (1–2 sentences) goes first.
4. **Write a spec JSON** (use the scratchpad/temp dir):
   ```json
   {"title": "Changes: login fix",
    "files": [{"path": "src/auth.py", "summary": "Hardens token expiry handling.",
               "before": "optional/path/to/old/copy",
               "notes": [{"line": 42, "what": "Compare expiry with UTC now.", "why": "Local time caused early logouts across timezones."}]}]}
   ```
5. **Render and open:**
   ```bash
   python3 ~/.claude/skills/explain-diff/scripts/render_diff.py spec.json out.html
   ```
   Then open it for the user (`open out.html` on macOS, or show it in the app's browser pane / file pane). Unchanged context is collapsed; notes not matching a hunk are listed under the file summary so nothing is lost.
6. In chat, give at most a two-line recap and the file location. The page is the deliverable.

## Tips
- Group related hunks under one note by anchoring to the first line; don't annotate trivial whitespace.
- Paths in the spec are relative to the current directory unless absolute.
