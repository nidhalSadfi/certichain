from config.testing import CertiChainTestCase


class DashboardTests(CertiChainTestCase):
    def test_history_lists_issuance_and_revocation_newest_first(self):
        university = self.make_university()
        student = self.make_student(university)
        first = self.issue(student)
        self.issue(student, reference_number="ENG-2")
        self.client.post(f"/api/certificates/{first['id']}/revoke/", {"reason": "Issued by mistake"})
        response = self.client.get("/api/dashboard/history/")
        self.assertEqual(response.data["count"], 3)
        events = response.data["results"]
        self.assertEqual(sorted(e["event"] for e in events), ["ISSUED", "ISSUED", "REVOKED"])
        self.assertEqual([e["at"] for e in events], sorted((e["at"] for e in events), reverse=True))
        revocation = next(e for e in events if e["event"] == "REVOKED")
        self.assertEqual((revocation["reference"], revocation["note"]), ("ENG-2026-001", "Issued by mistake"))

        self.client.force_login(self.make_university("sousse").admin)
        self.assertEqual(self.client.get("/api/dashboard/history/").data["count"], 0)

    def test_student_dashboard(self):
        student = self.make_student(self.make_university())
        certificate = self.issue(student)
        self.client.get(f"/api/verification/{certificate['id']}/")
        self.client.force_login(student.user)
        data = self.client.get("/api/dashboard/student/").data
        self.assertEqual((data["issued"], data["revoked"], data["verifications"]), (1, 0, 1))
        self.assertEqual(data["enrolments"][0]["university_name"], "University of Tunis")
        self.assertEqual(self.client.get("/api/dashboard/university/").status_code, 403)
        self.assertEqual(self.client.get("/api/dashboard/history/").status_code, 403)
