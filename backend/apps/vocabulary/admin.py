from django.contrib import admin
from unfold.admin import ModelAdmin
from unfold.decorators import display

from .models import VocabularyProgress


@admin.register(VocabularyProgress)
class VocabularyProgressAdmin(ModelAdmin):
    list_display = ['user', 'level', 'words_learned', 'words_total', 'display_progress', 'last_practiced']
    list_filter = ['level']
    search_fields = ['user__username', 'user__email']
    list_select_related = ['user']

    @display(description='Progress')
    def display_progress(self, obj):
        return f'{obj.progress_percentage}%'
