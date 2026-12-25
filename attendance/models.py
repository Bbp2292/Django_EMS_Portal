from django.conf import settings
from django.db import models


class Attendance(models.Model):
    STATUS_CHOICES = (
        ('present', 'Present'),
        ('absent', 'Absent'),
        ('late', 'Late'),
    )
    LECTURE_CHOICES = (
        (1, 'Lecture 1'),
        (2, 'Lecture 2'),
        (3, 'Lecture 3'),
        (4, 'Lecture 4'),
    )

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='attendances',
    )
    subject = models.ForeignKey(
        'academics.Subject',
        on_delete=models.CASCADE,
        related_name='attendances',
    )
    date = models.DateField()
    lecture = models.PositiveSmallIntegerField(choices=LECTURE_CHOICES, default=1)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='present')
    institution = models.ForeignKey('accounts.Institution', on_delete=models.CASCADE, null=True, blank=True)    
    class Meta:
      unique_together = ('student', 'subject', 'date', 'lecture')

    def __str__(self):
        return f"{self.student.username} - {self.subject.name} - L{self.lecture} ({self.date})"