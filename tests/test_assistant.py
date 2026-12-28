"""Exercise the real routing, retrieval, SQLite and evidence checks offline."""
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import httpx

from app import assistant, embed, ollama, storage

QUESTION = "Why does factorized transmission reduce bandwidth?"


def plan(*names):
    calls = [{"function": {"name": name, "arguments": {}}} for name in names]
    return {"message": {"tool_calls": calls}}


def draft(text):
    return {"message": {"content": text}}


class AssistantTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ, HOLO_DATA=folder.name)
        env.start()
        self.addCleanup(env.stop)
        network = patch.object(ollama, "post")
        self.post = network.start()
        self.addCleanup(network.stop)
        storage.initialize()

    def ask(self, text=QUESTION, *, ai=True, **params):
        return assistant.ask(assistant.Question(question=text, local_ai=ai, **params))

    def test_default_primer_ranking_and_no_match(self):
        result = assistant.ask(assistant.Question(question=QUESTION))
        first = result["sources"][0]
        self.assertEqual(first["name"], "Holography primer")
        self.assertIn("shared across views", first["text"])
        self.assertEqual(result["answer"], first["text"] + " [1]")
        unknown = self.ask("How deep is Lake Ontario?", ai=False)
        self.assertEqual(unknown["mode"], "No match")
        self.assertEqual(unknown["sources"], [])
        self.post.assert_not_called()

    def test_hybrid_search_with_semantic_only_match(self):
        # Give a paraphrase and its intended paragraph the same toy vector.
        paraphrase = "Can caching shrink packets?"
        answer = "Caching shared features can save bandwidth [1]."

        def respond(endpoint, payload):
            if endpoint == "embed":
                def vector(text):
                    if text == paraphrase or "shared across views" in text:
                        return [1, 0]
                    return [0, 1]
                return {"embeddings": [vector(text) for text in payload["input"]]}
            self.assertEqual(endpoint, "chat")
            if "tools" in payload:
                return plan("search_papers")
            self.assertIn("shared across views", payload["messages"][-1]["content"])
            return draft(answer)

        self.post.side_effect = respond
        with redirect_stdout(io.StringIO()):
            embed.index()
        self.assertEqual(self.ask(paraphrase, ai=False)["sources"], [])
        result = self.ask(paraphrase)
        self.assertEqual(result["answer"], answer)
        self.assertIn("Hybrid search", result["trace"])
        self.assertEqual(result["mode"], "Local AI draft")
        self.assertEqual(result["warnings"], [])
        self.assertEqual(len(result["sources"]), 1)

    def test_citation_required_and_must_exist(self):
        for text in ("Uncited.", "Unknown [99].", "Partial [1] [Run]."):
            with self.subTest(text=text):
                self.post.side_effect = [plan("search_papers"), draft(text)]
                result = self.ask()
                self.assertTrue(result["warnings"])
                self.assertEqual(result["mode"], "Top passage")
                self.assertEqual(result["answer"], result["sources"][0]["text"] + " [1]")

    def test_unrecognized_tool_cannot_execute(self):
        self.post.return_value = plan("shell")
        with patch("subprocess.Popen") as process, patch("os.system") as system:
            result = self.ask()
            process.assert_not_called()
            system.assert_not_called()
        self.assertEqual(self.post.call_count, 1)
        self.assertTrue(result["warnings"])
        self.assertEqual(result["mode"], "Top passage")
        self.assertIsNone(result["run"])

    def test_tools_use_user_settings_and_require_run_citation(self):
        choice = plan("compare_policies", "compare_policies", "search_papers")
        choice["message"]["tool_calls"][0]["function"]["arguments"] = {"steps": 900}
        self.post.side_effect = [choice, draft("Synthetic result with no run citation [1].")]
        result = self.ask(settings={"steps": 25})
        self.assertEqual(result["run"]["steps"], 25)
        self.assertEqual(len(storage.history()), 1)
        self.assertTrue(result["sources"])
        self.assertTrue(result["warnings"])
        self.assertEqual(result["mode"], "Calculated summary")

    def test_ollama_unavailable(self):
        self.post.side_effect = httpx.ConnectError("offline")
        result = self.ask()
        self.assertEqual(result["mode"], "Top passage")
        self.assertIn("Simple routing", result["trace"])
        self.assertTrue(result["warnings"])

    def test_wrong_embedding_count_falls_back_to_word_matching(self):
        self.post.return_value = {"embeddings": [[1, 0]] * len(storage.passages())}
        with redirect_stdout(io.StringIO()):
            embed.index()
        self.post.side_effect = [
            plan("search_papers"), {"embeddings": []}, draft("Reuse cached features [1].")
        ]
        result = self.ask()
        self.assertIn("TF-IDF search", result["trace"])
        self.assertTrue(result["warnings"])
        self.assertEqual(result["mode"], "Local AI draft")
