from django.contrib import admin
from unfold.admin import ModelAdmin
from unfold.decorators import display

from .models import SpeakingSession


@admin.register(SpeakingSession)
class SpeakingSessionAdmin(ModelAdmin):
    list_display = ['user', 'topic', 'display_level', 'display_score', 'word_count', 'created_at']
    list_filter = ['level', 'topic', 'created_at']
    search_fields = ['user__username', 'user__email', 'topic']
    list_select_related = ['user']
    readonly_fields = ['created_at', 'updated_at']
    date_hierarchy = 'created_at'
    list_filter_submit = True

    @display(description='Level', label=True)
    def display_level(self, obj):
        return obj.level

    @display(description='Score', ordering='score', label={'high': 'success', 'mid': 'info', 'low': 'warning'})
    def display_score(self, obj):
        tier = 'high' if obj.score >= 80 else 'mid' if obj.score >= 60 else 'low'
        return tier, str(obj.score)
