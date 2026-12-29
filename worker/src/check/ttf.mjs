// Locate the Unicode map and reject truncated sfnt tables before using a TTF.
export function cmapTable(bytes) {
  const font = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (font.byteLength < 12 || font.getUint32(0) !== 0x00010000) throw new Error("Invalid TTF header.");
  const count = font.getUint16(4);
  const end = 12 + count * 16;
  if (end > font.byteLength) throw new Error("Truncated TTF directory.");
  let cmap;
  for (let pos = 12; pos < end; pos += 16) {
    const offset = font.getUint32(pos + 8);
    const size = font.getUint32(pos + 12);
    if (offset < end || offset + size > font.byteLength) throw new Error("Invalid TTF table bounds.");
    if (font.getUint32(pos) === 0x636d6170) { // cmap
      cmap = new DataView(font.buffer, font.byteOffset + offset, size);
    }
  }
  if (!cmap || cmap.byteLength < 4 || cmap.getUint16(0) !== 0) throw new Error("Invalid TTF cmap.");
  return cmap;
}

// The release uses Unicode format 12 for supplementary characters and format 4
// for BMP-only subsets. Prefer the full Unicode map when both are available.
export function fontCharacters(bytes) {
  const cmap = cmapTable(bytes);
  let bmp;
  const count = cmap.getUint16(2);
  for (let i = 0; i < count; i++) {
    const pos = 4 + i * 8;
    const platform = cmap.getUint16(pos);
    const encoding = cmap.getUint16(pos + 2);
    if (platform !== 0 && !(platform === 3 && (encoding === 1 || encoding === 10))) continue;
    const offset = cmap.getUint32(pos + 4);
    const format = cmap.getUint16(offset);
    if (format !== 4 && format !== 12) continue;
    const size = format === 4 ? cmap.getUint16(offset + 2) : cmap.getUint32(offset + 4);
    if (offset + size > cmap.byteLength) throw new Error("Truncated Unicode cmap.");
    const table = new DataView(cmap.buffer, cmap.byteOffset + offset, size);
    if (format === 12) return readGroups(table);
    bmp = table;
  }
  if (!bmp) throw new Error("Expected a Unicode cmap in format 4 or 12.");
  return readSegments(bmp);
}

function readGroups(table) {
  const chars = new Set();
  const count = table.getUint32(12);
  let previous = -1;
  for (let i = 0; i < count; i++) {
    const pos = 16 + i * 12;
    const start = table.getUint32(pos);
    const end = table.getUint32(pos + 4);
    const glyph = table.getUint32(pos + 8);
    if (start <= previous || start > end || end > 0x10ffff) throw new Error("Invalid cmap group.");
    previous = end;
    // Glyph zero is .notdef, including at the start of a range.
    for (let cp = start + (glyph === 0 ? 1 : 0); cp <= end; cp++) chars.add(String.fromCodePoint(cp));
  }
  return chars;
}

function readSegments(table) {
  const chars = new Set();
  const span = table.getUint16(6); // segCountX2, byte length of each parallel array
  if (!span || span % 2 || 16 + span * 4 > table.byteLength) throw new Error("Invalid cmap segments.");
  let previous = -1;
  for (let i = 0; i < span; i += 2) {
    const end = table.getUint16(14 + i);
    const start = table.getUint16(16 + span + i);
    const delta = table.getInt16(16 + 2 * span + i);
    const pos = 16 + 3 * span + i;
    const offset = table.getUint16(pos);
    if (start <= previous || start > end) throw new Error("Invalid cmap segment.");
    previous = end;
    for (let cp = start; cp <= end; cp++) {
      const base = offset ? table.getUint16(pos + offset + (cp - start) * 2) : cp;
      if (offset && !base) continue;
      if ((base + delta) & 0xffff) chars.add(String.fromCodePoint(cp));
    }
  }
  return chars;
}
