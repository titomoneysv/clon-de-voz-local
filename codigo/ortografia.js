// Corrector de macOS en español, sin internet. Uso: osascript -l JavaScript ortografia.js "texto"
ObjC.import('AppKit')
function run(a) {
  const s = $(a[0]), c = $.NSSpellChecker.sharedSpellChecker, out = [], vistas = {}
  let i = 0, n = Number(s.length)
  while (i < n && out.length < 60) {
    const r = c.checkSpellingOfStringStartingAtLanguageWrapInSpellDocumentWithTagWordCount(s, i, 'es', false, 0, null)
    if (!Number(r.length)) break
    const w = ObjC.unwrap(s.substringWithRange(r))
    if (!vistas[w]) { vistas[w] = 1; out.push([w, (ObjC.deepUnwrap(c.guessesForWordRangeInStringLanguageInSpellDocumentWithTag(r, s, 'es', 0)) || []).slice(0, 4)]) }
    i = Number(r.location) + Number(r.length)
  }
  return JSON.stringify(out)
}
