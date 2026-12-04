"""Speaking views - AI-powered speaking tutor."""
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from ai_engine.services import AIServiceError, GeminiService
from ai_engine.views import ai_failure, parse_speaking_request
from .models import SpeakingSession

gemini = GeminiService()


@api_view(['POST'])
@permission_classes([AllowAny])
def submit_speaking(request):
    """Submit speaking practice and get AI feedback.

    Anyone can practice; the session is stored only for logged-in users.
    """
    args, error = parse_speaking_request(request.data)
    if error:
        return error
    user_text, topic, level, history = args

    try:
        result = gemini.generate_speaking_response(user_text, topic, level, history)
    except AIServiceError as exc:
        return ai_failure(exc)

    if request.user.is_authenticated:
        SpeakingSession.objects.create(
            user=request.user,
            topic=topic[:100],
            level=level,
            score=result['feedback']['scoreOutOf100'],
            word_count=len(user_text.split()),
        )

    return Response(result)
