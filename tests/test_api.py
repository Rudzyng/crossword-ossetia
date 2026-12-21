import unittest
from unittest.mock import Mock, patch

import requests
from flask import Flask, session

from utils.add_points import add_points
from utils.api import APIError, API_URL, TIMEOUT
from utils.get_points import get_points
from utils.get_user_id import get_user_id
from utils.start_session import start_session


PLAYER = {"userId": 1, "name": "Вася", "points": 6}


class PortalAPITests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config["SECRET_KEY"] = "test-only-key"
        context = app.test_request_context()
        context.push()
        self.addCleanup(context.pop)
        patcher = patch("utils.api.requests.request")
        self.request = patcher.start()
        self.addCleanup(patcher.stop)
        self.response = Mock()
        self.request.return_value = self.response

    def test_portal_start_for_logged_player(self):
        self.response.json.return_value = PLAYER
        self.assertEqual(start_session("abc123"), PLAYER)
        self.request.assert_called_once_with(
            "GET", f"{API_URL}/start", timeout=TIMEOUT,
            params={"sessionId": "abc123"},
        )
        self.assertEqual(session["session_id"], "abc123")
        self.assertEqual(session["user_id"], 1)
        self.assertEqual(session["user_name"], "Вася")
        self.assertEqual(session["user_points"], 6)

    def test_anonymous_start_clears_previous_player(self):
        session.update(user_id=1, user_name="Вася", user_points=6)
        self.response.json.return_value = {}
        self.assertEqual(start_session("guest"), {})
        self.assertEqual(session["session_id"], "guest")
        self.assertNotIn("user_id", session)
        self.assertNotIn("user_points", session)

    def test_login_sends_session_id_and_login(self):
        session["session_id"] = "guest"
        self.response.json.return_value = {"sessionId": "updated", **PLAYER}
        self.assertEqual(get_user_id("chert", "123"), 1)
        self.request.assert_called_once_with(
            "POST", f"{API_URL}/account/login", timeout=TIMEOUT,
            json={"sessionId": "guest", "login": "chert", "password": "123"},
        )
        self.assertEqual(session["session_id"], "updated")
        self.assertEqual(session["user_points"], 6)

    def test_login_without_portal_launch_creates_session_id(self):
        self.response.json.return_value = {"sessionId": "returned", **PLAYER}
        get_user_id("chert", "123")
        self.assertTrue(self.request.call_args.kwargs["json"]["sessionId"])
        self.assertEqual(session["session_id"], "returned")

    def test_bad_credentials(self):
        self.response.json.return_value = {}
        with self.assertRaises(APIError):
            get_user_id("wrong", "wrong")
        self.assertNotIn("user_id", session)

    def test_get_points_supports_zero(self):
        session["session_id"] = "abc123"
        self.response.json.return_value = {**PLAYER, "points": 0}
        self.assertEqual(get_points(), 0)
        self.request.assert_called_once_with(
            "GET", f"{API_URL}/sessions/abc123", timeout=TIMEOUT,
        )
        self.assertEqual(session["user_points"], 0)

    def test_add_points_sends_mission_and_time(self):
        session.update(session_id="abc123", user_id=1, user_points=6)
        self.response.json.return_value = {"result": "points saved", "Points": 11}
        self.assertEqual(add_points(5, 3, "00:02:15"), 11)
        self.request.assert_called_once_with(
            "POST", f"{API_URL}/sessions/abc123/points", timeout=TIMEOUT,
            json={"points": 5, "missionId": 3, "deltaTime": "00:02:15"},
        )
        self.assertEqual(session["user_points"], 11)

    def test_guest_cannot_add_points(self):
        session["session_id"] = "guest"
        with self.assertRaises(APIError):
            add_points(5)
        self.request.assert_not_called()

    def test_invalid_duration_is_rejected(self):
        session.update(session_id="abc123", user_id=1)
        with self.assertRaises(APIError):
            add_points(5, 1, "00:75:00")
        self.request.assert_not_called()

    def test_network_failure_does_not_change_points(self):
        session.update(session_id="abc123", user_id=1, user_points=6)
        self.request.side_effect = requests.Timeout()
        with self.assertRaises(APIError):
            add_points(5)
        self.assertEqual(session["user_points"], 6)

    def test_invalid_response(self):
        self.response.json.return_value = [1, 2, 3]
        with self.assertRaises(APIError):
            start_session("abc123")


if __name__ == "__main__":
    unittest.main()
