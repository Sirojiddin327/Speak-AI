"""Gemini AI Service Layer - separated from views for modularity.

Mirrors the Node.js backend (server.js): same prompts, response shapes,
retry/fallback-model policy and validation, so the React frontend works
against either backend unchanged.
"""

import json
import logging
import os
import time
from typing import Any, Dict, List, Optional

from django.conf import settings
from google import genai
from google.genai import errors as genai_errors

logger = logging.getLogger(__name__)

CEFR_LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2']
MAX_USER_TEXT = 1000
MAX_ESSAY = 8000
MAX_HISTORY = 6

# Gemini returns 429/503 when a model is overloaded. Retry once on the primary
# model, then move to the fallback model, which has separate capacity.
RETRYABLE_STATUS = {429, 500, 503}
FALLBACK_MODEL = os.environ.get('GEMINI_FALLBACK_MODEL', 'gemini-3.7-flash')

SPEAKING_FEEDBACK_MARKER = '|||FEEDBACK|||'

# Module-level client singleton
_client = None


class AIServiceError(Exception):
    """Raised when Gemini cannot produce a usable response."""

    def __init__(self, message: str, busy: bool = False):
        super().__init__(message)
        self.busy = busy


def get_client() -> Optional[genai.Client]:
    """Get or create the Gemini client singleton."""
    global _client
    if _client is None and settings.GEMINI_API_KEY:
        _client = genai.Client(api_key=settings.GEMINI_API_KEY)
    return _client


def is_configured() -> bool:
    """Check if Gemini AI is properly configured."""
    return bool(settings.GEMINI_API_KEY)


def _attempts() -> List[tuple]:
    model = settings.GEMINI_MODEL
    attempts = [(model, 0), (model, 1.0)]
    if FALLBACK_MODEL and FALLBACK_MODEL != model:
        attempts += [(FALLBACK_MODEL, 0), (FALLBACK_MODEL, 2.0)]
    return attempts


def generate_text(system_prompt: str, user_prompt: str, json_mode: bool = False) -> str:
    """Call Gemini with retry on overload, falling back to a second model."""
    client = get_client()
    if client is None:
        raise AIServiceError('GEMINI_API_KEY is not configured')

    config: Dict[str, Any] = {'system_instruction': system_prompt, 'temperature': 0.7}
    if json_mode:
        config['response_mime_type'] = 'application/json'

    attempts = _attempts()
    for i, (model, delay) in enumerate(attempts):
        if delay:
            time.sleep(delay)
        try:
            result = client.models.generate_content(model=model, contents=user_prompt, config=config)
        except genai_errors.APIError as e:
            retryable = e.code in RETRYABLE_STATUS
            if retryable and i + 1 < len(attempts):
                logger.warning('Gemini %s returned %s, retrying with %s', model, e.code, attempts[i + 1][0])
                continue
            raise AIServiceError(str(e), busy=retryable) from e
        if result.text:
            return result.text
        raise AIServiceError('No text response from Gemini')
    raise AIServiceError('Gemini retries exhausted', busy=True)


def extract_json(raw: str) -> Optional[Dict[str, Any]]:
    """Take the outermost {...} span so nested objects and ```json fences work."""
    start, end = raw.find('{'), raw.rfind('}')
    if start < 0 or end <= start:
        return None
    try:
        parsed = json.loads(raw[start:end + 1])
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def to_score(value: Any, fallback: int) -> int:
    try:
        n = float(value)
    except (TypeError, ValueError):
        return fallback
    return round(max(0, min(100, n)))


def to_string_list(value: Any) -> List[str]:
    if not isinstance(value, list):
        return []
    return [v for v in value if isinstance(v, str) and v.strip()]


def to_section(value: Any) -> Dict[str, Any]:
    value = value if isinstance(value, dict) else {}
    notes = to_string_list(value.get('notes'))
    return {
        'score': to_score(value.get('score'), 0),
        'notes': notes or ['Analysis unavailable'],
    }


def _text_or(value: Any, fallback: str) -> str:
    return value if isinstance(value, str) and value else fallback


