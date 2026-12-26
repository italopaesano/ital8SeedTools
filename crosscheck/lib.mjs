// Implementation B of the ital8 seed tools format, version 1.
//
// A second implementation, written only from the project's documents and never from its program, to
// check that the documents are enough and to confirm the test vectors. In the comments "Format" is
// docs/03 (format specification) and "SPEC" is SPEC.md.
//
// Failures are reported by throwing: WrongPasswordError when a layer does not open, a plain Error
// for everything else. Only a recovered seed that fails its own checks is still returned.

import { spawnSync } from 'node:child_process';
import { argon2Sync, createCipheriv, createECDH, createHash, createHmac, hkdfSync, scryptSync } from 'node:crypto';
import { closeSync, mkdtempSync, openSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { crc32, deflateSync, inflateSync } from 'node:zlib';
import { entropyToMnemonic, mnemonicToSeedSync, validateMnemonic } from '@scure/bip39';
import { wordlist } from '@scure/bip39/wordlists/english.js';

/** A wrong password and damaged data cannot be told apart, so they share one error. */
export class WrongPasswordError extends Error {}

// ---------------------------------------------------------------------------------------------
// Fixed names (Format 11, SPEC 2) and leading bytes (Format 3)
// ---------------------------------------------------------------------------------------------

/**
 * Labels of the generation. No file contains them, so they are numbered apart from the format: "v4"
 * does not mean a fourth version of the files (SPEC 2).
 */
export const LABELS = {
  seedGathering: 'ital8-seed-tools/v4/seed',
  passwordGathering: 'ital8-seed-tools/v4/password',
  seedPurpose: { 12: 'ital8-seed-tools/v4/bip39/12', 24: 'ital8-seed-tools/v4/bip39/24' },
  wordsPurpose: 'ital8-seed-tools/v4/password/words',
  codePurpose: 'ital8-seed-tools/v4/password/code',
};

const CODE_CHARACTERS = '0123456789abcdefghjkmnpqrstvwxyz'; // SPEC 7.1.1: without i, l, o and u

const RECIPE_INFO_STRING = 'ital8-seed-tools-recipe';
const SEED_ENTRY_NAME = 'seed.json';

const LEADING_BYTES = {
  '7z': Buffer.from('377abcaf271c', 'hex'),
  zip: Buffer.from('504b0304', 'hex'),
  png: Buffer.from('89504e470d0a1a0a', 'hex'),
  envelope: Buffer.from('I8ST', 'ascii'),
};

/** An open ZIP ends with its comment, preceded by the length of the comment, little-endian (Format 8.1). */
const OPEN_ZIP_END = Buffer.from('040049385354', 'hex');

/** Name of the layer that starts with these bytes, or null. */
export function detectLayer(bytes) {
  for (const [name, leading] of Object.entries(LEADING_BYTES)) {
    if (!bytes.subarray(0, leading.length).equals(leading)) continue;
    return name === 'zip' && bytes.subarray(-OPEN_ZIP_END.length).equals(OPEN_ZIP_END) ? 'open-zip' : name;
  }
  return null;
}

// ---------------------------------------------------------------------------------------------
// Bytes, integers and hashes. Every integer is unsigned and big-endian (Format 2).
// ---------------------------------------------------------------------------------------------

function uint32(value) {
  const bytes = Buffer.alloc(4);
  bytes.writeUInt32BE(value);
  return bytes;
}

function uint64(value) {
  const bytes = Buffer.alloc(8);
  bytes.writeBigUInt64BE(BigInt(value));
  return bytes;
}

const isIntegerBetween = (value, low, high) => Number.isInteger(value) && value >= low && value <= high;

export const sha256 = (bytes) => createHash('sha256').update(bytes).digest();
const hmacSha256 = (key, message) => createHmac('sha256', key).update(message).digest();

// ---------------------------------------------------------------------------------------------
// Gathering of the sources (SPEC 6.4)
// ---------------------------------------------------------------------------------------------

/** Label length (1 byte), ASCII label, data length (8 bytes), data. */
export function encodeRecord(label, data) {
  const labelBytes = Buffer.from(label, 'ascii');
  if (labelBytes.length > 255) throw new Error('record label longer than 255 bytes');
  return Buffer.concat([Buffer.from([labelBytes.length]), labelBytes, uint64(data.length), data]);
}

/** The records in a line, whole and in order. `label` is that of a session, or of the password alone (SPEC 7.1.1). */
export function gather(label, records) {
  const line = Buffer.concat(records.map((record) => encodeRecord(record.label, record.data)));
  return { label, line };
}

/** What the line becomes. Only the vectors need it: the results below come from the line itself. */
export const keyOf = ({ label, line }) => hmacSha256(label, line);

// ---------------------------------------------------------------------------------------------
// Extraction: seed words (SPEC 6.5) and inner password (SPEC 7.1.1)
// ---------------------------------------------------------------------------------------------

/** HKDF-SHA-256 (RFC 5869), both halves together, as node:crypto offers it: nothing of it is written here. */
const draw = ({ label, line }, purpose, length) => Buffer.from(hkdfSync('sha256', line, label, purpose, length));

/**
 * Each length has its own purpose, so that knowing one seed says nothing about the other: this is why
 * the number of words can be chosen last, and changed (SPEC 6.5, R-EST-0).
 */
export function extractSeed(gathering, wordCount) {
  if (wordCount !== 12 && wordCount !== 24) throw new Error('a seed has 12 or 24 words');
  const entropy = draw(gathering, LABELS.seedPurpose[wordCount], wordCount === 12 ? 16 : 32);
  return { entropy, words: wordsFromEntropy(entropy) };
}

/** BIP39 mnemonic, checksum included, in English words joined by single spaces. */
export const wordsFromEntropy = (entropy) => entropyToMnemonic(entropy, wordlist);

const bitString = (bytes) => [...bytes].map((byte) => byte.toString(2).padStart(8, '0')).join('');

/** Eight words: 11 bytes, read from the most significant bit as 8 word indexes of 11 bits. No checksum. */
export function extractInnerWords(gathering) {
  const okm = draw(gathering, LABELS.wordsPurpose, 11);
  const words = bitString(okm).match(/.{11}/g).map((group) => wordlist[parseInt(group, 2)]);
  return { okm, words: words.join(' ') };
}

/** Code: 12 bytes, of which the first 90 bits are 18 characters of 5 bits; the last 6 bits are dropped. */
export function extractInnerCode(gathering) {
  const okm = draw(gathering, LABELS.codePurpose, 12);
  const groups = bitString(okm).slice(0, 90).match(/.{5}/g);
  return { okm, code: groups.map((group) => CODE_CHARACTERS[parseInt(group, 2)]).join('') };
}

// ---------------------------------------------------------------------------------------------
// BIP32 fingerprint of the master key, without passphrase (Format 6)
// ---------------------------------------------------------------------------------------------

/** First 4 bytes of RIPEMD-160(SHA-256(compressed master public key)), as hex. */
export function fingerprintOf(words) {
  const seed = mnemonicToSeedSync(words);
  const masterPrivateKey = createHmac('sha512', 'Bitcoin seed').update(seed).digest().subarray(0, 32);
  const curve = createECDH('secp256k1');
  curve.setPrivateKey(masterPrivateKey);
  const publicKey = curve.getPublicKey(null, 'compressed');
  return createHash('ripemd160').update(sha256(publicKey)).digest('hex').slice(0, 8);
}

// ---------------------------------------------------------------------------------------------
// Password stretching (Format 5, limits in Format 4)
// ---------------------------------------------------------------------------------------------

const MAX_KDF_MEMORY = 4 * 1024 ** 3;

/** Every key must be present: the defaults of Format 5 are for writers, never assumed by readers. */
function checkKdf(kdf, params) {
  function check(name, highest) {
    if (!isIntegerBetween(params?.[name], 1, highest)) throw new Error(`KDF parameter missing or out of range: ${name}`);
  }
  if (kdf === 'argon2id') {
    check('memory_kib', MAX_KDF_MEMORY / 1024);
    check('passes', 64);
    check('lanes', 64);
    if (params.version !== 19) throw new Error('KDF parameter missing or wrong: version must be 19');
  } else if (kdf === 'scrypt') {
    check('log2_n', Infinity);
    check('r', Infinity);
    check('p', 64);
    if (128 * params.r * 2 ** params.log2_n > MAX_KDF_MEMORY) throw new Error('scrypt would need more than 4 GiB of memory');
  } else {
    throw new Error(`unknown KDF: ${kdf}`);
  }
}

/** The 32-byte key of a password: UTF-8 of its NFKD form, then the KDF. */
export function deriveKey(kdf, params, password, salt) {
  checkKdf(kdf, params);
  const passwordBytes = Buffer.from(password.normalize('NFKD'), 'utf8');
  if (kdf === 'argon2id') {
    return argon2Sync('argon2id', {
      message: passwordBytes,
      nonce: salt,
      memory: params.memory_kib,
      passes: params.passes,
      parallelism: params.lanes,
      tagLength: 32,
    });
  }
  const { log2_n, r, p } = params;
  // OpenSSL counts its working buffers too, not only the 128 × r × N bytes of the main table.
  const maxmem = 128 * r * (2 ** log2_n + p + 2);
  return scryptSync(passwordBytes, salt, 32, { N: 2 ** log2_n, r, p, maxmem });
}

// ---------------------------------------------------------------------------------------------
// JSON (Format 2)
// ---------------------------------------------------------------------------------------------

/** UTF-8 bytes sort like Unicode code points; the default JavaScript order does not. */
const byCodePoint = (a, b) => Buffer.compare(Buffer.from(a, 'utf8'), Buffer.from(b, 'utf8'));

/**
 * Keys sorted at every level and no spaces. JSON.stringify escapes exactly the characters listed in
 * Format 2, as long as strings with half a surrogate pair are refused: they have no UTF-8 form.
 */
export function canonicalJson(value) {
  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(',')}]`;
  if (value !== null && typeof value === 'object') {
    const members = Object.keys(value).sort(byCodePoint)
      .map((key) => `${JSON.stringify(key)}:${canonicalJson(value[key])}`);
    return `{${members.join(',')}}`;
  }
  const allowed = typeof value === 'string' ? value.isWellFormed() : typeof value === 'boolean' || Number.isSafeInteger(value);
  if (!allowed) throw new Error(`value with no canonical form in this format: ${value}`);
  return JSON.stringify(value);
}

function parseJsonObject(bytes, what) {
  let value;
  try {
    value = JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(bytes));
  } catch {
    throw new Error(`${what} is not valid JSON in UTF-8`);
  }
  if (value === null || typeof value !== 'object' || Array.isArray(value)) throw new Error(`${what} is not a JSON object`);
  return value;
}

/** Every structure carries an integer version; 1 is the only one so far (Format 10). */
function checkVersion(version, what) {
  if (!isIntegerBetween(version, 1, Infinity)) throw new Error(`${what}: missing or invalid version`);
  if (version > 1) throw new Error(`${what}: version ${version} is newer than this program`);
}

// ---------------------------------------------------------------------------------------------
// Envelope (Format 4)
// ---------------------------------------------------------------------------------------------

/** `payload_length` is filled in here; every other key comes from the caller. */
export function buildEnvelope(header, archive) {
  const headerBytes = Buffer.from(canonicalJson({ ...header, payload_length: archive.length }), 'utf8');
  return Buffer.concat([LEADING_BYTES.envelope, uint32(headerBytes.length), headerBytes, archive]);
}

export function parseEnvelope(bytes) {
  if (detectLayer(bytes) !== 'envelope' || bytes.length < 8) throw new Error('not an envelope');
  const headerEnd = 8 + bytes.readUInt32BE(4);
  if (headerEnd > bytes.length) throw new Error('truncated envelope');

  const header = parseJsonObject(bytes.subarray(8, headerEnd), 'the envelope header');
  checkVersion(header.format, 'envelope');
  if (header.type !== 'wrap-c') throw new Error(`unknown envelope type: ${header.type}`);
  if (header.key_encoding !== 'hex-lower') throw new Error(`unknown key encoding: ${header.key_encoding}`);
  if (!/^[0-9a-f]{32}$/.test(header.salt)) throw new Error('the salt must be 16 bytes in lowercase hex');
  checkKdf(header.kdf, header.params);

  const archive = bytes.subarray(headerEnd);
  if (archive.length !== header.payload_length) throw new Error('the archive is not as long as the header says');
  return { header, archive };
}

/**
 * Envelope and inner archive together: returns the protected { name, content, problem }. `problem` is
 * null, or what is wrong with a seed that fails its checks: it is still returned, because it may be
 * the only copy left (Format 6).
 */
export function openEnvelope(bytes, password) {
  const { header, archive } = parseEnvelope(bytes);
  if (detectLayer(archive) !== '7z') throw new Error('the inner archive is not a 7z file');
  const key = deriveKey(header.kdf, header.params, password, Buffer.from(header.salt, 'hex'));
  return examine(openArchive(archive, key.toString('hex')));
}

/** The content, and what is wrong with it if it is a seed that fails its checks. */
function examine({ name, content }) {
  let problem = null;
  if (name === SEED_ENTRY_NAME) {
    try {
      checkSeedJson(content);
    } catch (error) {
      problem = error.message;
    }
  }
  return { name, content, problem };
}

// ---------------------------------------------------------------------------------------------
// seed.json (Format 6)
// ---------------------------------------------------------------------------------------------

/** `words` is the mnemonic as one string. Returns the canonical JSON as text. */
export function buildSeedJson({ words, created, program }) {
  const list = words.split(' ');
  return canonicalJson({
    format: 1,
    wordlist: 'bip39-english',
    word_count: list.length,
    words: list,
    created,
    program,
    fingerprint: fingerprintOf(words),
  });
}

/** Throws unless the bytes are a valid seed.json, checksum and fingerprint included. */
export function checkSeedJson(bytes) {
  const seed = parseJsonObject(bytes, SEED_ENTRY_NAME);
  checkVersion(seed.format, SEED_ENTRY_NAME);
  if (seed.wordlist !== 'bip39-english') throw new Error(`unknown word list: ${seed.wordlist}`);
  if (seed.word_count !== 12 && seed.word_count !== 24) throw new Error('word_count must be 12 or 24');
  if (!Array.isArray(seed.words) || seed.words.length !== seed.word_count) throw new Error('word_count does not match the words');
  const words = seed.words.join(' ');
  if (!validateMnemonic(words, wordlist)) throw new Error('wrong BIP39 checksum, or a word outside the list');
  if (seed.fingerprint !== undefined && seed.fingerprint !== fingerprintOf(words)) throw new Error('the fingerprint does not match the words');
  return seed;
}

// ---------------------------------------------------------------------------------------------
// Recipe (Format 9)
// ---------------------------------------------------------------------------------------------

/** The machine-readable part: the first fenced code block with the info string of the format. */
export function parseRecipe(markdown) {
  let block = null;
  for (const line of markdown.split(/\r?\n/)) {
    const [, fence, rest] = /^ {0,3}(`{3,}|~{3,})(.*)$/.exec(line) ?? [];
    if (block === null) {
      if (fence) block = { fence, info: rest.trim(), lines: [] };
    } else if (fence?.startsWith(block.fence) && rest.trim() === '') {
      if (block.info === RECIPE_INFO_STRING) {
        const recipe = parseJsonObject(Buffer.from(block.lines.join('\n'), 'utf8'), 'the recipe block');
        checkVersion(recipe.recipe, 'recipe');
        return recipe;
      }
      block = null;
    } else {
      block.lines.push(line);
    }
  }
  throw new Error('no recipe block in this file');
}

