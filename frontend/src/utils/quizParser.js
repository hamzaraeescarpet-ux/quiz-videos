/**
 * Extracts structured 4-option trivia questions from blog markdown
 * for the Interactive Quiz Player, CSV Download, and 1-Click Video Import.
 */
export function extractQuizQuestionsFromMarkdown(markdown) {
  if (!markdown || typeof markdown !== 'string') return [];

  const normalized = markdown.replace(/\\n/g, '\n').replace(/\r\n/g, '\n');
  const lines = normalized.split('\n');
  const questions = [];

  let current = null;

  const cleanText = (str) =>
    (str || '')
      .replace(/\*\*(.*?)\*\*/g, '$1')
      .replace(/\*(.*?)\*/g, '$1')
      .replace(/`(.*?)`/g, '$1')
      .trim();

  const finalizeCurrent = () => {
    if (!current) return;
    if (current.question && current.options.length === 4 && current.correctLabel) {
      const matchedOpt = current.options.find((o) => o.label === current.correctLabel);
      if (matchedOpt) {
        current.correctAnswerText = matchedOpt.text;
        questions.push(current);
      }
    }
    current = null;
  };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    if (!line) continue;

    // 1. Detect question header:
    // e.g. "### Question 1: ...", "### 1. ...", "**Question 1:** ...", "**1. ...?**"
    const qHeaderMatch =
      line.match(/^#{2,4}\s*(?:Question\s*)?(\d+)\s*[:.)]\s*(.+)$/i) ||
      line.match(/^\*{2}(?:Question\s*)?(\d+)\s*[:.)]\s*([^*]+)\*{2}$/i) ||
      line.match(/^Question\s*(\d+)\s*[:.-]\s*(.+)$/i);

    if (qHeaderMatch) {
      finalizeCurrent();
      current = {
        id: `blog-q-${qHeaderMatch[1]}-${questions.length + 1}`,
        number: parseInt(qHeaderMatch[1], 10) || questions.length + 1,
        question: cleanText(qHeaderMatch[2]),
        options: [],
        correctLabel: '',
        correctAnswerText: '',
        explanation: '',
      };
      continue;
    }

    if (!current) continue;

    // 2. Detect option A/B/C/D:
    // e.g. "- A. 1983", "* B) Minus World", "A. 1983", "A) 1983"
    const optMatch = line.match(/^(?:[-*]\s*)?(?:\*{2})?([A-D])(?:\*{2})?[.)]\s*(.+)$/i);
    if (optMatch && current.options.length < 4 && !/^(?:Correct\s*)?Answer\b/i.test(line)) {
      const label = optMatch[1].toUpperCase();
      // Prevent duplicate option labels
      if (!current.options.some((o) => o.label === label)) {
        current.options.push({
          label,
          text: cleanText(optMatch[2]),
        });
      }
      continue;
    }

    // 3. Detect answer line:
    // e.g. "**Correct Answer: B. 1983** - Fun fact", "Answer: C", "**Answer:** A. Paris"
    const ansMatch = line.match(
      /^(?:\*{2})?(?:Correct\s*)?Answer\s*:?\s*(?:\*{2})?\s*([A-D])(?:[.)]\s*([^*—–-]+?))?(?:\*{2})?(?:\s*[—–-]\s*(.+))?$/i
    );
    if (ansMatch) {
      current.correctLabel = ansMatch[1].toUpperCase();
      if (ansMatch[3]) {
        current.explanation = cleanText(ansMatch[3]);
      }
      finalizeCurrent();
      continue;
    }

    // Fallback answer format where full option text is given without letter:
    const textAnsMatch = line.match(/^(?:\*{2})?(?:Correct\s*)?Answer\s*:?\s*(?:\*{2})?\s*(.+)$/i);
    if (textAnsMatch && current.options.length === 4) {
      const cleanedAns = cleanText(textAnsMatch[1]);
      const foundOpt = current.options.find(
        (o) => o.text.toLowerCase() === cleanedAns.toLowerCase() || cleanedAns.toLowerCase().startsWith(`${o.label.toLowerCase()}.`)
      );
      if (foundOpt) {
        current.correctLabel = foundOpt.label;
        finalizeCurrent();
      }
    }
  }

  finalizeCurrent();
  return questions;
}

