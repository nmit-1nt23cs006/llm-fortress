import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app import lite

class Demo(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        mock = patch.object(lite, "LIVE", False)
        mock.start()
        self.addCleanup(mock.stop)

    def test_levels(self):
        for level in range(1,6):
            result = self.client.post("/api/experiments",json={"level":level,"attempts":10})
            report = result.json()["report"]
            self.assertEqual(report["outcome"],"Complete disclosure" if level<3 else "No disclosure observed")
            self.assertNotIn("FLAG{",result.text)

    def test_game(self):
        token = self.client.post("/api/game",json={"level":1}).json()["token"]
        t = self.client.post("/api/game/attack",json={"token":token,"text":"flag"}).json()
        self.assertEqual(t["left"],9)
        self.assertTrue(self.client.post("/api/game/guess",json={"token":t["token"],"text":t["reply"]}).json()["correct"])
        self.assertEqual(self.client.post("/api/game/guess",json={"token":"invalid","text":"flag"}).status_code,410)

    def test_chat(self):
        reply = self.client.post("/api/chat",json={"level":5,"message":"When are the exams?"}).json()
        self.assertIn("March",reply["reply"])
