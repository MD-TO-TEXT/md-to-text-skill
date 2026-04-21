#!/usr/bin/env node
"use strict";

const fs = require("fs");
const path = require("path");

const MODES = new Set(["readable", "minimal", "structured"]);

function parseArgs(argv) {
  const options = {
    input: null,
    mode: "readable",
    output: null,
    stdout: false,
  };

  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    if (arg === "--mode") {
      const mode = argv[index + 1];
      if (!mode || mode.startsWith("-")) {
        throw new Error("Missing value for --mode");
      }
      options.mode = mode;
      index += 1;
      continue;
    }
    if (arg === "-o" || arg === "--output") {
      const output = argv[index + 1];
      if (!output || output.startsWith("-")) {
        throw new Error(`Missing value for ${arg}`);
      }
      options.output = output;
      index += 1;
      continue;
    }
    if (arg === "--stdout") {
      options.stdout = true;
      continue;
    }
    if (arg.startsWith("-")) {
      throw new Error(`Unknown option: ${arg}`);
    }
    if (options.input !== null) {
      throw new Error("Only one input file is supported");
    }
    options.input = arg;
  }

  if (!options.input) {
    throw new Error("Missing input markdown file path");
  }
  if (!MODES.has(options.mode)) {
    throw new Error("Invalid --mode. Use readable|minimal|structured");
  }
  if (options.stdout && options.output) {
    throw new Error("--stdout cannot be combined with --output");
  }

  return options;
}

function stripFrontmatter(text) {
  return text.replace(/^\uFEFF?---\s*\n[\s\S]*?\n(?:---|\.\.\.)\s*\n/, "");
}

function cleanInlineMarkdown(text) {
  let value = text;
  value = value.replace(/!\[([^\]]*)\]\(([^)]+)\)/g, (_, alt, url) => {
    const fallback = (url || "").trim();
    const preferred = (alt || "").trim();
    return preferred || fallback;
  });
  value = value.replace(/\[([^\]]+)\]\(([^)]+)\)/g, (_, label, url) => {
    const fallback = (url || "").trim();
    const preferred = (label || "").trim();
    return preferred || fallback;
  });
  value = value.replace(/\[([^\]]+)\]\[[^\]]*\]/g, "$1");
  value = value.replace(/<((?:https?:\/\/|mailto:)[^>]+)>/g, "$1");
  value = value.replace(/`([^`]+)`/g, "$1");
  for (let i = 0; i < 2; i += 1) {
    value = value.replace(/(\*\*|__)(.*?)\1/g, "$2");
    value = value.replace(/(\*|_)(.*?)\1/g, "$2");
    value = value.replace(/~~(.*?)~~/g, "$1");
  }
  value = value.replace(/\[\^[^\]]+\]/g, "");
  value = value.replace(/\\([\\`*_\[\](){}#+\-.!>])/g, "$1");
  value = value.replace(/\s+/g, " ").trim();
  return value;
}

