// Computes every vector of docs/05 (Test Vectors v1) and prints them as one JSON object.
//
//   node vectors.mjs [folder with wrap-1.7z, pack-1.7z and pack-2.zip]
//
// Without an argument the project's own `vectors/` folder is used. The two default KDF vectors need
// about 2 GiB of memory each.

import assert from 'node:assert/strict';
import { createCipheriv } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import {
  LABELS, STEGO_KDF, WrongPasswordError,
  buildEnvelope, buildSeedJson, canonicalJson, carrierOrder, decodePng, deriveKey, detectLayer, encodePng,
  extractInnerCode, extractInnerWords, extractSeed, fingerprintOf, gather, hidePayload, hidePayloadVersion1, keyOf,
  openArchive, paritiesOf, parseEnvelope, parseRecipe, revealPayload, sha256, stegoKey, stegoKeyVersion1, stegoLayout,
  valuesOf, wordsFromEntropy,
} from './lib.mjs';

const folder = process.argv[2] ?? join(import.meta.dirname, '..', 'vectors');

const hex = (bytes) => bytes.toString('hex');
const sha256Hex = (bytes) => hex(sha256(bytes));
/** The bytes 00 01 02 … */
const countingBytes = (length) => Buffer.from(Array.from({ length }, (_, index) => index));

// ---------------------------------------------------------------------------------------------
// Common inputs (section 3)
// ---------------------------------------------------------------------------------------------

const PW_INNER = 'abandon ability able about above absent absorb abstract';
const PW_STEGO = 'photo hidden layer test';
const PW_ACCENTS = 'perch\u00e9 cos\u00ec'; // escapes, so that no editor can change the form of the accents
const SALT_1 = countingBytes(16);
const M24 = wordsFromEntropy(Buffer.alloc(32, 0x7f));
const TIME_1 = '2026-12-19T00:00:00Z';
const PROGRAM_1 = { commit: '0'.repeat(40), name: 'ital8-seed-tools', version: '0.0.0' };

assert.equal(hex(Buffer.from(PW_ACCENTS)), '7065726368c3a920636f73c3ac', 'PW_ACCENTS as typed');
assert.equal(hex(Buffer.from(PW_ACCENTS.normalize('NFKD'))), '706572636865cc8120636f7369cc80', 'PW_ACCENTS in NFKD form');

// ---------------------------------------------------------------------------------------------
// Generation (section 4)
// ---------------------------------------------------------------------------------------------

const EMPTY = Buffer.alloc(0);

/** The seven records of SPEC 6.4, in order; `source` is the generator read for G2 and G3. */
const sessionRecords = (source) => [
  'G1-kernel', `G2-${source}`,
  'F1-testo', 'F1-tasti',
  'F3-dadi', 'F3-dadi-virtuali', `G3-${source}`,
];
const PASSWORD_RECORDS = ['G1-kernel', 'G2-hwrng', 'F3-dadi'];

/** The same data everywhere: these vectors test the sum, not the layout of each record. */
const withCountingData = (labels) => labels.map((label) => ({ label, data: countingBytes(32) }));

/** The records of a skipped game stay in the line, empty, and their labels say why (SPEC 6.4). */
const withGamesSkipped = (records) => records.map((record) => (
  record.label.startsWith('F') ? { label: `${record.label}-saltato`, data: EMPTY } : record
));

/** Back to the dice once: records 5 to 7 again, after all the others (SPEC 6.4, R-ACC-2). */
const withMoreDice = (records) => [...records, ...records.slice(4, 7)];

/** The line, its key, then the two seeds that come from it. */
function sessionVector(gathering) {
  const seed12 = extractSeed(gathering, 12);
  const seed24 = extractSeed(gathering, 24);
  return {
    line: hex(gathering.line),
    key: hex(keyOf(gathering)),
    entropy12: hex(seed12.entropy),
    words12: seed12.words,
    entropy24: hex(seed24.entropy),
    words24: seed24.words,
  };
}

function generationVectors() {
  const session = (records) => gather(LABELS.seedGathering, records);
  const played = session(withCountingData(sessionRecords('hwrng')));
  const skipped = session(withGamesSkipped(withCountingData(sessionRecords('kernel'))));
  const moreDice = session(withMoreDice(withCountingData(sessionRecords('hwrng'))));
  const alone = gather(LABELS.passwordGathering, withCountingData(PASSWORD_RECORDS));
  const sessionWords = extractInnerWords(played);
  const aloneWords = extractInnerWords(alone);
  const sessionCode = extractInnerCode(played);
  const aloneCode = extractInnerCode(alone);
  return {
    'GEN-ACC-1': sessionVector(played),
    'GEN-ACC-2': sessionVector(skipped),
    'GEN-ACC-3': sessionVector(moreDice),
    'GEN-PWD-1': { okm: hex(sessionWords.okm), words: sessionWords.words },
    'GEN-PWD-2': { line: hex(alone.line), key: hex(keyOf(alone)), okm: hex(aloneWords.okm), words: aloneWords.words },
    'GEN-PWD-3': { okm: hex(sessionCode.okm), code: sessionCode.code },
    'GEN-PWD-4': { okm: hex(aloneCode.okm), code: aloneCode.code },
  };
}

