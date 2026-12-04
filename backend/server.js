import 'dotenv/config';
import express from 'express';
import cors from 'cors';
import { GoogleGenAI } from '@google/genai';

const app = express();

// CORS_ORIGIN is a comma-separated allowlist; unset means allow all (local dev)
const corsOrigins = process.env.CORS_ORIGIN?.split(',').map((o) => o.trim()).filter(Boolean);
app.use(cors(corsOrigins?.length ? { origin: corsOrigins } : undefined));
app.use(express.json({ limit: '64kb' }));

const apiKey = process.env.GEMINI_API_KEY;
const MODEL = process.env.GEMINI_MODEL || 'gemini-3.8-flash';
const FALLBACK_MODEL = process.env.GEMINI_FALLBACK_MODEL ?? 'gemini-3.7-flash';
const ai = apiKey ? new GoogleGenAI({ apiKey }) : null;

const CEFR_LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];
const MAX_USER_TEXT = 1000;
const MAX_ESSAY = 8000;
const MAX_HISTORY = 6;

// Gemini returns 429/503 when a model is overloaded. Retry once on the primary
// model, then move to the fallback model, which has separate capacity.
const RETRYABLE_STATUS = new Set([429, 500, 503]);
const ATTEMPTS = [
  { model: MODEL, delayMs: 0 },
  { model: MODEL, delayMs: 1000 },
  ...(FALLBACK_MODEL && FALLBACK_MODEL !== MODEL
    ? [
        { model: FALLBACK_MODEL, delayMs: 0 },
        { model: FALLBACK_MODEL, delayMs: 2000 },
      ]
    : []),
];

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function generateText(systemPrompt, userPrompt, { json = false } = {}) {
  if (!ai) throw new Error('GEMINI_API_KEY is not configured');

  for (let i = 0; ; i++) {
    const { model, delayMs } = ATTEMPTS[i];
    if (delayMs) await sleep(delayMs);
    try {
      const result = await ai.models.generateContent({
        model,
        config: {
          systemInstruction: systemPrompt,
          temperature: 0.7,
          ...(json && { responseMimeType: 'application/json' }),
        },
        contents: userPrompt,
      });

      if (result.text) return result.text;
      throw new Error('No text response from Gemini');
    } catch (err) {
      if (i + 1 < ATTEMPTS.length && RETRYABLE_STATUS.has(err.status)) {
        console.warn(`Gemini ${model} returned ${err.status}, retrying with ${ATTEMPTS[i + 1].model}`);
        continue;
      }
      console.error('Gemini error:', err.message);
      throw err;
    }
  }
}

// Gemini may wrap JSON in ```json fences or extra prose, so take the outermost {...}
// span (a non-greedy regex would break on nested objects)
function extractJson(raw) {
  const start = raw.indexOf('{');
  const end = raw.lastIndexOf('}');
  if (start < 0 || end <= start) return null;
  try {
    return JSON.parse(raw.slice(start, end + 1));
  } catch {
    return null;
  }
}

function toScore(value, fallback) {
  const n = Number(value);
  return Number.isFinite(n) ? Math.round(Math.max(0, Math.min(100, n))) : fallback;
}

function toStringList(value) {
  return Array.isArray(value) ? value.filter((v) => typeof v === 'string' && v.trim()) : [];
}

function toSection(value) {
  const notes = toStringList(value?.notes);
  return {
    score: toScore(value?.score, 0),
    notes: notes.length ? notes : ['Analysis unavailable'],
  };
}

function aiFailure(res, err) {
  const busy = RETRYABLE_STATUS.has(err.status);
  return res.status(busy ? 503 : 500).json({
    error: busy ? 'AI model is busy, please try again' : 'AI request failed',
    isDemo: true,
  });
}