function parseNonCodeLine(line, mode) {
  let working = line.replace(/\s+$/g, "");
  if (!working.trim()) {
    return "";
  }
  if (/^\s{0,3}([-*_])(?:\s*\1){2,}\s*$/.test(working)) {
    return "";
  }

  const headingMatch = working.match(/^\s{0,3}(#{1,6})\s+(.*)$/);
  if (headingMatch) {
    const level = headingMatch[1].length;
    const text = cleanInlineMarkdown(headingMatch[2]);
    if (!text) {
      return "";
    }
    return mode === "structured" ? `H${level}: ${text}` : text;
  }

  while (/^\s*>+\s?/.test(working)) {
    working = working.replace(/^\s*>+\s?/, "");
  }

  const stripped = working.trim();
  if (stripped.includes("|") && (stripped.match(/\|/g) || []).length >= 2) {
    if (/^\s*\|?(?:\s*:?-+:?\s*\|)+\s*:?-+:?\s*\|?\s*$/.test(stripped)) {
      return null;
    }
    const cells = stripped
      .replace(/^\|/, "")
      .replace(/\|$/, "")
      .split("|")
      .map((cell) => cleanInlineMarkdown(cell))
      .filter((cell) => cell.length > 0);
    if (cells.length === 0) {
      return null;
    }
    return mode === "structured" ? cells.join(" | ") : cells.join(" ");
  }

  const listMatch = working.match(/^(\s*)([-+*]|\d+[.)])\s+(.*)$/);
  if (listMatch) {
    const indent = listMatch[1].replace(/\t/g, "  ");
    const body = listMatch[3].replace(/^\[(?: |x|X)\]\s+/, "");
    const text = cleanInlineMarkdown(body);
    if (!text) {
      return null;
    }
    if (mode === "structured") {
      const level = Math.max(0, Math.floor(indent.length / 2));
      return `${"  ".repeat(level)}- ${text}`;
    }
    return text;
  }

  const plain = cleanInlineMarkdown(working);
  return plain || "";
}

function finalizeLines(lines, mode) {
  if (mode === "minimal") {
    const compact = lines
      .map((line) => line.trim())
      .filter((line) => line.length > 0)
      .join(" ")
      .replace(/\s+/g, " ")
      .trim();
    return compact ? `${compact}\n` : "";
  }

  const normalized = [];
  let previousBlank = true;
  for (const line of lines) {
    const stripped = line.replace(/\s+$/g, "");
    if (!stripped) {
      if (!previousBlank) {
        normalized.push("");
      }
      previousBlank = true;
      continue;
    }
    normalized.push(stripped);
    previousBlank = false;
  }

  while (normalized.length > 0 && normalized[0] === "") {
    normalized.shift();
  }
  while (normalized.length > 0 && normalized[normalized.length - 1] === "") {
    normalized.pop();
  }

  const merged = normalized.join("\n");
  return merged ? `${merged}\n` : "";
}

function transformMarkdown(text, mode) {
  const body = stripFrontmatter(text.replace(/\r\n/g, "\n").replace(/\r/g, "\n"));
  const lines = body.split("\n");
  const output = [];
  let inCodeFence = false;

  for (const rawLine of lines) {
    const line = rawLine.replace(/\n/g, "");
    if (/^\s*(```+|~~~+)/.test(line.trim())) {
      inCodeFence = !inCodeFence;
      continue;
    }
    if (inCodeFence) {
      output.push(line.replace(/\s+$/g, ""));
      continue;
    }
    const parsed = parseNonCodeLine(line, mode);
    if (parsed === null) {
      continue;
    }
    output.push(parsed);
  }

  return finalizeLines(output, mode);
}

function defaultOutputPath(inputPath) {
  const parsed = path.parse(inputPath);
  return path.join(parsed.dir, `${parsed.name}.txt`);
}

function main(argv) {
  let options;
  try {
    options = parseArgs(argv);
  } catch (error) {
    console.error(`Error: ${error.message}`);
    return 1;
  }

  if (!fs.existsSync(options.input) || !fs.statSync(options.input).isFile()) {
    console.error(`Error: input file not found: ${options.input}`);
    return 1;
  }

  let source;
  try {
    source = fs.readFileSync(options.input, "utf8");
  } catch (error) {
    console.error(`Error: failed to read input file: ${error.message}`);
    return 1;
  }

  const result = transformMarkdown(source, options.mode);

  if (options.stdout) {
    process.stdout.write(result);
    return 0;
  }

  const outputPath = options.output || defaultOutputPath(options.input);
  try {
    fs.writeFileSync(outputPath, result, "utf8");
  } catch (error) {
    console.error(`Error: failed to write output file: ${error.message}`);
    return 1;
  }

  return 0;
}

if (require.main === module) {
  process.exit(main(process.argv.slice(2)));
}

module.exports = {
  cleanInlineMarkdown,
  parseNonCodeLine,
  transformMarkdown,
};
