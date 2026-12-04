"""Serializers for accounts app."""
from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

User = get_user_model()


class RegisterSerializer(serializers.Serializer):
    """Serializer for user registration."""
    name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    username = serializers.RegexField(
        r'^[\w.@+-]+$', max_length=150, required=True,
        error_messages={'invalid': 'Use only letters, digits and . @ + - _'},
    )
    email = serializers.EmailField(max_length=254, required=True)
    password = serializers.CharField(max_length=128, write_only=True, required=True)
    cefr_level = serializers.ChoiceField(choices=User.CEFR_CHOICES, default='A1')

    def validate_password(self, value):
        validate_password(value)
        return value

    def validate(self, data):
        if User.objects.filter(username__iexact=data['username']).exists():
            raise serializers.ValidationError({'username': 'A user with that username already exists.'})
        if User.objects.filter(email__iexact=data['email']).exists():
            raise serializers.ValidationError({'email': 'A user with that email already exists.'})
        return data

    def create(self, validated_data):
        """Create a new user."""
        return User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=validated_data.get('name', '').strip(),
            cefr_level=validated_data.get('cefr_level', 'A1'),
        )


class UserSerializer(serializers.ModelSerializer):
    """Serializer for user details."""
    name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'username', 'name', 'email', 'cefr_level', 'daily_goal_minutes',
            'is_staff', 'date_joined', 'last_login',
        ]
        read_only_fields = fields

    def get_name(self, user):
        return user.get_full_name() or user.username


class ProfileUpdateSerializer(serializers.ModelSerializer):
    """Fields a learner may change about themselves."""
    name = serializers.CharField(source='first_name', max_length=150, required=False, allow_blank=True)
    daily_goal_minutes = serializers.IntegerField(min_value=5, max_value=120, required=False)

    class Meta:
        model = User
        fields = ['name', 'cefr_level', 'daily_goal_minutes']

    def update(self, instance, validated_data):
        # The name field edits the whole display name, so drop any old last name
        if 'first_name' in validated_data:
            instance.last_name = ''
        return super().update(instance, validated_data)
