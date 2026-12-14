from django.db import models

from core.db import uuidv7_pk


class Note(models.Model):
    id = uuidv7_pk()
    text = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at",)

    def __str__(self) -> str:
        return self.text
