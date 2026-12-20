import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

import main


class ReviewGenerationModelTests(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._orig_used_file = main.USED_REVIEWS_FILE
        main.USED_REVIEWS_FILE = os.path.join(self._tmpdir.name, "used_reviews.json")
        main._used_review_hashes.clear()
        main._used_review_hash_set.clear()

    def tearDown(self):
        main.USED_REVIEWS_FILE = self._orig_used_file
        main._used_review_hashes.clear()
        main._used_review_hash_set.clear()
        main._load_used_reviews()
        self._tmpdir.cleanup()
    def test_generates_thirty_ready_reviews_from_short_notes_with_restaurant_context(self):
        reviews = [
            " ".join(f"review{index}word{word}" for word in range(50))
            for index in range(30)
        ]
        captured = {}

        def create_completion(**kwargs):
            captured.update(kwargs)
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content=json.dumps({"status": "ready", "reviews": reviews})
                        )
                    )
                ]
            )

        fake_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(create=create_completion)
            )
        )

        with patch.object(main, "client", fake_client):
            response = TestClient(main.app).post(
                "/generate-reviews",
                json={
                    "business_name": "Cafe TFC & Restro",
                    "location": "Rajpur, Barwani, MP",
                    "business_type": "Cafe & Restaurant",
                    "experience": "food and staff",
                    "rating": 4,
                    "count": 30,
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ready")
        self.assertEqual(len(response.json()["reviews"]), 30)
        user_prompt = next(
            message["content"]
            for message in captured["messages"]
            if message["role"] == "user"
        )
        self.assertIn("food and staff", user_prompt)
        self.assertIn("exactly 30", user_prompt)
        self.assertIn("40-80", user_prompt)
        self.assertIn("Previous customer review takeaways", user_prompt)
        self.assertIn("Cold Coffee", user_prompt)
        self.assertNotIn("needs_more_details", user_prompt)
        self.assertEqual(captured["model"], "openai/gpt-oss-120b")
        self.assertEqual(captured["max_tokens"], 8192)

    def test_accepts_reviews_with_forty_and_eighty_words(self):
        reviews = [
            " ".join(f"forty{word}" for word in range(40)),
            " ".join(f"eighty{word}" for word in range(80)),
        ]
        fake_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=lambda **kwargs: SimpleNamespace(
                        choices=[
                            SimpleNamespace(
                                message=SimpleNamespace(
                                    content=json.dumps({"status": "ready", "reviews": reviews})
                                )
                            )
                        ]
                    )
                )
            )
        )

        with patch.object(main, "client", fake_client):
            response = TestClient(main.app).post(
                "/generate-reviews",
                json={
                    "business_name": "Cafe TFC & Restro",
                    "location": "Rajpur, Barwani, MP",
                    "business_type": "Cafe & Restaurant",
                    "experience": "food and staff",
                    "rating": 4,
                    "count": 2,
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ready")
        self.assertEqual(response.json()["reviews"], reviews)

    def test_rejects_reviews_outside_forty_to_eighty_words(self):
        valid_review = " ".join(f"valid{word}" for word in range(50))

        for word_count in (39, 81):
            with self.subTest(word_count=word_count):
                reviews = [
                    " ".join(f"word{word}" for word in range(word_count)),
                    valid_review,
                ]
                fake_client = SimpleNamespace(
                    chat=SimpleNamespace(
                        completions=SimpleNamespace(
                            create=lambda **kwargs: SimpleNamespace(
                                choices=[
                                    SimpleNamespace(
                                        message=SimpleNamespace(
                                            content=json.dumps({"status": "ready", "reviews": reviews})
                                        )
                                    )
                                ]
                            )
                        )
                    )
                )

                with patch.object(main, "client", fake_client):
                    response = TestClient(main.app).post(
                        "/generate-reviews",
                        json={
                            "business_name": "Cafe TFC & Restro",
                            "location": "Rajpur, Barwani, MP",
                            "business_type": "Cafe & Restaurant",
                            "experience": "food and staff",
                            "rating": 4,
                            "count": 2,
                        },
                    )

                self.assertEqual(response.status_code, 502)
                self.assertEqual(
                    response.json()["detail"],
                    "Review generation failed. Please try again.",
                )

    def test_rejects_needs_more_details_payload_for_short_notes(self):
        fake_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=lambda **kwargs: SimpleNamespace(
                        choices=[
                            SimpleNamespace(
                                message=SimpleNamespace(
                                    content=json.dumps({"status": "needs_more_details", "reviews": []})
                                )
                            )
                        ]
                    )
                )
            )
        )

        with patch.object(main, "client", fake_client):
            response = TestClient(main.app).post(
                "/generate-reviews",
                json={
                    "business_name": "Cafe TFC & Restro",
                    "location": "Rajpur, Barwani, MP",
                    "business_type": "Cafe & Restaurant",
                    "experience": "food and staff",
                    "rating": 4,
                    "count": 30,
                },
            )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(
            response.json()["detail"],
            "Review generation failed. Please try again.",
        )

    def test_load_restaurant_context_handles_matching_and_missing_business(self):
        matched = main.load_restaurant_context("Cafe TFC & Restro")
        self.assertIn("Popular menu items:", matched)
        self.assertIn("Previous customer review takeaways:", matched)

        mismatched = main.load_restaurant_context("Other Cafe")
        self.assertEqual(mismatched, "")

    def test_auto_language_detection_matches_hinglish_hindi_and_other_languages(self):
        hinglish_lang, hinglish_instr = main.resolve_language("khana aur staff bahut mast tha", "auto")
        self.assertEqual(hinglish_lang, "hinglish")
        self.assertIn("Hinglish", hinglish_instr)

        hindi_lang, hindi_instr = main.resolve_language("खाना और स्टाफ बहुत अच्छा था", "auto")
        self.assertEqual(hindi_lang, "hindi")
        self.assertIn("Devanagari", hindi_instr)

        other_lang, other_instr = main.resolve_language("khup chhan jevan", "auto")
        self.assertEqual(other_lang, "auto")
        self.assertIn("EXACT same language and script", other_instr)

        explicit_lang, explicit_instr = main.resolve_language("food and staff", "hinglish")
        self.assertEqual(explicit_lang, "hinglish")
        self.assertIn("Hinglish", explicit_instr)

    def test_hinglish_auto_request_sets_hinglish_prompt_and_response_language(self):
        reviews = [" ".join(f"mast{word}" for word in range(45))]
        captured = {}

        def create_completion(**kwargs):
            captured.update(kwargs)
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content=json.dumps({"status": "ready", "reviews": reviews})
                        )
                    )
                ]
            )

        fake_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(create=create_completion)
            )
        )

        with patch.object(main, "client", fake_client):
            response = TestClient(main.app).post(
                "/generate-reviews",
                json={
                    "business_name": "Cafe TFC & Restro",
                    "location": "Rajpur, Barwani, MP",
                    "business_type": "Cafe & Restaurant",
                    "experience": "khana aur coffee bahut mast tha",
                    "rating": 5,
                    "language": "auto",
                    "count": 1,
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["language"], "hinglish")
        user_prompt = next(
            message["content"]
            for message in captured["messages"]
            if message["role"] == "user"
        )
        self.assertIn("Hinglish", user_prompt)
        self.assertIn("NEVER default back to English", user_prompt)

    def test_accepts_notes_up_to_one_thousand_characters(self):
        calls = []
        reviews = [" ".join(f"word{word}" for word in range(45))]

        def create_completion(**kwargs):
            calls.append(kwargs)
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content=json.dumps(reviews))
                    )
                ]
            )

        fake_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(create=create_completion)
            )
        )
        api = TestClient(main.app)
        request = {
            "business_name": "Cafe TFC & Restro",
            "location": "Rajpur, Barwani, MP",
            "business_type": "Cafe & Restaurant",
            "rating": 4,
            "count": 1,
        }

        with patch.object(main, "client", fake_client):
            accepted = api.post(
                "/generate-reviews",
                json={**request, "experience": "x" * 1000},
            )
            rejected = api.post(
                "/generate-reviews",
                json={**request, "experience": "x" * 1001},
            )

        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(rejected.status_code, 422)
        self.assertEqual(len(calls), 1)

    def test_rejects_incomplete_model_review_list(self):
        fake_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=lambda **kwargs: SimpleNamespace(
                        choices=[
                            SimpleNamespace(
                                message=SimpleNamespace(
                                    content='["First review", "Second review"]'
                                )
                            )
                        ]
                    )
                )
            )
        )

        with patch.object(main, "client", fake_client):
            response = TestClient(main.app).post(
                "/generate-reviews",
                json={
                    "business_name": "Cafe TFC & Restro",
                    "location": "Rajpur, Barwani, MP",
                    "business_type": "Cafe & Restaurant",
                    "experience": "Food was good",
                    "rating": 3,
                    "count": 3,
                },
            )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(
            response.json()["detail"],
            "Review generation failed. Please try again.",
        )

    def test_rejects_blank_or_missing_experience_and_counts_over_thirty(self):
        calls = []

        def create_completion(**kwargs):
            calls.append(kwargs)
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content=json.dumps(["One", "Two", "Three"])
                        )
                    )
                ]
            )

        fake_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(create=create_completion)
            )
        )
        api = TestClient(main.app)
        valid_request = {
            "business_name": "Cafe TFC & Restro",
            "location": "Rajpur, Barwani, MP",
            "business_type": "Cafe & Restaurant",
            "experience": "Food was good",
            "rating": 3,
            "count": 3,
        }

        with patch.object(main, "client", fake_client):
            too_many = api.post(
                "/generate-reviews",
                json={**valid_request, "count": 31},
            )
            blank_experience = api.post(
                "/generate-reviews",
                json={**valid_request, "experience": "   "},
            )
            missing_experience = api.post(
                "/generate-reviews",
                json={
                    key: value
                    for key, value in valid_request.items()
                    if key != "experience"
                },
            )

        self.assertEqual(too_many.status_code, 422)
        self.assertEqual(too_many.json()["detail"][0]["ctx"]["le"], 30)
        self.assertEqual(blank_experience.status_code, 422)
        self.assertEqual(missing_experience.status_code, 422)
        self.assertEqual(calls, [])

    def test_mark_review_used_blocks_future_generation_of_same_review(self):
        used_draft = " ".join(f"usedword{i}" for i in range(45))
        fresh_drafts = [
            " ".join(f"fresh{idx}word{i}" for i in range(45))
            for idx in range(19)
        ]
        all_drafts = [used_draft] + fresh_drafts

        fake_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=lambda **kwargs: SimpleNamespace(
                        choices=[
                            SimpleNamespace(
                                message=SimpleNamespace(
                                    content=json.dumps({"status": "ready", "reviews": all_drafts})
                                )
                            )
                        ]
                    )
                )
            )
        )
        api = TestClient(main.app)

        mark_res = api.post(
            "/mark-review-used",
            json={"review": f"  {used_draft.upper()}!  ", "platform": "google"},
        )
        self.assertEqual(mark_res.status_code, 200)
        self.assertEqual(mark_res.json()["status"], "ok")
        self.assertEqual(mark_res.json()["used_count"], 1)

        with patch.object(main, "client", fake_client):
            gen_res = api.post(
                "/generate-reviews",
                json={
                    "business_name": "Cafe TFC & Restro",
                    "location": "Rajpur, Barwani, MP",
                    "business_type": "Cafe & Restaurant",
                    "experience": "food and staff",
                    "rating": 5,
                    "count": 20,
                },
            )

        self.assertEqual(gen_res.status_code, 200)
        returned_reviews = gen_res.json()["reviews"]
        self.assertEqual(len(returned_reviews), 19)
        self.assertNotIn(used_draft, returned_reviews)

    def test_mark_review_used_rejects_blank_review(self):
        res = TestClient(main.app).post("/mark-review-used", json={"review": "   "})
        self.assertEqual(res.status_code, 422)


if __name__ == "__main__":
    unittest.main()
