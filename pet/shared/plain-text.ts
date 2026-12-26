/** The reply without Markdown marks, for the small bubble and for the voice. */
export function plainReply(text: string): string {
  return text
    .replace(/```[\s\S]*?(?:```|$)/g, " ")
    .replace(/!\[[^\]]*\]\([^)]*\)/g, " ")
    .replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
    .replace(/https?:\/\/\S+/g, " ")
    .replace(/^[\s#>*+-]+/gm, "")
    .replace(/[*_`]/g, "")
    .trim();
}
