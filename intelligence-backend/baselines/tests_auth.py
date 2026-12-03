import base64
import hashlib
import hmac
import json
import time

from django.test import TestCase, override_settings

TEST_SECRET = "test-auth-secret"


def _segment(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def make_token(role, astronaut_id=None, secret=TEST_SECRET, exp=None):
    payload = {
        "sub": f"{role.lower()}-user",
        "role": role,
        "exp": int(exp if exp is not None else time.time() + 3600),
    }
    if astronaut_id:
        payload["astronaut_id"] = astronaut_id

    payload_segment = _segment(
        json.dumps(payload, separators=(",", ":")).encode()
    )
    signature = hmac.new(
        secret.encode(), payload_segment.encode(), hashlib.sha256
    ).digest()
    return f"{payload_segment}.{_segment(signature)}"


@override_settings(AUTH_REQUIRED=True, AUTH_SECRET=TEST_SECRET)
class SharedTokenAuthTests(TestCase):
    def auth(self, token):
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}

    def test_mission_overview_requires_authentication(self):
        response = self.client.get("/api/mission/overview")

        self.assertEqual(response.status_code, 401)

    def test_invalid_token_is_rejected(self):
        response = self.client.get(
            "/api/mission/overview",
            **self.auth("not-a-valid-token"),
        )

        self.assertEqual(response.status_code, 401)

    def test_personnel_can_view_mission_overview(self):
        response = self.client.get(
            "/api/mission/overview",
            **self.auth(make_token("PERSONNEL")),
        )

        self.assertEqual(response.status_code, 200)

    def test_astronaut_cannot_view_mission_overview(self):
        response = self.client.get(
            "/api/mission/overview",
            **self.auth(make_token("ASTRONAUT", "AST-001")),
        )

        self.assertEqual(response.status_code, 403)

    def test_astronaut_can_view_own_readings(self):
        response = self.client.get(
            "/api/readings/AST-001",
            **self.auth(make_token("ASTRONAUT", "AST-001")),
        )

        self.assertEqual(response.status_code, 200)

    def test_astronaut_cannot_view_other_readings(self):
        response = self.client.get(
            "/api/readings/AST-002",
            **self.auth(make_token("ASTRONAUT", "AST-001")),
        )

        self.assertEqual(response.status_code, 403)

    def test_expired_token_is_rejected(self):
        response = self.client.get(
            "/api/readings/AST-001",
            **self.auth(
                make_token(
                    "ASTRONAUT",
                    "AST-001",
                    exp=time.time() - 60,
                )
            ),
        )

        self.assertEqual(response.status_code, 401)