// ---------------------------------------------------------------------------------------------
// PNG, only what Format 7 accepts: 8 bits per channel, RGB or RGBA, not interlaced
// ---------------------------------------------------------------------------------------------

const CHANNELS_OF_COLOUR_TYPE = { 2: 3, 6: 4 };

function readPngChunks(file) {
  if (detectLayer(file) !== 'png') throw new Error('not a PNG file');
  const chunks = [];
  let offset = LEADING_BYTES.png.length;
  while (chunks.at(-1)?.type !== 'IEND') {
    if (offset + 12 > file.length) throw new Error('truncated PNG file');
    const end = offset + 12 + file.readUInt32BE(offset);
    if (end > file.length) throw new Error('truncated PNG file');
    const typeAndData = file.subarray(offset + 4, end - 4);
    const type = typeAndData.toString('latin1', 0, 4);
    if (crc32(typeAndData) !== file.readUInt32BE(end - 4)) throw new Error(`damaged PNG chunk: ${type}`);
    // An uppercase first letter means that the image cannot be read without understanding the chunk.
    if (/^[A-Z]/.test(type) && !['IHDR', 'PLTE', 'IDAT', 'IEND'].includes(type)) throw new Error(`unknown PNG chunk: ${type}`);
    chunks.push({ type, data: typeAndData.subarray(4) });
    offset = end;
  }
  return chunks;
}

