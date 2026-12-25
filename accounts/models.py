from django.contrib.auth.models import AbstractUser
from django.db import models


class Institution(models.Model):
    INSTITUTION_TYPES = (
        ('school', 'School'),
        ('college', 'College'),
    )
    name = models.CharField(max_length=200)
    institution_type = models.CharField(max_length=20, choices=INSTITUTION_TYPES, default='school')
    code = models.CharField(max_length=50, unique=True)  # e.g., SCH001, CLG002
    address = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.get_institution_type_display()})"


class User(AbstractUser):
    ROLE_CHOICES = (
        ('superadmin', 'Super Admin'),
        ('admin', 'Institution Admin'),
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
    institution = models.ForeignKey(
        Institution,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='users',
    )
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
        inst = self.institution.name if self.institution else "System"
        return f"{self.username} ({self.get_role_display()} - {inst})"