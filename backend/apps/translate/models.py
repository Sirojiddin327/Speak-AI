from django.db import models

class Translation(models.Model):
    source_language = models.CharField(max_length=10, default='uz')
    target_language = models.CharField(max_length=10, default='en')
    original_text = models.TextField()
    translated_text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.original_text[:50]}..."