function pngChunk({ type, data }) {
  const typeAndData = Buffer.concat([Buffer.from(type, 'latin1'), data]);
  return Buffer.concat([uint32(data.length), typeAndData, uint32(crc32(typeAndData))]);
}

/** What each PNG filter type subtracts from a byte, given its neighbours. */
function pngPrediction(filterType, left, up, upLeft) {
  switch (filterType) {
    case 0: return 0;
    case 1: return left;
    case 2: return up;
    case 3: return (left + up) >> 1;
    case 4: {
      // Paeth: the neighbour closest to left + up − upLeft; ties go to left, then up.
      const toLeft = Math.abs(up - upLeft);
      const toUp = Math.abs(left - upLeft);
      const toUpLeft = Math.abs(left + up - 2 * upLeft);
      if (toLeft <= toUp && toLeft <= toUpLeft) return left;
      return toUp <= toUpLeft ? up : upLeft;
    }
    default: throw new Error(`unknown PNG filter type: ${filterType}`);
  }
}

/**
 * An image is { width, height, channels, pixels, chunksBefore, chunksAfter }: `pixels` holds the raw
 * samples row by row, the two lists hold the other chunks found around the image data.
 */
export function decodePng(file) {
  const chunks = readPngChunks(file);
  const header = chunks[0];
  if (header.type !== 'IHDR' || header.data.length !== 13) throw new Error('the PNG header is missing');
  const width = header.data.readUInt32BE(0);
  const height = header.data.readUInt32BE(4);
  const [bitDepth, colourType, compression, filterMethod, interlace] = header.data.subarray(8);
  const channels = CHANNELS_OF_COLOUR_TYPE[colourType];
  if (bitDepth !== 8 || !channels) throw new Error('only PNG images with 8 bits per channel, RGB or RGBA, are accepted');
  if (interlace !== 0) throw new Error('interlaced PNG images are not supported');
  if (width === 0 || height === 0 || compression !== 0 || filterMethod !== 0) throw new Error('invalid PNG header');

  const firstData = chunks.findIndex((chunk) => chunk.type === 'IDAT');
  const lastData = chunks.findLastIndex((chunk) => chunk.type === 'IDAT');
  if (firstData === -1) throw new Error('PNG file without image data');
  const compressed = Buffer.concat(chunks.slice(firstData, lastData + 1).map((chunk) => chunk.data));

  // Each row is one byte with the filter type, then the filtered samples.
  const rowLength = width * channels;
  const expectedLength = height * (1 + rowLength);
  const filtered = inflateSync(compressed, { maxOutputLength: expectedLength });
  if (filtered.length !== expectedLength) throw new Error('PNG file with too little image data');

  const pixels = Buffer.alloc(height * rowLength);
  for (let y = 0; y < height; y++) {
    const filteredRow = y * (1 + rowLength);
    const filterType = filtered[filteredRow];
    for (let x = 0; x < rowLength; x++) {
      const here = y * rowLength + x;
      const left = x < channels ? 0 : pixels[here - channels];
      const up = y === 0 ? 0 : pixels[here - rowLength];
      const upLeft = x < channels || y === 0 ? 0 : pixels[here - rowLength - channels];
      // A Buffer keeps every value modulo 256, as PNG asks.
      pixels[here] = filtered[filteredRow + 1 + x] + pngPrediction(filterType, left, up, upLeft);
    }
  }
  return { width, height, channels, pixels, chunksBefore: chunks.slice(1, firstData), chunksAfter: chunks.slice(lastData + 1, -1) };
}