// ---------------------------------------------------------------------------------------------
// Password stretching (section 5)
// ---------------------------------------------------------------------------------------------

const KDF_A_FAST = { kdf: 'argon2id', params: { memory_kib: 8192, passes: 1, lanes: 1, version: 19 } };

/** `accepted` is the expected key, for the vectors that already had one when this was written. */
const KDF_VECTORS = {
  'KDF-A-FAST': {
    ...KDF_A_FAST,
    password: PW_INNER,
    accepted: '81e41a3ee5a3dfd954cd94b2ca4f0b718fb54f3a4e4b00e075371493c3d8e161',
  },
  'KDF-A-DEF': {
    kdf: 'argon2id',
    params: { memory_kib: 2097152, passes: 1, lanes: 4, version: 19 },
    password: PW_INNER,
    accepted: '2b0e6c9b77d5e6a991c2a24eae85e7291535b108d91f0d7485b6e469023cb350',
  },
  'KDF-S-FAST': {
    kdf: 'scrypt',
    params: { log2_n: 10, r: 8, p: 1 },
    password: PW_INNER,
    accepted: '3a5c0e6dffabe4a4655ff1625a262d90a8c1f11b83453671259208d750cefe83',
  },
  'KDF-S-DEF': {
    kdf: 'scrypt',
    params: { log2_n: 21, r: 8, p: 1 },
    password: PW_INNER,
    accepted: '149085c5e7b2cc640d00afc6d147b9af59afb8d02d748403ddc1e3f48939bf81',
  },
  'KDF-A-NFKD': { ...KDF_A_FAST, password: PW_ACCENTS },
};

function kdfVectors() {
  const keys = {};
  for (const [id, { kdf, params, password, accepted }] of Object.entries(KDF_VECTORS)) {
    keys[id] = hex(deriveKey(kdf, params, password, SALT_1));
    if (accepted) assert.equal(keys[id], accepted, `${id} differs from the accepted value`);
  }
  return keys;
}

// ---------------------------------------------------------------------------------------------
// Files (section 6)
// ---------------------------------------------------------------------------------------------

function envelopeVector() {
  const payload = countingBytes(16);
  const envelope = buildEnvelope({
    format: 1, type: 'wrap-c', created: TIME_1, program: PROGRAM_1, ...KDF_A_FAST, salt: hex(SALT_1), key_encoding: 'hex-lower',
  }, payload);
  assert.deepEqual(parseEnvelope(envelope).archive, payload);
  return { header_length: envelope.readUInt32BE(4), envelope: hex(envelope), sha256: sha256Hex(envelope) };
}

const seedJson1 = buildSeedJson({ words: M24, created: TIME_1, program: PROGRAM_1 });

function wrapVector() {
  const key = deriveKey(KDF_A_FAST.kdf, KDF_A_FAST.params, PW_INNER, SALT_1);
  const { name, content } = openArchive(readFileSync(join(folder, 'wrap-1.7z')), hex(key));
  assert.equal(content.toString('utf8'), seedJson1, 'the content of WRAP-1 differs from SEEDJSON-1');
  return { entry: name, sha256: sha256Hex(content) };
}

/** The outer container takes the password exactly as typed (format, section 8). */
function packVector(file) {
  const archive = readFileSync(join(folder, file));
  const { name, content } = openArchive(archive, PW_ACCENTS);
  let refused = false;
  try {
    openArchive(archive, PW_ACCENTS.normalize('NFKD'));
  } catch (error) {
    if (!(error instanceof WrongPasswordError)) throw error;
    refused = true;
  }
  return { entry: name, sha256: sha256Hex(content), nfkd_rejected: refused };
}

/** An open ZIP: nothing to type, and it must not be taken for an outer container (Format 8.1). */
function openVector(file) {
  const bytes = readFileSync(join(folder, file));
  const { name, content } = openArchive(bytes, '');
  return { entry: name, sha256: sha256Hex(content), open: detectLayer(bytes) === 'open-zip' };
}

function recipeVector() {
  // The hash of each layer is the hash of its type name; the last layer has neither name nor hash.
  const layer = (type, keys) => ({ type, sha256: sha256Hex(type), ...keys });
  const layers = [
    layer('7z-outer', { file: 'backup.7z' }),
    layer('png-lsb-perm', { file: 'foto.png', method: 'lsb-perm', method_version: 1, ...STEGO_KDF }),
    layer('envelope', { file: 'busta.i8st', ...KDF_A_FAST }),
    layer('7z-inner'),
    { type: 'seed-json' },
  ];
  const json = canonicalJson({ recipe: 1, created: TIME_1, program: { ...PROGRAM_1, flake_lock_sha256: '0'.repeat(64) }, layers });

  const markdown = `# Recipe\n\nText for people.\n\n\`\`\`ital8-seed-tools-recipe\n${json}\n\`\`\`\n`;
  assert.deepEqual(parseRecipe(markdown).layers.map(({ type }) => type), layers.map(({ type }) => type));
  return { json, sha256: sha256Hex(json) };
}

