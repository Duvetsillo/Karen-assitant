/** Quita la notación de formato donde solo cabe texto breve, como el globo de la mascota. */
export function plainText(text: string): string {
  return text.replace(/^\s*(?:```|~~~).*$/gm, '').replace(/^\s{0,3}#{1,6}\s+/gm, '').replace(/^(\s*)[*+-]\s+/gm, '$1• ')
    .replace(/\[([^\]\n]+)\]\(https?:[^\s)]+\)/g, '$1').replace(/\*\*([^*\n]+)\*\*/g, '$1').replace(/(^|[^*\w])\*([^*\s][^*\n]*)\*(?![*\w])/g, '$1$2')
    .replace(/`([^`\n]+)`/g, '$1').replace(/\n{3,}/g, '\n\n').trim();
}
