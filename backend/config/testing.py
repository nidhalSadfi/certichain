"""Helpers shared by the tests of every app."""
from datetime import date

import pymupdf
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase

from accounts.models import User
from students.models import Student
from universities import services as university_services
from universities.models import University

PASSWORD = "Olive-Tree-1957"


def make_pdf(text="Diploma", **save_options):
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), text)
    data = document.tobytes(**save_options)
    document.close()
    return data


def upload(data, name="diploma.pdf", content_type="application/pdf"):
    return SimpleUploadedFile(name, data, content_type)


class CertiChainTestCase(APITestCase):
    def setUp(self):
        cache.clear()  # throttling counters

    def make_university(self, key="tunis", approve=True, **fields):
        admin = User.objects.create_user(
            username=f"{key}-admin", email=f"registrar@{key}.test", password=PASSWORD, role=User.Role.UNIVERSITY
        )
        university = University.objects.create(
            admin=admin,
            name=f"University of {key.title()}",
            registration_number=f"REG-{key}",
            official_email=admin.email,
            **fields,
        )
        if approve:
            university_services.approve(university)
        return university

    def make_student(self, university, key="amira", name="Amira Ben Salah"):
        email = f"{key}@student.test"
        user = User.objects.filter(email=email).first() or User.objects.create_user(
            username=email, email=email, password=PASSWORD, role=User.Role.STUDENT
        )
        return Student.objects.create(
            user=user, university=university, student_reference=f"S-{key}", full_name=name
        )

    def issue_data(self, enrolment, **fields):
        return {
            "student": enrolment.pk,
            "degree_title": "Master of Engineering",
            "field_of_study": "Computer Science",
            "graduation_date": date(2026, 6, 30).isoformat(),
            "reference_number": "ENG-2026-001",
            **fields,
        }

    def issue(self, student, **fields):
        """Issue through the API as the student's university and return the certificate JSON."""
        self.client.force_login(student.university.admin)
        response = self.client.post("/api/certificates/", self.issue_data(student, **fields), format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["certificate"]

    def stored_document(self, certificate):
        response = self.client.get(f"/api/certificates/{certificate['id']}/document/")
        self.assertEqual(response.status_code, 200)
        return b"".join(response.streaming_content)