// ---------------------------------------------------------------------------------------------
// Steganography (section 7)
// ---------------------------------------------------------------------------------------------

const WIDTH = 80;
const HEIGHT = 50;
const STEGO_PAYLOAD = Buffer.from('I8STtest', 'ascii');

function syntheticCover(withAlpha, width = WIDTH, height = HEIGHT) {
  const samples = [];
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      samples.push((7 * x + 13 * y) % 256, (11 * x + 3 * y) % 256, (x * y) % 256);
      if (withAlpha) samples.push((5 * x + 9 * y) % 256);
    }
  }
  return { width, height, channels: withAlpha ? 4 : 3, pixels: Buffer.from(samples) };
}

/** order[0] … order[count − 1] */
const firstOrder = (key, carrierCount, count) => carrierOrder(key, carrierCount).take(count).toArray();

/** Version 1. Hides the payload, goes through a real PNG file, and only then reads back. */
function stegoVector(cover) {
  const stego = decodePng(encodePng(hidePayloadVersion1(cover, STEGO_PAYLOAD, PW_STEGO)));
  const { salt, key } = stegoKeyVersion1(cover, PW_STEGO);
  assert.deepEqual(stegoKeyVersion1(stego, PW_STEGO).salt, salt, 'embedding changed the salt');
  const keystream4 = createCipheriv('chacha20', key, Buffer.alloc(16)).update(Buffer.alloc(4));
  const values = {
    salt: hex(salt),
    key: hex(key),
    keystream4: hex(keystream4),
    first_word: keystream4.readUInt32BE(0),
    order: firstOrder(key, WIDTH * HEIGHT * 3, 16),
    stego_sha256: sha256Hex(valuesOf(stego)),
    payload: revealPayload(stego, PW_STEGO).toString('latin1'),
  };
  return { stego, values };
}

/** Version 2. The image is changed in a way that can be done again on paper. */
function stegoVector2(width, height) {
  const cover = syntheticCover(false, width, height);
  const { salt, key } = stegoKey(cover, PW_STEGO);
  const { mask, shares } = stegoLayout(cover, key);
  const { image, changed } = hidePayload(cover, STEGO_PAYLOAD, PW_STEGO);
  const stego = decodePng(encodePng(image));
  assert.deepEqual(stegoKey(stego, PW_STEGO).salt, salt, 'embedding changed the salt');
  return {
    salt: hex(salt),
    key: hex(key),
    mask: hex(mask),
    shares: [...shares.entries()].filter(([, bit]) => bit >= 0).slice(0, 8),
    parities: hex(paritiesOf(cover, shares, mask.length)),
    changed,
    stego_sha256: sha256Hex(valuesOf(stego)),
    payload: revealPayload(stego, PW_STEGO).toString('latin1'),
    wrong_password_rejected: isRejected(stego, 'wrong password'),
  };
}

/** STEGO-2: the same image, read with another password. */
function isRejected(image, password) {
  try {
    revealPayload(image, password);
    return false;
  } catch (error) {
    if (error instanceof WrongPasswordError) return true;
    throw error;
  }
}

const alphaOf = (image) => image.pixels.filter((_, index) => index % 4 === 3);

const stego1 = stegoVector(syntheticCover(false));
const coverWithAlpha = syntheticCover(true);
const stego3 = stegoVector(coverWithAlpha);

/** The shuffle alone: here the bytes 00 01 … 1f are the ChaCha20 key itself. */
const ORDER_KEY = countingBytes(32);

console.log(JSON.stringify({
  ...generationVectors(),
  KDF: kdfVectors(),
  'ENV-1': envelopeVector(),
  'SEEDJSON-1': { json: seedJson1, sha256: sha256Hex(seedJson1), fingerprint: fingerprintOf(M24) },
  'WRAP-1': wrapVector(),
  'PACK-1': packVector('pack-1.7z'),
  'PACK-2': packVector('pack-2.zip'),
  'PACK-3': openVector('open-1.zip'),
  'RECIPE-1': recipeVector(),
  'STEGO-1': { ...stego1.values, wrong_password_rejected: isRejected(stego1.stego, 'wrong password') },
  'STEGO-3': { ...stego3.values, alpha_unchanged: alphaOf(stego3.stego).equals(alphaOf(coverWithAlpha)) },
  'STEGO-4': { key: hex(stegoKeyVersion1(syntheticCover(false), PW_ACCENTS).key) },
  'STEGO-5': stegoVector2(150, 130),
  'ORDER-1': firstOrder(ORDER_KEY, 40, 40),
  'ORDER-2': firstOrder(ORDER_KEY, 3_000_000_000, 8),
}, null, 2));
