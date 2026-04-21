#!/usr/bin/env python3
"""Convert one Markdown file into plain text."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

MODES = ("readable", "minimal", "structured")

FRONTMATTER_RE = re.compile(r"\A\uFEFF?---\s*\n.*?\n(?:---|\.\.\.)\s*\n", re.DOTALL)
FENCE_RE = re.compile(r"^\s*(```+|~~~+)")
HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.*)$")
HR_RE = re.compile(r"^\s{0,3}([-*_])(?:\s*\1){2,}\s*$")
BLOCKQUOTE_RE = re.compile(r"^\s*>+\s?")
LIST_RE = re.compile(r"^(\s*)([-+*]|\d+[.)])\s+(.*)$")
TASK_LIST_RE = re.compile(r"^\[(?: |x|X)\]\s+")
TABLE_SEPARATOR_RE = re.compile(r"^\s*\|?(?:\s*:?-+:?\s*\|)+\s*:?-+:?\s*\|?\s*$")

IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
REF_LINK_RE = re.compile(r"\[([^\]]+)\]\[[^\]]*\]")
AUTOLINK_RE = re.compile(r"<((?:https?://|mailto:)[^>]+)>")
INLINE_CODE_RE = re.compile(r"`([^`]+)`")
STRONG_RE = re.compile(r"(\*\*|__)(.*?)\1")
EMPH_RE = re.compile(r"(\*|_)(.*?)\1")
STRIKE_RE = re.compile(r"~~(.*?)~~")
FOOTNOTE_RE = re.compile(r"\[\^[^\]]+\]")
ESCAPE_RE = re.compile(r"\\([\\`*_\[\](){}#+\-.!>])")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Convert Markdown to plain text")
    parser.add_argument("input", help="Input markdown file path")
    parser.add_argument(
        "--mode",
        choices=MODES,
        default="readable",
        help="Output mode (default: readable)",
    )
    parser.add_argument("-o", "--output", help="Output file path")
    parser.add_argument(
        "--stdout",
        action="store_true",
        help="Print to stdout instead of writing output file",
    )
    args = parser.parse_args(argv)
    if args.stdout and args.output:
        parser.error("--stdout cannot be combined with --output")
    return args


def strip_frontmatter(text: str) -> str:
    return FRONTMATTER_RE.sub("", text, count=1)


def clean_inline_markdown(text: str) -> str:
    value = text
    value = IMAGE_RE.sub(lambda m: m.group(1).strip() or m.group(2).strip(), value)
    value = LINK_RE.sub(lambda m: m.group(1).strip() or m.group(2).strip(), value)
    value = REF_LINK_RE.sub(lambda m: m.group(1).strip(), value)
    value = AUTOLINK_RE.sub(lambda m: m.group(1), value)
    value = INLINE_CODE_RE.sub(lambda m: m.group(1), value)
    for _ in range(2):
        value = STRONG_RE.sub(r"\2", value)
        value = EMPH_RE.sub(r"\2", value)
        value = STRIKE_RE.sub(r"\1", value)
    value = FOOTNOTE_RE.sub("", value)
    value = ESCAPE_RE.sub(r"\1", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def parse_non_code_line(line: str, mode: str) -> str | None:
    working = line.rstrip()

    if not working.strip():
        return ""

    if HR_RE.match(working):
        return ""

    heading_match = HEADING_RE.match(working)
    if heading_match:
        level = len(heading_match.group(1))
        text = clean_inline_markdown(heading_match.group(2))
        if not text:
            return ""
        if mode == "structured":
            return f"H{level}: {text}"
        return text

    while BLOCKQUOTE_RE.match(working):
        working = BLOCKQUOTE_RE.sub("", working, count=1)

    stripped = working.strip()
    if "|" in stripped and stripped.count("|") >= 2:
        if TABLE_SEPARATOR_RE.match(stripped):
            return None
        cells = [clean_inline_markdown(cell) for cell in stripped.strip("|").split("|")]
        cells = [cell for cell in cells if cell]
        if not cells:
            return None
        if mode == "structured":
            return " | ".join(cells)
        return " ".join(cells)

    list_match = LIST_RE.match(working)
    if list_match:
        indent_raw = list_match.group(1).replace("\t", "  ")
        body = TASK_LIST_RE.sub("", list_match.group(3), count=1)
        text = clean_inline_markdown(body)
        if not text:
            return None
        if mode == "structured":
            level = max(0, len(indent_raw) // 2)
            return f"{'  ' * level}- {text}"
        return text

    text = clean_inline_markdown(working)
    return text if text else ""


def finalize_lines(lines: list[str], mode: str) -> str:
    if mode == "minimal":
        tokens = [line.strip() for line in lines if line.strip()]
        compact = re.sub(r"\s+", " ", " ".join(tokens)).strip()
        return f"{compact}\n" if compact else ""

    normalized: list[str] = []
    previous_blank = True
    for line in lines:
        stripped = line.rstrip()
        if not stripped:
            if not previous_blank:
                normalized.append("")
            previous_blank = True
            continue
        normalized.append(stripped)
        previous_blank = False

    while normalized and normalized[0] == "":
        normalized.pop(0)
    while normalized and normalized[-1] == "":
        normalized.pop()

    merged = "\n".join(normalized)
    return f"{merged}\n" if merged else ""


def transform_markdown(text: str, mode: str) -> str:
    body = strip_frontmatter(text.replace("\r\n", "\n").replace("\r", "\n"))
    lines = body.split("\n")
    output: list[str] = []
    in_code_fence = False

    for raw_line in lines:
        line = raw_line.rstrip("\n")

        if FENCE_RE.match(line.strip()):
            in_code_fence = not in_code_fence
            continue

        if in_code_fence:
            output.append(line.rstrip())
            continue

        parsed = parse_non_code_line(line, mode)
        if parsed is None:
            continue
        output.append(parsed)

    return finalize_lines(output, mode)


def default_output_path(input_path: Path) -> Path:
    return input_path.with_suffix(".txt")


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    input_path = Path(args.input)
    if not input_path.is_file():
        print(f"Error: input file not found: {input_path}", file=sys.stderr)
        return 1

    try:
        source = input_path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"Error: failed to read input file: {exc}", file=sys.stderr)
        return 1

    result = transform_markdown(source, args.mode)

    if args.stdout:
        sys.stdout.write(result)
        return 0

    output_path = Path(args.output) if args.output else default_output_path(input_path)
    try:
        output_path.write_text(result, encoding="utf-8")
    except OSError as exc:
        print(f"Error: failed to write output file: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
