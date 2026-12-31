// Frame of one token, as packed by activity.py: per layer level u8, n u8, n ids u16le, n strengths u8.
export function decodeFrame(base64, layers, perLayer) {
  const text = atob(base64), bytes = Uint8Array.from(text, c => c.charCodeAt(0));
  const levels = new Float32Array(layers), units = [], strengths = [];
  let at = 0;
  for (let layer = 0; layer < layers; layer++) {
    levels[layer] = bytes[at++] / 255;
    const n = bytes[at++];
    for (let k = 0; k < n; k++) {
      const id = bytes[at + 2 * k] | bytes[at + 2 * k + 1] << 8;
      if (id >= perLayer) throw new Error('Unidad fuera de rango');
      units.push(layer * perLayer + id);
      strengths.push(bytes[at + 2 * n + k] / 255);
    }
    at += 3 * n;
  }
  if (at !== bytes.length) throw new Error('Trama incompleta');
  return {levels, units: Uint32Array.from(units), strengths: Float32Array.from(strengths)};
}
