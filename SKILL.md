---
name: md-to-text-skill
description: Convert Markdown files into plain text by removing Markdown syntax while preserving readable content flow. Use when users ask to strip Markdown formatting, clean markdown to text, or export markdown notes/docs into plain .txt output.
---

# Markdown To Text Skill

## Overview

Convert a single Markdown file into plain text output with minimal setup.

## Workflow

1. Choose runtime:
- Prefer Python (`python3`, then `python`).
- Fall back to Node.js if Python is unavailable.
- If both are unavailable, show install guidance.

2. Run the unified launcher:

```bash
node scripts/run.js <input.md> [--mode readable|minimal|structured] [-o output.txt] [--stdout]
```

3. Pick mode:
- `readable` (default): preserve paragraphs for easy reading.
- `minimal`: flatten to compact plain text.
- `structured`: preserve heading/list structure without Markdown symbols.

## Notes

- Scope is single-file conversion in v1.
- By default, write output to `<input-name>.txt` in the same directory.
- Use `--stdout` for terminal output instead of writing a file.
