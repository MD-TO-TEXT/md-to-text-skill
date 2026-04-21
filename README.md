# md-to-text-skill

Convert one Markdown file into plain text with a runtime-aware launcher.

## Features

- Python implementation (`scripts/md_to_text.py`) with no third-party dependency
- Node implementation (`scripts/md_to_text.js`) with no third-party dependency
- Unified launcher (`scripts/run.js`) that prefers `python3`, then `python`, then `node`
- Clear installation guidance when neither Python nor Node is available

## Usage

```bash
node scripts/run.js <input.md> [--mode readable|minimal|structured] [-o output.txt] [--stdout]
```

Examples:

```bash
node scripts/run.js notes.md
node scripts/run.js notes.md --mode structured
node scripts/run.js notes.md --mode minimal --stdout
node scripts/run.js notes.md -o cleaned.txt
```

### Modes

- `readable` (default): preserve readable paragraph flow
- `minimal`: flatten into compact text
- `structured`: keep heading/list structure without Markdown symbols

## Fallback Behavior

Runtime selection order:

1. `python3`
2. `python`
3. `node`

If none are available, the launcher exits with code `2` and prints:

- Python install link (`python.org`)
- Node install link (`nodejs.org`)
- macOS/Linux/Windows install command examples
- a retry command template

## Development

Run tests:

```bash
python3 -m unittest discover -s tests -p "test_*.py"
```

Static checks:

```bash
python3 -m py_compile scripts/md_to_text.py
node --check scripts/md_to_text.js
node --check scripts/run.js
```

## License

MIT
