import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import pr_report as action


class ActionTests(unittest.TestCase):
    @patch("pr_report.api")
    def test_create_ignores_other_users(self, api):
        api.return_value = [{"user": {"login": "someone"}, "body": action.MARKER}]
        action.upsert(7, "report")
        api.assert_called_with("issues/7/comments", "report", "POST")

    @patch("pr_report.api")
    def test_update_second_page(self, api):
        bot = {"user": {"login": "github-actions[bot]"}, "body": action.MARKER, "id": 33}
        api.side_effect = [[dict(bot, body="other")] * 100, [bot], {}]
        action.upsert(7, "report")
        api.assert_called_with("issues/comments/33", "report", "PATCH")

    @patch("pr_report.upsert")
    def test_summary_budget_and_forks(self, post):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for filename in ("before", "after"):
                with ZipFile(root / filename, "w") as archive:
                    if filename == "after":
                        archive.writestr("@hello|x\nfile", "test")
            event = root / "event"
            for owner in ("fork/app", "owner/app"):
                pr = {"head": {"repo": {"full_name": owner}}, "user": {"login": "dev"}}
                event.write_text(json.dumps({"pull_request": pr, "number": 1}))
                with patch.dict(os.environ, PD_BEFORE=str(root/"before"), PD_AFTER=str(root/"after"),
                                PD_LIMIT="0", PD_COMMENT="true", GITHUB_EVENT_NAME="pull_request",
                                GITHUB_REPOSITORY="owner/app", GITHUB_EVENT_PATH=str(event),
                                GITHUB_STEP_SUMMARY=str(root/"summary"), GITHUB_OUTPUT=str(root/"output")):
                    self.assertEqual(action.main(), 1)
                self.assertEqual(post.call_count, int(owner == "owner/app"))
            summary = (root/"summary").read_text(encoding="utf8")
            self.assertIn("Exceeded", summary)
            self.assertNotIn("@hello", summary)
            self.assertIn("delta=", (root/"output").read_text())
