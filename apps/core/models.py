"""
Core app — shared base models, utilities, and management commands.
"""
from django.db import models


class BaseModel(models.Model):
    """Abstract base model with common timestamp fields."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.__class__.__name__}(id={self.pk})"
