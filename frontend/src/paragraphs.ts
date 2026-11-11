/** An article's text as paragraphs. Text that already has line breaks keeps them. A long block with none (older articles were stored flattened)
 *  is cut after every few sentences so it reads as paragraphs instead of one wall. */
export function paragraphs(text: string): string[] {
  const lines = (text || '').split(/\n+/).map(s => s.trim()).filter(Boolean);
  if (lines.length > 1 || (lines[0] || '').length < 700) return lines;
  const sentences = lines[0].match(/[^.!?]+(?:[.!?]+["')\]]*(?=\s|$)|$)/g)?.map(s => s.trim()).filter(Boolean) || lines;
  const out: string[] = []; let cur = '', n = 0;
  for (const s of sentences) { cur = cur ? cur + ' ' + s : s; n++; if (n >= 3 && cur.length >= 280) { out.push(cur); cur = ''; n = 0; } }
  if (cur) { if (out.length && cur.length < 120) out[out.length - 1] += ' ' + cur; else out.push(cur); }
  return out;
}
