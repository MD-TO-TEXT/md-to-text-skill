#!/usr/bin/env node
"use strict";

const path = require("path");
const { spawnSync } = require("child_process");

const CANDIDATES = [
  { command: "python3", script: "md_to_text.py" },
  { command: "python", script: "md_to_text.py" },
  { command: "node", script: "md_to_text.js" },
];

function isRuntimeAvailable(command) {
  const probe = spawnSync(command, ["--version"], { encoding: "utf8" });
  return !probe.error && probe.status === 0;
}

function runWithRuntime(command, scriptName, forwardedArgs) {
  const scriptPath = path.join(__dirname, scriptName);
  const result = spawnSync(command, [scriptPath, ...forwardedArgs], {
    stdio: "inherit",
  });
  if (result.error) {
    console.error(`Error: failed to launch ${command}: ${result.error.message}`);
    return 1;
  }
  return typeof result.status === "number" ? result.status : 1;
}

function printInstallGuidance() {
  console.error("Error: No supported runtime detected.");
  console.error("Install Python or Node.js, then retry.");
  console.error("");
  console.error("Install links:");
  console.error("- Python: https://www.python.org/downloads/");
  console.error("- Node.js: https://nodejs.org/en/download");
  console.error("");
  console.error("Common install commands:");
  console.error("- macOS (Homebrew): brew install python node");
  console.error("- Ubuntu/Debian: sudo apt-get update && sudo apt-get install -y python3 nodejs npm");
  console.error("- Windows (winget): winget install Python.Python.3");
  console.error("- Windows (winget): winget install OpenJS.NodeJS.LTS");
  console.error("");
  console.error("Retry example:");
  console.error("node scripts/run.js <input.md> [--mode readable|minimal|structured] [-o output.txt] [--stdout]");
}

function main(argv) {
  for (const candidate of CANDIDATES) {
    if (!isRuntimeAvailable(candidate.command)) {
      continue;
    }
    return runWithRuntime(candidate.command, candidate.script, argv);
  }

  printInstallGuidance();
  return 2;
}

if (require.main === module) {
  process.exit(main(process.argv.slice(2)));
}

module.exports = {
  isRuntimeAvailable,
  main,
};
