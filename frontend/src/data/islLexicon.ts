/**
 * Word-level placeholder lexicon for basic programming (approx. 100 common terms).
 *
 * IMPORTANT: No invented sign gestures are stored here. Each entry represents
 * a known vocabulary slot ready to be bound to a licensed SiGML file (e.g., from
 * UEA CWASA / HamNoSys-derived assets or a verified ISL corpus with permission).
 * Until real SiGML assets are provided, the avatar renders a clearly labelled
 * word-level placeholder gesture sequence and fingerspells unknown words.
 */
export const PROGRAMMING_ISL_GLOSS_MAP: Record<string, { gloss: string; category: string; poseSeed: number }> = {
  // Core lecture & greetings
  hello: { gloss: 'HELLO', category: 'greeting', poseSeed: 1 },
  welcome: { gloss: 'WELCOME', category: 'greeting', poseSeed: 2 },
  today: { gloss: 'TODAY', category: 'time', poseSeed: 3 },
  learn: { gloss: 'LEARN', category: 'action', poseSeed: 4 },
  understand: { gloss: 'UNDERSTAND', category: 'action', poseSeed: 5 },
  example: { gloss: 'EXAMPLE', category: 'concept', poseSeed: 6 },
  question: { gloss: 'QUESTION', category: 'concept', poseSeed: 7 },
  answer: { gloss: 'ANSWER', category: 'concept', poseSeed: 8 },
  start: { gloss: 'START', category: 'action', poseSeed: 9 },
  stop: { gloss: 'STOP', category: 'action', poseSeed: 10 },
  next: { gloss: 'NEXT', category: 'time', poseSeed: 11 },
  first: { gloss: 'FIRST', category: 'order', poseSeed: 12 },
  second: { gloss: 'SECOND', category: 'order', poseSeed: 13 },
  last: { gloss: 'LAST', category: 'order', poseSeed: 14 },
  number: { gloss: 'NUMBER', category: 'data', poseSeed: 15 },
  name: { gloss: 'NAME', category: 'concept', poseSeed: 16 },
  value: { gloss: 'VALUE', category: 'data', poseSeed: 17 },
  data: { gloss: 'DATA', category: 'data', poseSeed: 18 },
  code: { gloss: 'CODE', category: 'programming', poseSeed: 19 },
  program: { gloss: 'PROGRAM', category: 'programming', poseSeed: 20 },
  computer: { gloss: 'COMPUTER', category: 'hardware', poseSeed: 21 },
  memory: { gloss: 'MEMORY', category: 'hardware', poseSeed: 22 },
  store: { gloss: 'STORE', category: 'action', poseSeed: 23 },
  save: { gloss: 'SAVE', category: 'action', poseSeed: 24 },
  read: { gloss: 'READ', category: 'action', poseSeed: 25 },
  write: { gloss: 'WRITE', category: 'action', poseSeed: 26 },
  print: { gloss: 'PRINT', category: 'action', poseSeed: 27 },
  input: { gloss: 'INPUT', category: 'io', poseSeed: 28 },
  output: { gloss: 'OUTPUT', category: 'io', poseSeed: 29 },
  file: { gloss: 'FILE', category: 'data', poseSeed: 30 },
  folder: { gloss: 'FOLDER', category: 'data', poseSeed: 31 },
  // Basic programming constructs
  variable: { gloss: 'VARIABLE', category: 'programming', poseSeed: 32 },
  function: { gloss: 'FUNCTION', category: 'programming', poseSeed: 33 },
  return: { gloss: 'RETURN', category: 'programming', poseSeed: 34 },
  loop: { gloss: 'LOOP', category: 'programming', poseSeed: 35 },
  repeat: { gloss: 'REPEAT', category: 'action', poseSeed: 36 },
  condition: { gloss: 'CONDITION', category: 'programming', poseSeed: 37 },
  if: { gloss: 'IF', category: 'logic', poseSeed: 38 },
  else: { gloss: 'ELSE', category: 'logic', poseSeed: 39 },
  true: { gloss: 'TRUE', category: 'logic', poseSeed: 40 },
  false: { gloss: 'FALSE', category: 'logic', poseSeed: 41 },
  array: { gloss: 'ARRAY', category: 'structure', poseSeed: 42 },
  list: { gloss: 'LIST', category: 'structure', poseSeed: 43 },
  index: { gloss: 'INDEX', category: 'structure', poseSeed: 44 },
  pointer: { gloss: 'POINTER', category: 'structure', poseSeed: 45 },
  string: { gloss: 'STRING', category: 'data', poseSeed: 46 },
  integer: { gloss: 'INTEGER', category: 'data', poseSeed: 47 },
  boolean: { gloss: 'BOOLEAN', category: 'data', poseSeed: 48 },
  object: { gloss: 'OBJECT', category: 'structure', poseSeed: 49 },
  class: { gloss: 'CLASS', category: 'structure', poseSeed: 50 },
  method: { gloss: 'METHOD', category: 'programming', poseSeed: 51 },
  parameter: { gloss: 'PARAMETER', category: 'programming', poseSeed: 52 },
  argument: { gloss: 'ARGUMENT', category: 'programming', poseSeed: 53 },
  error: { gloss: 'ERROR', category: 'debug', poseSeed: 54 },
  bug: { gloss: 'BUG', category: 'debug', poseSeed: 55 },
  fix: { gloss: 'FIX', category: 'debug', poseSeed: 56 },
  test: { gloss: 'TEST', category: 'debug', poseSeed: 57 },
  run: { gloss: 'RUN', category: 'action', poseSeed: 58 },
  build: { gloss: 'BUILD', category: 'action', poseSeed: 59 },
  check: { gloss: 'CHECK', category: 'action', poseSeed: 60 },
  compare: { gloss: 'COMPARE', category: 'action', poseSeed: 61 },
  equal: { gloss: 'EQUAL', category: 'math', poseSeed: 62 },
  add: { gloss: 'ADD', category: 'math', poseSeed: 63 },
  subtract: { gloss: 'SUBTRACT', category: 'math', poseSeed: 64 },
  count: { gloss: 'COUNT', category: 'math', poseSeed: 65 },
  sum: { gloss: 'SUM', category: 'math', poseSeed: 66 },
  zero: { gloss: 'ZERO', category: 'number', poseSeed: 67 },
  one: { gloss: 'ONE', category: 'number', poseSeed: 68 },
  two: { gloss: 'TWO', category: 'number', poseSeed: 69 },
  three: { gloss: 'THREE', category: 'number', poseSeed: 70 },
  size: { gloss: 'SIZE', category: 'measure', poseSeed: 71 },
  length: { gloss: 'LENGTH', category: 'measure', poseSeed: 72 },
  fast: { gloss: 'FAST', category: 'quality', poseSeed: 73 },
  slow: { gloss: 'SLOW', category: 'quality', poseSeed: 74 },
  simple: { gloss: 'SIMPLE', category: 'quality', poseSeed: 75 },
  important: { gloss: 'IMPORTANT', category: 'quality', poseSeed: 76 },
  step: { gloss: 'STEP', category: 'order', poseSeed: 77 },
  order: { gloss: 'ORDER', category: 'order', poseSeed: 78 },
  search: { gloss: 'SEARCH', category: 'action', poseSeed: 79 },
  sort: { gloss: 'SORT', category: 'action', poseSeed: 80 },
  stack: { gloss: 'STACK', category: 'structure', poseSeed: 81 },
  queue: { gloss: 'QUEUE', category: 'structure', poseSeed: 82 },
  tree: { gloss: 'TREE', category: 'structure', poseSeed: 83 },
  node: { gloss: 'NODE', category: 'structure', poseSeed: 84 },
  graph: { gloss: 'GRAPH', category: 'structure', poseSeed: 85 },
  algorithm: { gloss: 'ALGORITHM', category: 'programming', poseSeed: 86 },
  key: { gloss: 'KEY', category: 'data', poseSeed: 87 },
  map: { gloss: 'MAP', category: 'structure', poseSeed: 88 },
  copy: { gloss: 'COPY', category: 'action', poseSeed: 89 },
  delete: { gloss: 'DELETE', category: 'action', poseSeed: 90 },
  create: { gloss: 'CREATE', category: 'action', poseSeed: 91 },
  update: { gloss: 'UPDATE', category: 'action', poseSeed: 92 },
  open: { gloss: 'OPEN', category: 'action', poseSeed: 93 },
  close: { gloss: 'CLOSE', category: 'action', poseSeed: 94 },
  show: { gloss: 'SHOW', category: 'action', poseSeed: 95 },
  find: { gloss: 'FIND', category: 'action', poseSeed: 96 },
  change: { gloss: 'CHANGE', category: 'action', poseSeed: 97 },
  same: { gloss: 'SAME', category: 'logic', poseSeed: 98 },
  different: { gloss: 'DIFFERENT', category: 'logic', poseSeed: 99 },
  end: { gloss: 'END', category: 'time', poseSeed: 100 },
  // Common verbs/pronouns often mapped in word-level demos
  we: { gloss: 'WE', category: 'pronoun', poseSeed: 101 },
  you: { gloss: 'YOU', category: 'pronoun', poseSeed: 102 },
  this: { gloss: 'THIS', category: 'pronoun', poseSeed: 103 },
  each: { gloss: 'EACH', category: 'order', poseSeed: 104 },
  every: { gloss: 'EVERY', category: 'order', poseSeed: 105 },
  box: { gloss: 'BOX', category: 'metaphor', poseSeed: 106 },
  line: { gloss: 'LINE', category: 'concept', poseSeed: 107 },
  time: { gloss: 'TIME', category: 'time', poseSeed: 108 },
  result: { gloss: 'RESULT', category: 'concept', poseSeed: 109 },
  help: { gloss: 'HELP', category: 'action', poseSeed: 110 },
};

