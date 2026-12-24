from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    ROLE_CHOICES = (
        ('admin', 'Admin'),
        ('teacher', 'Teacher'),
        ('student', 'Student'),
        ('parent', 'Parent'),
    )
    CLASS_CHOICES = (
        ('10th-A', '10th-A'),
        ('10th-B', '10th-B'),
        ('11th-A', '11th-A'),
        ('B.Sc-IT', 'B.Sc-IT'),
        ('M.Sc-IT', 'M.Sc-IT'),
        ('BCA', 'BCA'),
        ('MCA', 'MCA'),
    )

    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='student')
    phone = models.CharField(max_length=15, blank=True, null=True)
    course = models.ForeignKey(
        'academics.Course',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='students',
    )
    student_class = models.CharField(
        max_length=20,
        choices=CLASS_CHOICES,
        blank=True,
        null=True,
        verbose_name='Class',
    )
    parent = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        limit_choices_to={'role': 'parent'},
        related_name='children',
    )

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"