/** Writes the image back, not interlaced, with the chunks it came with and nothing added. */
export function encodePng({ width, height, channels, pixels, chunksBefore = [], chunksAfter = [] }) {
  const colourType = channels === 3 ? 2 : 6;
  const header = Buffer.concat([uint32(width), uint32(height), Buffer.from([8, colourType, 0, 0, 0])]);

  // For each row, the usual rule of thumb: keep the filter that leaves the smallest differences.
  const rowLength = width * channels;
  const rows = [];
  for (let y = 0; y < height; y++) {
    let best = null;
    for (let filterType = 0; filterType <= 4; filterType++) {
      const row = Buffer.alloc(1 + rowLength);
      row[0] = filterType;
      let cost = 0;
      for (let x = 0; x < rowLength; x++) {
        const here = y * rowLength + x;
        const left = x < channels ? 0 : pixels[here - channels];
        const up = y === 0 ? 0 : pixels[here - rowLength];
        const upLeft = x < channels || y === 0 ? 0 : pixels[here - rowLength - channels];
        row[1 + x] = pixels[here] - pngPrediction(filterType, left, up, upLeft);
        cost += Math.min(row[1 + x], 256 - row[1 + x]);
      }
      if (best === null || cost < best.cost) best = { cost, row };
    }
    rows.push(best.row);
  }

  return Buffer.concat([
    LEADING_BYTES.png,
    pngChunk({ type: 'IHDR', data: header }),
    ...chunksBefore.map(pngChunk),
    pngChunk({ type: 'IDAT', data: deflateSync(Buffer.concat(rows), { level: 9 }) }),
    ...chunksAfter.map(pngChunk),
    pngChunk({ type: 'IEND', data: Buffer.alloc(0) }),
  ]);
}

