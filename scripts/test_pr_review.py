import unittest

from check_pr_review import approved


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.sha = "a" * 40
        self.pr = dict(state="OPEN", isDraft=False, baseRefName="main", headRefOid=self.sha,
                       reviewDecision="APPROVED", reviews=[{"state": "APPROVED", "commit": {"oid": self.sha}}])

    def test_approved(self):
        self.assertTrue(approved(self.pr, self.sha))

    def test_missing_or_unapproved_decision(self):
        for decision in (None, "REVIEW_REQUIRED", "CHANGES_REQUESTED"):
            self.assertFalse(approved(dict(self.pr, reviewDecision=decision), self.sha))

    def test_wrong_target_or_head(self):
        for change in (dict(state="MERGED"), dict(isDraft=True), dict(baseRefName="develop"), dict(headRefOid="old")):
            self.assertFalse(approved(dict(self.pr, **change), self.sha))

    def test_absent_stale_or_dismissed_review(self):
        for reviews in (None, [], [None], [{"state": "APPROVED", "commit": {"oid": "old"}}],
                        [{"state": "DISMISSED", "commit": {"oid": self.sha}}]):
            self.assertFalse(approved(dict(self.pr, reviews=reviews), self.sha))
