from django.contrib import admin
from unfold.admin import ModelAdmin
from unfold.decorators import display

from .models import WritingEvaluation


@admin.register(WritingEvaluation)
class WritingEvaluationAdmin(ModelAdmin):
    list_display = ['user', 'display_excerpt', 'display_level', 'grammar_score', 'vocabulary_score', 'coherence_score', 'display_score', 'created_at']
    list_filter = ['cefr_level', 'created_at']
    search_fields = ['user__username', 'user__email', 'essay_text']
    list_select_related = ['user']
    readonly_fields = ['created_at']
    date_hierarchy = 'created_at'
    list_filter_submit = True

    @display(description='Essay')
    def display_excerpt(self, obj):
        return obj.essay_text[:60] + ('…' if len(obj.essay_text) > 60 else '')

    @display(description='CEFR', label=True)
    def display_level(self, obj):
        return obj.cefr_level

    @display(description='Overall', ordering='overall_score', label={'high': 'success', 'mid': 'info', 'low': 'warning'})
    def display_score(self, obj):
        tier = 'high' if obj.overall_score >= 80 else 'mid' if obj.overall_score >= 60 else 'low'
        return tier, str(obj.overall_score)
