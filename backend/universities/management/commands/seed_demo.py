"""Create realistic demonstration data through the same services the application uses."""
import json
import secrets
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User
from certificates import services as certificates
from students.models import Student
from universities import services
from universities.models import University

UNIVERSITY = "University of Carthage (demo)"
GRADUATES = [
    ("Amira Ben Salah", "2021-0142", "amira@student.test", "Master of Engineering", "Computer Science", date(2026, 6, 30)),
    ("Youssef Trabelsi", "2021-0187", "youssef@student.test", "Master of Engineering", "Telecommunications", date(2026, 6, 30)),
    ("Ines Gharbi", "2022-0311", "ines@student.test", "Bachelor of Science", "Applied Mathematics", date(2025, 7, 4)),
    ("Karim Jaziri", "2019-0076", "karim@student.test", "Doctor of Philosophy", "Information Security", date(2025, 12, 12)),
]


class Command(BaseCommand):
    help = "Creates a demo operator, an approved university, four graduates and their certificates."

    def add_arguments(self, parser):
        parser.add_argument("--accounts", type=Path, default=settings.PROJECT_ROOT / ".local" / "demo-accounts.json",
                            help="JSON file for the passwords. Passwords already in it are reused.")

    def handle(self, *args, accounts, **options):
        if not settings.DEBUG:
            raise CommandError("Demo data is only for development (DJANGO_DEBUG=true).")
        if University.objects.filter(name=UNIVERSITY).exists():
            self.stdout.write(f"Demo data already exists. Accounts are listed in {accounts}")
            return
        passwords = json.loads(accounts.read_text(encoding="utf-8")) if accounts.exists() else {}

        def password(login):
            return passwords.setdefault(login, secrets.token_urlsafe(9))

        with transaction.atomic():
            User.objects.create_superuser("operator", "operator@certichain.test", password("operator"))
            registrar = User.objects.create_user(
                "carthage", "registrar@carthage.test", password("carthage"), role=User.Role.UNIVERSITY
            )
            university = University.objects.create(
                admin=registrar, name=UNIVERSITY, registration_number="TN-DEMO-1988", official_email=registrar.email
            )
            services.approve(university)

        for number, (name, reference, email, degree, field, graduated) in enumerate(GRADUATES, start=1):
            user = User.objects.create_user(email, email, password(email), role=User.Role.STUDENT)
            student = Student.objects.create(
                user=user, university=university, full_name=name, student_reference=reference
            )
            certificate = certificates.create_certificate(
                student,
                {
                    "degree_title": degree,
                    "field_of_study": field,
                    "graduation_date": graduated,
                    "reference_number": f"UC-{graduated.year}-{number:03}",
                },
            )
            certificates.register(certificate)
            self.stdout.write(f"  {certificate.uuid}  {name}, {degree}")
        certificates.revoke(certificate, "Thesis withdrawn after an academic integrity review")

        accounts.parent.mkdir(exist_ok=True)
        accounts.write_text(json.dumps(passwords, indent=2), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Demo data created. Usernames and passwords: {accounts}"))