// ---------------------------------------------------------------------------------------------
// Steganography: lsb-perm, versions 2 and 1 (Format 7)
// ---------------------------------------------------------------------------------------------

export const STEGO_KDF = { kdf: 'argon2id', params: { memory_kib: 1048576, passes: 1, lanes: 4, version: 19 } };

const nothingFound = () => new WrongPasswordError('wrong steganography password, or an image without payload');

/** Position in `pixels` of value `index`: with an alpha channel, one sample in four is skipped. */
const sampleOf = (image, index) => Math.floor(index / 3) * image.channels + (index % 3);

/** The R, G and B values in raster order, one byte each. */
export function valuesOf(image) {
  const count = image.width * image.height * 3;
  if (count >= 2 ** 32) throw new Error('the image has too many pixels for this format');
  const values = Buffer.alloc(count);
  for (let index = 0; index < count; index++) values[index] = image.pixels[sampleOf(image, index)];
  return values;
}

const stegoKeyFrom = (image, bytes, password, { kdf, params }) => {
  const salt = sha256(Buffer.concat([uint32(image.width), uint32(image.height), bytes]));
  return { salt, key: deriveKey(kdf, params, password, salt) };
};

/** The ChaCha20 keystream from counter 0 with an all-zero nonce, `size` bytes at a time. */
export function* piecesOf(key, size) {
  const cipher = createCipheriv('chacha20', key, Buffer.alloc(16));
  for (;;) {
    const bytes = cipher.update(Buffer.alloc(1024 * size));
    for (let start = 0; start < bytes.length; start += size) yield bytes.subarray(start, start + size);
  }
}

