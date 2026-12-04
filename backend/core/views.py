"""Public, read-only platform endpoints."""
from django.contrib.auth import get_user_model
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from ai_engine.services import is_configured
from evaluations.models import WritingEvaluation
from speaking.models import SpeakingSession


@api_view(['GET'])
@permission_classes([AllowAny])
def platform_stats(request):
    """Live numbers shown on the landing page."""
    return Response({
        'learners': get_user_model().objects.filter(is_active=True, is_staff=False).count(),
        'speakingSessions': SpeakingSession.objects.count(),
        'writingEvaluations': WritingEvaluation.objects.count(),
        'aiConfigured': is_configured(),
    })
