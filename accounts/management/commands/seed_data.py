from datetime import date
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from academics.models import Course, Subject
from attendance.models import Attendance
from exams.models import Exam
from fees.models import FeePayment

User = get_user_model()


class Command(BaseCommand):
    help = 'EMS system checkup ke liye dummy seed data add karta hai'

    def handle(self, *args, **kwargs):
        self.stdout.write('Dummy data add ho raha hai...')

        # 1. Admin User
        admin, created = User.objects.get_or_create(
            username='admin_ems',
            defaults={
                'email': 'admin@ems.com',
                'is_staff': True,
                'is_superuser': True,
            },
        )
        if created:
            admin.set_password('Admin@123')
            admin.save()

        # 2. Dummy Teachers (3)
        teachers = []
        teacher_names = [
            ('teacher_rajesh', 'Rajesh', 'Patel', 'rajesh@ems.com'),
            ('teacher_priya', 'Priya', 'Shah', 'priya@ems.com'),
            ('teacher_amit', 'Amit', 'Desai', 'amit@ems.com'),
        ]
        for uname, fname, lname, email in teacher_names:
            t, created = User.objects.get_or_create(
                username=uname,
                defaults={
                    'first_name': fname,
                    'last_name': lname,
                    'email': email,
                    'role': 'teacher',  # agar aapke User model mein 'role' field hai
                },
            )
            if created:
                t.set_password('Teacher@123')
                t.save()
            teachers.append(t)

        # 3. Dummy Students (5)
        students = []
        student_names = [
            ('student_aarav', 'Aarav', 'Mehta', 'aarav@ems.com'),
            ('student_diya', 'Diya', 'Joshi', 'diya@ems.com'),
            ('student_kabir', 'Kabir', 'Parmar', 'kabir@ems.com'),
            ('student_nisha', 'Nisha', 'Solanki', 'nisha@ems.com'),
            ('student_rohan', 'Rohan', 'Patel', 'rohan@ems.com'),
        ]
        for uname, fname, lname, email in student_names:
            s, created = User.objects.get_or_create(
                username=uname,
                defaults={
                    'first_name': fname,
                    'last_name': lname,
                    'email': email,
                    'role': 'student',
                },
            )
            if created:
                s.set_password('Student@123')
                s.save()
            students.append(s)

        # 4. Courses & Subjects
        bca, _ = Course.objects.get_or_create(name='BCA')
        bsc, _ = Course.objects.get_or_create(name='B.Sc IT')

        sub_py, _ = Subject.objects.get_or_create(name='Python Programming', course=bca)
        sub_db, _ = Subject.objects.get_or_create(name='Database Systems', course=bca)
        sub_web, _ = Subject.objects.get_or_create(name='Web Development', course=bsc)

        # 5. Attendance (Aaj ki date ke liye)
        for idx, student in enumerate(students):
            Attendance.objects.get_or_create(
                student=student,
                subject=sub_py,
                date=date.today(),
                defaults={'status': 'Present' if idx % 2 == 0 else 'Absent'},
            )

        # 6. Exams
        Exam.objects.get_or_create(
            title='Mid-Sem Python Exam',
            subject=sub_py,
            defaults={'date': date.today(), 'total_marks': 50},
        )

        # 7. Fees
        for student in students[:3]:
            FeePayment.objects.get_or_create(
                student=student,
                amount=15000,
                defaults={'status': 'Paid'},
            )

        self.stdout.write(self.style.SUCCESS('Dummy seed data successfully add ho gaya!'))