// --- Version 2 --------------------------------------------------------------------------------

const isReference = (index) => index % 24 < 3;

/** Salt and key: only one pixel in eight counts, and those pixels carry nothing. */
export const stegoKey = (image, password) =>
  stegoKeyFrom(image, valuesOf(image).filter((_, index) => isReference(index)), password, STEGO_KDF);

const blocksIn = (image) => Math.floor((image.width * image.height) / 24000);

function addTo(target, piece) {
  for (let index = 0; index < target.length; index++) target[index] ^= piece[index];
}

/** The hidden bytes: a piece for each block, then one for each value that is not a reference, added if the value is odd. */
export function sumsOf(image, key) {
  const count = blocksIn(image);
  const pieces = piecesOf(key, 64);
  const blocks = Array.from({ length: count }, () => Buffer.from(pieces.next().value));
  let number = 0;
  valuesOf(image).forEach((value, index) => {
    if (isReference(index)) return;
    const piece = pieces.next().value;
    if (value & 1) addTo(blocks[number % count], piece);
    number++;
  });
  return Buffer.concat(blocks);
}

const toBigInt = (bytes) => BigInt(`0x${bytes.toString('hex')}`);

/** Which of the first pieces to add up to get `missing`: the first ones that are independent, so there is one way only. */
function solve(numbersAndPieces, missing, bits) {
  const solved = new Map(); // highest bit → [sum of pieces, the numbers in it]
  const highest = (value) => value.toString(2).length;
  const merge = (one, other) => one.symmetricDifference(other);
  for (const [number, bytes] of numbersAndPieces) {
    let piece = toBigInt(bytes);
    let which = new Set([number]);
    while (piece && solved.has(highest(piece))) {
      const [sum, numbers] = solved.get(highest(piece));
      piece ^= sum;
      which = merge(which, numbers);
    }
    if (piece) solved.set(highest(piece), [piece, which]);
    if (solved.size === bits) break;
  }
  let chosen = new Set();
  while (missing) {
    const [sum, numbers] = solved.get(highest(missing));
    missing ^= sum;
    chosen = merge(chosen, numbers);
  }
  return chosen;
}

/**
 * For tests only: it changes the first values that will do. A reader cannot tell, but whoever looks for hidden data could.
 * Returns the new image, and which values have changed.
 */