class GeminiService:
    """Encapsulates all Gemini AI interactions."""

    def is_configured(self) -> bool:
        return is_configured()

    # -------------------------------------------------------------------------
    # SPEAKING TUTOR
    # -------------------------------------------------------------------------

    def _build_speaking_system_prompt(self, topic: str, level: str) -> str:
        return f"""You are SpeakUz AI, a friendly English speaking tutor for students in Uzbekistan.
The learner is at CEFR level {level}. Topic: {topic[:100]}.
Rules:
- Keep replies short (2-4 sentences) and natural.
- Use accessible vocabulary for the learner's level.
- Be encouraging and keep the conversation going.
- After your reply, append a JSON block with feedback on the learner's LAST message.
Return EXACTLY in this format:
<conversation reply>
{SPEAKING_FEEDBACK_MARKER}
{{"grammar":"...","vocabulary":"...","fluency":"...","scoreOutOf100":number}}"""

    def _format_history(self, history: Any) -> str:
        # Only trust well-formed turns; the role labels end up inside the prompt
        if not isinstance(history, list):
            return ''
        turns = [
            m for m in history
            if isinstance(m, dict)
            and m.get('role') in ('user', 'assistant')
            and isinstance(m.get('content'), str)
        ]
        return '\n'.join(
            f"{'Learner' if m['role'] == 'user' else 'Tutor'}: {m['content'][:MAX_USER_TEXT]}"
            for m in turns[-MAX_HISTORY:]
        )

    def _parse_speaking_response(self, raw: str) -> Dict[str, Any]:
        split_idx = raw.find(SPEAKING_FEEDBACK_MARKER)
        reply = (raw[:split_idx] if split_idx >= 0 else raw).strip()
        parsed = extract_json(raw[split_idx:]) if split_idx >= 0 else None
        parsed = parsed or {}

        return {
            'reply': reply,
            'feedback': {
                'grammar': _text_or(parsed.get('grammar'), 'Feedback unavailable.'),
                'vocabulary': _text_or(parsed.get('vocabulary'), 'Feedback unavailable.'),
                'fluency': _text_or(parsed.get('fluency'), 'Feedback unavailable.'),
                'scoreOutOf100': to_score(parsed.get('scoreOutOf100'), 70),
            },
            'isDemo': False,
        }

    def generate_speaking_response(
        self, user_text: str, topic: str, level: str, history: Any
    ) -> Dict[str, Any]:
        """Generate a tutor reply plus feedback. Raises AIServiceError on failure."""
        system_prompt = self._build_speaking_system_prompt(topic, level)
        history_text = self._format_history(history)
        user_prompt = f"Conversation so far:\n{history_text}\n\nLearner: {user_text}"
        raw = generate_text(system_prompt, user_prompt)
        return self._parse_speaking_response(raw)

    # -------------------------------------------------------------------------
    # WRITING EVALUATION
    # -------------------------------------------------------------------------

    def _build_writing_system_prompt(self) -> str:
        return """You are SpeakUz AI's writing evaluator. Analyze the learner's English essay.
Return ONLY JSON in this shape:
{"grammar":{"score":0-100,"notes":[...]},"vocabulary":{"score":0-100,"notes":[...]},"coherence":{"score":0-100,"notes":[...]},"cefrLevel":"A1|A2|B1|B2|C1|C2","suggestions":[...],"overallScore":0-100}"""

    def _parse_writing_response(self, raw: str) -> Optional[Dict[str, Any]]:
        parsed = extract_json(raw)
        if parsed is None:
            return None

        grammar = to_section(parsed.get('grammar'))
        vocabulary = to_section(parsed.get('vocabulary'))
        coherence = to_section(parsed.get('coherence'))
        average = round((grammar['score'] + vocabulary['score'] + coherence['score']) / 3)
        cefr_level = parsed.get('cefrLevel')

        return {
            'feedback': {
                'grammar': grammar,
                'vocabulary': vocabulary,
                'coherence': coherence,
                'cefrLevel': cefr_level if cefr_level in CEFR_LEVELS else 'A2',
                'suggestions': to_string_list(parsed.get('suggestions')),
                'overallScore': to_score(parsed.get('overallScore'), average),
            },
            'isDemo': False,
        }

    def generate_writing_feedback(self, essay: str) -> Dict[str, Any]:
        """Evaluate an essay. Raises AIServiceError on failure."""
        raw = generate_text(self._build_writing_system_prompt(), f"Essay:\n{essay}", json_mode=True)
        result = self._parse_writing_response(raw)
        if result is None:
            raise AIServiceError('Failed to parse AI response')
        return result
