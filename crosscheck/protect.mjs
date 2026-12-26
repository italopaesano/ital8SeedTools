// Wraps a file in an envelope and hides the envelope in a PNG image.
//
//   node protect.mjs <content-file> <entry-name> <cover.png> <passwords.json> <out.png>
//
// Of the passwords only "stego" and "inner" are used. The KDF parameters are the small ones of the
// test vectors: for tests only, never for a real seed.

import { randomBytes } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { buildEnvelope, checkEntry, createInnerArchive, decodePng, deriveKey, encodePng, hidePayload, openBackup } from './lib.mjs';
import packageJson from './package.json' with { type: 'json' };

// Format 11: a writer that is not the project's own program uses its own name.
const PROGRAM = { name: packageJson.name, version: packageJson.version, commit: 'unknown' };
const KDF = { kdf: 'argon2id', params: { memory_kib: 8192, passes: 1, lanes: 1, version: 19 } };

const [contentFile, entryName, coverFile, passwordsFile, outFile] = process.argv.slice(2);
if (!outFile) {
  console.error('usage: node protect.mjs <content-file> <entry-name> <cover.png> <passwords.json> <out.png>');
  process.exit(2);
}

try {
  const content = readFileSync(contentFile);
  const passwords = JSON.parse(readFileSync(passwordsFile, 'utf8'));
  checkEntry(entryName, content);

  const salt = randomBytes(16);
  const key = deriveKey(KDF.kdf, KDF.params, passwords.inner, salt);
  const archive = createInnerArchive(contentFile, entryName, key.toString('hex'));
  const envelope = buildEnvelope({
    format: 1,
    type: 'wrap-c',
    created: new Date().toISOString().replace(/\.\d+Z$/, 'Z'),
    program: PROGRAM,
    ...KDF,
    salt: salt.toString('hex'),
    key_encoding: 'hex-lower',
  }, archive);

  const image = encodePng(hidePayload(decodePng(readFileSync(coverFile)), envelope, passwords.stego).image);

  // A protection that was never opened is not a protection: read the result back before writing it.
  const entry = openBackup(image, passwords);
  if (entry.name !== entryName || !entry.content.equals(content)) throw new Error('the result does not read back like the original');

  writeFileSync(outFile, image, { flag: 'wx' }); // never overwrites a file
  console.error(`envelope of ${envelope.length} bytes hidden in ${outFile}, read back without differences`);
} catch (error) {
  console.error(`error: ${error.message}`);
  process.exitCode = 1;
}