export function hidePayload(cover, payload, password) {
  if (detectLayer(payload) === null) throw new Error('the payload does not start with the leading bytes of a layer');
  const content = Buffer.concat([uint32(payload.length), payload]);
  const count = blocksIn(cover);
  if (content.length > 64 * count) throw new Error(`the cover image is too small: this payload needs ${24000 * Math.ceil(content.length / 64)} pixels`);
  const { key } = stegoKey(cover, password);
  const found = sumsOf(cover, key);

  const changed = [];
  for (let start = 0; start < content.length; start += 64) {
    const part = content.subarray(start, start + 64);
    const missing = toBigInt(part) ^ toBigInt(found.subarray(start, start + part.length));
    const own = piecesOf(key, 64)
      .drop(count)
      .map((piece, number) => [number, piece.subarray(0, part.length)])
      .filter(([number]) => number % count === start / 64);
    for (const number of solve(own, missing, 8 * part.length)) changed.push(Math.floor(number / 21) * 24 + (number % 21) + 3);
  }
  changed.sort((one, other) => one - other);
  const pixels = Buffer.from(cover.pixels);
  for (const index of changed) pixels[sampleOf(cover, index)] ^= 1;
  return { image: { ...cover, pixels }, changed };
}

function revealVersion2(image, password) {
  if (blocksIn(image) === 0) throw nothingFound();
  const content = sumsOf(image, stegoKey(image, password).key);
  const length = content.readUInt32BE(0);
  if (length > content.length - 4) throw nothingFound();
  const payload = content.subarray(4, 4 + length);
  if (detectLayer(payload) === null) throw nothingFound();
  return payload;
}

// --- Version 1: images made before 2026-12-26 --------------------------------------------------

export const STEGO_KDF_VERSION_1 = { kdf: 'argon2id', params: { memory_kib: 65536, passes: 3, lanes: 4, version: 19 } };

const LENGTH_BITS = 32;

/** Salt and key. The low bits are cleared first, so hiding a payload does not change the salt. */
export const stegoKeyVersion1 = (image, password) =>
  stegoKeyFrom(image, valuesOf(image).map((value) => value & 0xfe), password, STEGO_KDF_VERSION_1);

/** order[0], order[1], … one at a time: no entry depends on how many will be needed. */
export function* carrierOrder(key, carrierCount) {
  const words = piecesOf(key, 4);

  function uniform(n) {
    const limit = 2 ** 32 - (2 ** 32 % n); // the same number as floor(2^32 / n) × n
    let word;
    do word = words.next().value.readUInt32BE(0); while (word >= limit);
    return word % n;
  }

  // The array of the specification, without storing the entries that still hold their own index.
  const moved = new Map();
  const entry = (index) => moved.get(index) ?? index;
  for (let i = 0; i < carrierCount; i++) {
    const j = i + uniform(carrierCount - i);
    const chosen = entry(j);
    moved.set(j, entry(i));
    moved.delete(i); // positions up to i are never read again
    yield chosen;
  }
}

/** True when 32 + 8 × payloadLength bits stay within 1 % of the carriers. */
const withinCapacity = (payloadLength, carrierCount) => 100 * (LENGTH_BITS + 8 * payloadLength) <= carrierCount;

/** For tests only: returns a new image that carries the payload; the cover is left as it was. */
export function hidePayloadVersion1(cover, payload, password) {
  const carrierCount = cover.width * cover.height * 3;
  if (!withinCapacity(payload.length, carrierCount)) throw new Error('the cover image is too small');
  const stream = Buffer.concat([uint32(payload.length), payload]);
  const order = carrierOrder(stegoKeyVersion1(cover, password).key, carrierCount);
  const pixels = Buffer.from(cover.pixels);
  for (let k = 0; k < 8 * stream.length; k++) {
    const bit = (stream[k >> 3] >> (7 - (k & 7))) & 1;
    const sample = sampleOf(cover, order.next().value);
    pixels[sample] = (pixels[sample] & 0xfe) | bit;
  }
  return { ...cover, pixels };
}

function revealVersion1(image, password) {
  const carriers = valuesOf(image);
  if (!withinCapacity(0, carriers.length)) throw nothingFound();

  const order = carrierOrder(stegoKeyVersion1(image, password).key, carriers.length);
  function readBytes(count) {
    const bytes = Buffer.alloc(count);
    for (let k = 0; k < 8 * count; k++) bytes[k >> 3] |= (carriers[order.next().value] & 1) << (7 - (k & 7));
    return bytes;
  }

  const length = readBytes(4).readUInt32BE(0);
  if (!withinCapacity(length, carriers.length)) throw nothingFound();
  const payload = readBytes(length);
  if (detectLayer(payload) === null) throw nothingFound();
  return payload;
}

