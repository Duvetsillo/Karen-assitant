/** Minúsculas sin acentos y con la misma longitud, para reutilizar los índices sobre el original. */
export function fold(text: string): string {
  let out = '';
  for (const char of text) {
    const plain = char.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
    out += plain.length === char.length ? plain : char;
  }
  return out;
}