export const SKIPPED_STOP_WORDS = new Set([
  'a', 'an', 'the', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
  'of', 'in', 'to', 'for', 'on', 'at', 'by', 'with', 'from', 'as', 'into',
  'that', 'which', 'it', 'its', 'or', 'and', 'so', 'then', 'than', 'very',
  'just', 'also', 'our', 'your', 'can', 'will', 'would', 'should', 'could',
  'let', 'lets', "let's", 'now', 'here', 'there', 'have', 'has', 'had', 'do', 'does',
]);

let activeStopWords = SKIPPED_STOP_WORDS;
let activeVocabSet = new Set(Object.keys(PROGRAMMING_ISL_GLOSS_MAP));

/** Hydrate tokenizer sets from backend GET /api/lexicon (single source of truth). */
export function setBackendLexicon(vocab: string[], stopWords: string[]): void {
  activeVocabSet = new Set(vocab.map((w) => w.toLowerCase()));
  activeStopWords = new Set(stopWords.map((w) => w.toLowerCase()));
}

function hasNonLatinLetters(raw: string): boolean {
  for (const ch of raw) {
    const code = ch.charCodeAt(0);
    if (code > 127 && /\p{L}/u.test(ch)) {
      return true;
    }
  }
  return false;
}

export function normalizeWord(raw: string): string {
  return raw.toLowerCase().replace(/[^a-z0-9']/g, '');
}

export function classifyWord(raw: string): {
  normalized: string;
  status: 'signed' | 'fingerspelled' | 'skipped' | 'unsupported';
  gloss?: string;
} {
  if (hasNonLatinLetters(raw)) {
    const normalized = raw.toLowerCase().replace(/[\s.,!?;:"()[\]{}।]+/g, '').trim() || raw.trim();
    return { normalized, status: 'unsupported' };
  }
  const normalized = normalizeWord(raw);
  if (!normalized || activeStopWords.has(normalized)) {
    return { normalized, status: 'skipped' };
  }
  if (activeVocabSet.has(normalized)) {
    const entry = PROGRAMMING_ISL_GLOSS_MAP[normalized];
    return { normalized, status: 'signed', gloss: entry?.gloss ?? normalized.toUpperCase() };
  }
  // Simple singularization fallback (e.g., arrays -> array, loops -> loop)
  if (normalized.endsWith('s') && normalized.length > 3) {
    const singular = normalized.slice(0, -1);
    if (activeVocabSet.has(singular)) {
      const sEntry = PROGRAMMING_ISL_GLOSS_MAP[singular];
      return { normalized: singular, status: 'signed', gloss: sEntry?.gloss ?? singular.toUpperCase() };
    }
  }
  return { normalized, status: 'fingerspelled', gloss: normalized.toUpperCase() };
}
