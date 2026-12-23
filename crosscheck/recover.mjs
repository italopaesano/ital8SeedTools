// Opens a complete backup, one layer after the other, following only the format specification.
//
//   node recover.mjs <backup> <passwords.json>
//
// The passwords are { "container": "…", "stego": "…", "inner": "…" }. The protected content goes to
// standard output. The name of its entry is the last line on standard error; it is only a label, and
// is never used as a path.
//
// Exit codes: 0 recovered, 1 error, 2 wrong usage, 5 a seed was recovered but fails its own checks.

import { readFileSync } from 'node:fs';
import { openBackup } from './lib.mjs';

const [backupFile, passwordsFile] = process.argv.slice(2);
if (!passwordsFile) {
  console.error('usage: node recover.mjs <backup> <passwords.json>');
  process.exit(2);
}

try {
  const passwords = JSON.parse(readFileSync(passwordsFile, 'utf8'));
  const { name, content, problem } = openBackup(readFileSync(backupFile), passwords);
  process.stdout.write(content);
  if (problem) {
    console.error(`warning: the seed was recovered, but it fails its checks: ${problem}`);
    process.exitCode = 5;
  }
  console.error(name);
} catch (error) {
  console.error(`error: ${error.message}`);
  process.exitCode = 1;
}
