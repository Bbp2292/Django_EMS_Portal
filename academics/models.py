from django.db import models
from django.conf import settings


class Course(models.Model):
    name = models.CharField(max_length=100)  # e.g., 10th-A, B.Sc CS
    description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    institution = models.ForeignKey('accounts.Institution', on_delete=models.CASCADE, null=True, blank=True)
    def __str__(self):
        return self.name


class Subject(models.Model):
    name = models.CharField(max_length=100)  # e.g., Mathematics, Python
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='subjects'
    )
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        limit_choices_to={'role': 'teacher'},
        related_name='teaching_subjects'
    )

    def __str__(self):
        return f"{self.name} ({self.course.name})"