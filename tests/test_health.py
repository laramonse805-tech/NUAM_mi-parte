from django.test import SimpleTestCase
from django.urls import reverse


class LivenessTests(SimpleTestCase):
    def test_live_works_without_database_access(self):
        # SimpleTestCase prohíbe SQL; este test falla si la vista toca Oracle.
        response = self.client.get(reverse("health-live"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "phase": 1})
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_live_rejects_writes(self):
        self.assertEqual(self.client.post(reverse("health-live")).status_code, 405)

    def test_unknown_host_is_rejected(self):
        response = self.client.get(reverse("health-live"), HTTP_HOST="unknown.invalid")
        self.assertEqual(response.status_code, 400)
