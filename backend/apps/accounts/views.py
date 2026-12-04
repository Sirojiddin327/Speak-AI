"""Views for accounts app - Authentication and the learner's own profile/stats."""
from datetime import timedelta

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.models import update_last_login
from django.db.models import Avg
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from evaluations.models import WritingEvaluation
from speaking.models import SpeakingSession
from .serializers import ProfileUpdateSerializer, RegisterSerializer, UserSerializer

User = get_user_model()


class AuthRateThrottle(AnonRateThrottle):
    """Slows down password guessing on login/register."""
    scope = 'auth'


def _token_response(user, code=status.HTTP_200_OK):
    refresh = RefreshToken.for_user(user)
    return Response({
        'user': UserSerializer(user).data,
        'access': str(refresh.access_token),
        'refresh': str(refresh),
    }, status=code)


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([AuthRateThrottle])
def register(request):
    """User registration endpoint."""
    serializer = RegisterSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = serializer.save()
    update_last_login(None, user)
    return _token_response(user, status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([AuthRateThrottle])
def login(request):
    """Log in with username or email + password."""
    identifier = (request.data.get('username') or '').strip()
    password = request.data.get('password') or ''

    if not identifier or not password:
        return Response({'error': 'Username and password required'}, status=status.HTTP_400_BAD_REQUEST)

    if '@' in identifier:
        match = User.objects.filter(email__iexact=identifier).only('username').first()
        if match:
            identifier = match.username

    user = authenticate(request, username=identifier, password=password)
    if not user:
        return Response({'error': 'Invalid username or password'}, status=status.HTTP_401_UNAUTHORIZED)

    update_last_login(None, user)
    return _token_response(user)


@api_view(['POST'])
def logout(request):
    """User logout endpoint - blacklist refresh token."""
    refresh_token = request.data.get('refresh')
    if not refresh_token:
        return Response({'error': 'refresh token required'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        RefreshToken(refresh_token).blacklist()
        return Response({'detail': 'Successfully logged out.'}, status=status.HTTP_200_OK)
    except TokenError:
        return Response({'error': 'Invalid token'}, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PATCH'])
def profile(request):
    """Read or update the logged-in user's profile."""
    if request.method == 'PATCH':
        serializer = ProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
    return Response(UserSerializer(request.user).data)


@api_view(['GET'])
def my_stats(request):
    """Practice stats for the logged-in user's dashboard."""
    user = request.user
    speaking = SpeakingSession.objects.filter(user=user)
    writing = WritingEvaluation.objects.filter(user=user)

    today = timezone.localdate()
    week_start = today - timedelta(days=6)
    weekly = {week_start + timedelta(days=i): 0 for i in range(7)}
    for model_qs in (speaking, writing):
        for created in model_qs.filter(created_at__date__gte=week_start).values_list('created_at', flat=True):
            weekly[timezone.localtime(created).date()] += 1

    recent = [
        {
            'id': f's{s.id}',
            'type': 'speaking',
            'title': f'Speaking practice — {s.topic}',
            'detail': f'{s.word_count} words · score {s.score}',
            'score': s.score,
            'date': s.created_at.isoformat(),
        }
        for s in speaking[:5]
    ] + [
        {
            'id': f'w{w.id}',
            'type': 'writing',
            'title': 'Writing evaluation',
            'detail': f'{len(w.essay_text.split())} words · {w.cefr_level} · score {w.overall_score}',
            'score': w.overall_score,
            'date': w.created_at.isoformat(),
        }
        for w in writing[:5]
    ]
    recent.sort(key=lambda a: a['date'], reverse=True)

    def avg(qs, field):
        value = qs.aggregate(v=Avg(field))['v']
        return round(value) if value is not None else None

    return Response({
        'speakingSessions': speaking.count(),
        'writingSubmissions': writing.count(),
        'avgSpeakingScore': avg(speaking, 'score'),
        'avgWritingScore': avg(writing, 'overall_score'),
        'activeToday': weekly[today],
        'weekly': [{'day': d.strftime('%a'), 'count': c} for d, c in weekly.items()],
        'recent': recent[:6],
    })