function escapeCsvCell(val) {
  const s = String(val ?? '').replace(/\r?\n/g, ' ').trim();
  if (/[",]/.test(s)) {
    return `"${s.replace(/"/g, '""')}"`;
  }
  return s;
}

export function buildCsvFromQuizQuestions(questions) {
  const header = 'question,option1,option2,option3,option4,answer';
  const rows = questions.map((q) => {
    const opts = q.options.map((o) => o.text);
    while (opts.length < 4) opts.push('');
    return [
      escapeCsvCell(q.question),
      escapeCsvCell(opts[0]),
      escapeCsvCell(opts[1]),
      escapeCsvCell(opts[2]),
      escapeCsvCell(opts[3]),
      escapeCsvCell(q.correctAnswerText),
    ].join(',');
  });
  return [header, ...rows].join('\n');
}

export function downloadQuizCsv(questions, slug = 'quizviral-trivia') {
  if (!questions || questions.length === 0) return;
  const csv = buildCsvFromQuizQuestions(questions);
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${slug}-quizviral.csv`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export function toDashboardRows(questions) {
  return questions.map((q, idx) => ({
    id: `blog-import-${Date.now()}-${idx}`,
    question: q.question,
    option1: q.options[0]?.text || '',
    option2: q.options[1]?.text || '',
    option3: q.options[2]?.text || '',
    option4: q.options[3]?.text || '',
    answer: q.correctAnswerText,
  }));
}

export function getRelatedPostsAndTools(currentPost, allPosts, nichesList = []) {
  if (!currentPost) return { relatedPosts: [], relatedTools: [] };

  const tokenize = (text) =>
    new Set(
      (text || '')
        .toLowerCase()
        .replace(/[^a-z0-9\s]/g, ' ')
        .split(/\s+/)
        .filter((w) => w.length > 2 && !['the', 'and', 'for', 'with', 'quiz', 'trivia', 'facts', 'questions', 'answers'].includes(w))
    );

  const curTokens = tokenize(
    `${currentPost.title || ''} ${currentPost.trendingKeyword || ''} ${(currentPost.seoKeywords || []).join(' ')}`
  );

  const scoredPosts = (allPosts || [])
    .filter((p) => p.slug !== currentPost.slug)
    .map((p) => {
      const pTokens = tokenize(`${p.title || ''} ${p.trendingKeyword || ''}`);
      let score = 0;
      for (const tok of pTokens) {
        if (curTokens.has(tok)) score += 2;
      }
      if (p.topicSource === currentPost.topicSource) score += 0.5;
      return { post: p, score };
    })
    .sort((a, b) => b.score - a.score)
    .slice(0, 5)
    .map((item) => item.post);

  const fullTextLower = `${currentPost.title || ''} ${currentPost.trendingKeyword || ''} ${currentPost.slug || ''}`.toLowerCase();
  const scoredTools = (nichesList || [])
    .map((n) => {
      let score = 0;
      const nLower = n.niche.toLowerCase();
      if (fullTextLower.includes(nLower) || fullTextLower.includes(n.slug)) score += 5;
      if (n.slug === 'gaming' && /(video game|nintendo|playstation|minecraft|roblox)/i.test(fullTextLower)) score += 4;
      if (n.slug === 'movies' && /(movie|film|marvel|avengers|disney|harry potter|shailene|emma roberts|james gunn)/i.test(fullTextLower)) score += 4;
      if (n.slug === 'sports' && /(nba|nfl|lakers|warriors|spurs|soccer|football|world cup|olympics|nascar|cricket)/i.test(fullTextLower)) score += 4;
      if (n.slug === 'music' && /(music|song|lyrics|dolly parton|90s|80s|2000s)/i.test(fullTextLower)) score += 4;
      if (n.slug === 'science' && /(space|planet|anatomy|human body|solar|science|tech|nvidia)/i.test(fullTextLower)) score += 4;
      if (n.slug === 'general-knowledge') score += 1;
      return { niche: n, score };
    })
    .sort((a, b) => b.score - a.score)
    .slice(0, 3)
    .map((item) => item.niche);

  return { relatedPosts: scoredPosts, relatedTools: scoredTools };
}