// --- Speaking Tutor Endpoint ---
app.post('/api/ai/speaking', async (req, res) => {
  const { userText, topic, level, history } = req.body ?? {};
  if (typeof userText !== 'string' || !userText.trim() || typeof topic !== 'string' || !topic.trim()) {
    return res.status(400).json({ error: 'Missing required fields: userText, topic, level' });
  }
  if (!CEFR_LEVELS.includes(level)) {
    return res.status(400).json({ error: `level must be one of ${CEFR_LEVELS.join(', ')}` });
  }
  if (userText.length > MAX_USER_TEXT) {
    return res.status(413).json({ error: `userText must be at most ${MAX_USER_TEXT} characters` });
  }

  try {
    const systemPrompt = `You are SpeakUz AI, a friendly English speaking tutor for students in Uzbekistan.
The learner is at CEFR level ${level}. Topic: ${topic.slice(0, 100)}.
Rules:
- Keep replies short (2-4 sentences) and natural.
- Use accessible vocabulary for the learner's level.
- Be encouraging and keep the conversation going.
- After your reply, append a JSON block with feedback on the learner's LAST message.
Return EXACTLY in this format:
<conversation reply>
|||FEEDBACK|||
{"grammar":"...","vocabulary":"...","fluency":"...","scoreOutOf100":number}`;

    // Only trust well-formed turns; the role labels end up inside the prompt
    const historyText = Array.isArray(history)
      ? history
          .filter((m) => (m?.role === 'user' || m?.role === 'assistant') && typeof m.content === 'string')
          .slice(-MAX_HISTORY)
          .map((m) => `${m.role === 'user' ? 'Learner' : 'Tutor'}: ${m.content.slice(0, MAX_USER_TEXT)}`)
          .join('\n')
      : '';
    const userPrompt = `Conversation so far:\n${historyText}\n\nLearner: ${userText}`;

    const raw = await generateText(systemPrompt, userPrompt);

    const splitIdx = raw.indexOf('|||FEEDBACK|||');
    const reply = (splitIdx >= 0 ? raw.slice(0, splitIdx) : raw).trim();
    const parsed = splitIdx >= 0 ? extractJson(raw.slice(splitIdx)) : null;

    const feedback = {
      grammar: typeof parsed?.grammar === 'string' && parsed.grammar ? parsed.grammar : 'Feedback unavailable.',
      vocabulary: typeof parsed?.vocabulary === 'string' && parsed.vocabulary ? parsed.vocabulary : 'Feedback unavailable.',
      fluency: typeof parsed?.fluency === 'string' && parsed.fluency ? parsed.fluency : 'Feedback unavailable.',
      scoreOutOf100: toScore(parsed?.scoreOutOf100, 70),
    };

    return res.json({ reply, feedback, isDemo: false });
  } catch (err) {
    console.error('Speaking endpoint error:', err.message);
    return aiFailure(res, err);
  }
});

// --- Writing Checker Endpoint ---
app.post('/api/ai/writing', async (req, res) => {
  const { essay } = req.body ?? {};
  if (typeof essay !== 'string' || !essay.trim()) {
    return res.status(400).json({ error: 'Missing required field: essay' });
  }
  if (essay.length > MAX_ESSAY) {
    return res.status(413).json({ error: `essay must be at most ${MAX_ESSAY} characters` });
  }

  try {
    const systemPrompt = `You are SpeakUz AI's writing evaluator. Analyze the learner's English essay.
Return ONLY JSON in this shape:
{"grammar":{"score":0-100,"notes":[...]},"vocabulary":{"score":0-100,"notes":[...]},"coherence":{"score":0-100,"notes":[...]},"cefrLevel":"A1|A2|B1|B2|C1|C2","suggestions":[...],"overallScore":0-100}`;

    const raw = await generateText(systemPrompt, `Essay:\n${essay}`, { json: true });
    const parsed = extractJson(raw);

    if (!parsed) {
      return res.status(502).json({ error: 'Failed to parse AI response', isDemo: true });
    }

    const grammar = toSection(parsed.grammar);
    const vocabulary = toSection(parsed.vocabulary);
    const coherence = toSection(parsed.coherence);
    const feedback = {
      grammar,
      vocabulary,
      coherence,
      cefrLevel: CEFR_LEVELS.includes(parsed.cefrLevel) ? parsed.cefrLevel : 'A2',
      suggestions: toStringList(parsed.suggestions),
      overallScore: toScore(
        parsed.overallScore,
        Math.round((grammar.score + vocabulary.score + coherence.score) / 3),
      ),
    };

    return res.json({ feedback, isDemo: false });
  } catch (err) {
    console.error('Writing endpoint error:', err.message);
    return aiFailure(res, err);
  }
});

// Health check
app.get('/api/ai/health', (req, res) => {
  return res.json({ status: 'ok', geminiConfigured: Boolean(ai), model: MODEL });
});

// Malformed JSON bodies otherwise surface as an HTML 400 page
app.use((err, req, res, next) => {
  if (err.type === 'entity.parse.failed') return res.status(400).json({ error: 'Invalid JSON body' });
  if (err.type === 'entity.too.large') return res.status(413).json({ error: 'Request body too large' });
  return next(err);
});

const PORT = process.env.PORT || 5000;
app.listen(PORT, () => {
  console.log(`SpeakUz AI Backend running on port ${PORT}`);
  console.log(`GEMINI_CONFIGURED: ${Boolean(ai)} (model: ${MODEL}, fallback: ${FALLBACK_MODEL || 'none'})`);
});