/** The image does not say which version it uses: first the newer one. */
export function revealPayload(image, password) {
  try {
    return revealVersion2(image, password);
  } catch (error) {
    if (!(error instanceof WrongPasswordError)) throw error;
    return revealVersion1(image, password);
  }
}

// ---------------------------------------------------------------------------------------------
// 7z and ZIP archives with one entry (Format 5 and 8), through the 7zz program
// ---------------------------------------------------------------------------------------------

/** 7zz cannot read an archive from a pipe. Only encrypted bytes are ever written here. */
function withTemporaryFolder(task) {
  const folder = mkdtempSync(join(tmpdir(), 'crosscheck-'));
  try {
    return task(folder);
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
}

/**
 * Opens an archive that must hold exactly one entry; returns { name, content }. The password is used
 * exactly as it is, because extractors do not normalize it (Format 8).
 */
export function openArchive(bytes, password) {
  function run(...args) {
    // The password goes through standard input, so it never shows in the list of processes.
    const result = spawnSync('7zz', args, { input: `${password}\n`, maxBuffer: Infinity });
    if (result.error) throw result.error;
    if (result.status !== 0) throw new WrongPasswordError('wrong password, or damaged archive');
    return result.stdout;
  }
  return withTemporaryFolder((folder) => {
    const file = join(folder, 'archive');
    writeFileSync(file, bytes);
    // After a row of dashes, `l -slt` prints one paragraph of "Key = value" lines for each entry.
    const [, listing = ''] = run('l', '-slt', '-sccUTF-8', file).toString('utf8').split(/^-{10}\n/m);
    const names = [...listing.matchAll(/^Path = (.*)$/gm)].map((match) => match[1]);
    if (names.length !== 1) throw new Error(`the archive must contain exactly one entry, not ${names.length}`);
    return { name: names[0], content: run('x', '-so', file) };
  });
}

/** Creates the inner archive: 7z, AES-256, encrypted header, LZMA2, one entry (Format 5). */
export function createInnerArchive(contentFile, entryName, password7) {
  return withTemporaryFolder((folder) => {
    const file = join(folder, 'inner.7z');
    // The content is given as an open file: through a pipe, 7zz would record the entry as a pipe.
    const input = openSync(contentFile, 'r');
    // Standard input is taken, so here the password has to be an argument.
    const args = ['a', '-t7z', '-m0=LZMA2', '-mhe=on', `-p${password7}`, `-si${entryName}`, file];
    const result = spawnSync('7zz', args, { stdio: [input, 'ignore', 'pipe'] });
    closeSync(input);
    if (result.error) throw result.error;
    if (result.status !== 0) throw new Error(`7zz could not create the archive: ${result.stderr}`);
    return readFileSync(file);
  });
}

/** Rules for writers in Format 5: a plain file name, and seed.json only for a valid seed. */
export function checkEntry(name, content) {
  if (/^\.{0,2}$/.test(name) || /[/\\\0]/.test(name)) throw new Error('the entry name must be a plain file name');
  if (name === SEED_ENTRY_NAME) checkSeedJson(content);
}

// ---------------------------------------------------------------------------------------------
// The whole chain (Format 3)
// ---------------------------------------------------------------------------------------------

/**
 * Removes one layer after the other until the protected content, and returns what openEnvelope does.
 * A PNG image cannot say that it carries a payload: whoever calls this function is saying it.
 */
export function openBackup(bytes, passwords) {
  function passwordOf(name) {
    if (typeof passwords[name] !== 'string') throw new Error(`the "${name}" password is missing`);
    return passwords[name];
  }
  for (;;) {
    const layer = detectLayer(bytes);
    if (layer === 'open-zip') return examine(openArchive(bytes, '')); // it asks for no password
    if (layer === '7z' || layer === 'zip') bytes = openArchive(bytes, passwordOf('container')).content;
    else if (layer === 'png') bytes = revealPayload(decodePng(bytes), passwordOf('stego'));
    else if (layer === 'envelope') return openEnvelope(bytes, passwordOf('inner'));
    else throw new Error('these bytes do not start like any layer of the format');
  }
}
