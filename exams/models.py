from django.db import models
from django.conf import settings
from academics.models import Course, Subject


class Exam(models.Model):
    name = models.CharField(max_length=100)  # e.g., Unit Test 1, Mid-Term, Final
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='exams'
    )
    date = models.DateField()
    total_marks = models.PositiveIntegerField(default=100)
    institution = models.ForeignKey('accounts.Institution', on_delete=models.CASCADE, null=True, blank=True)

    def __str__(self):
        return f"{self.name} - {self.course.name}"

class Marks(models.Model):
    exam = models.ForeignKey(
        Exam,
        on_delete=models.CASCADE,
        related_name='marks'
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name='marks'
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        limit_choices_to={'role': 'student'},
        related_name='marks'
    )
    marks_obtained = models.DecimalField(max_digits=5, decimal_places=2)
    institution = models.ForeignKey('accounts.Institution', on_delete=models.CASCADE, null=True, blank=True)
    class Meta:
        unique_together = ('exam', 'subject', 'student')

    def grade(self):
        if self.exam.total_marks == 0:
            return 'N/A'
        percent = (float(self.marks_obtained) / self.exam.total_marks) * 100
        if percent >= 90:
            return 'A+'
        elif percent >= 80:
            return 'A'
        elif percent >= 70:
            return 'B'
        elif percent >= 60:
            return 'C'
        elif percent >= 40:
            return 'D'
        return 'F'

    def __str__(self):
        return f"{self.student.username} - {self.subject.name}: {self.marks_obtained}/{self.exam.total_marks}"

    