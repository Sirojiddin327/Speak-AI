from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

@api_view(['POST'])
def translate(request):
    """Translate text using AI."""
    text = request.data.get('text', '')
    target_language = request.data.get('target_language', 'en')
    
    # Simple placeholder translation logic
    # In real implementation, would call Gemini API or other translator
    translated = text  # Placeholder - just return same text
    
    return Response({
        'original': text,
        'translated': translated,
        'target_language': target_language
    }, status=status.HTTP_200_OK)