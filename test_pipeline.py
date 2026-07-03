import unittest
from unittest.mock import MagicMock, patch
import pipeline

class TestPromptingPipeline(unittest.TestCase):
    
    def test_extract_html_markdown_block(self):
        """Test extracting HTML from a markdown code block."""
        raw_text = (
            "Here is the game you requested:\n\n"
            "```html\n"
            "<!DOCTYPE html>\n"
            "<html>\n"
            "<head><title>Test Game</title></head>\n"
            "<body><h1>Hello World</h1></body>\n"
            "</html>\n"
            "```\n\n"
            "Hope you like it!"
        )
        expected = (
            "<!DOCTYPE html>\n"
            "<html>\n"
            "<head><title>Test Game</title></head>\n"
            "<body><h1>Hello World</h1></body>\n"
            "</html>"
        )
        self.assertEqual(pipeline.extract_html(raw_text), expected)

    def test_extract_html_raw(self):
        """Test extracting HTML when there are no markdown blocks."""
        raw_text = (
            "<!DOCTYPE html>\n"
            "<html>\n"
            "<head><title>Test Game</title></head>\n"
            "<body><h1>Hello World</h1></body>\n"
            "</html>"
        )
        self.assertEqual(pipeline.extract_html(raw_text), raw_text)

    def test_extract_html_tag_only(self):
        """Test extracting HTML starting with <html> tag."""
        raw_text = (
            "Some text before.\n"
            "<html>\n"
            "<head><title>Test Game</title></head>\n"
            "<body><h1>Hello World</h1></body>\n"
            "</html>\n"
            "Some text after."
        )
        expected = (
            "<html>\n"
            "<head><title>Test Game</title></head>\n"
            "<body><h1>Hello World</h1></body>\n"
            "</html>"
        )
        self.assertEqual(pipeline.extract_html(raw_text), expected)

    @patch('pipeline.HuggingFaceClient')
    def test_run_baseline_path(self, mock_client_class):
        # Baseline path removed; ensure calling it raises an informative error
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client

        with self.assertRaises(RuntimeError):
            pipeline.run_baseline_path("Test Game Prompt", client=mock_client)

    @patch('pipeline.HuggingFaceClient')
    def test_run_structured_path_verified_immediately(self, mock_client_class):
        """Test the structured path (Path B) when verified on the first try."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        
        # Mock responses for Genre Classifier, UX, Architect, Coder, and Verifier (Verified immediately)
        mock_client.chat_completion.side_effect = [
            # Genre Classifier
            {"choices": [{"message": {"content": "general"}}], "usage": {"prompt_tokens": 1, "completion_tokens": 1}},
            # UX Designer response
            {"choices": [{"message": {"content": "UX Spec"}}], "usage": {"prompt_tokens": 5, "completion_tokens": 10}},
            # Architect response
            {"choices": [{"message": {"content": "Architect Spec"}}], "usage": {"prompt_tokens": 10, "completion_tokens": 15}},
            # Coder response
            {"choices": [{"message": {"content": "```html\n<!DOCTYPE html><html></html>\n```"}}], "usage": {"prompt_tokens": 20, "completion_tokens": 50}},
            # Verifier response (Verified)
            {"choices": [{"message": {"content": "[VERIFIED] Looks perfect!"}}], "usage": {"prompt_tokens": 50, "completion_tokens": 10}}
        ]
        
        html, log = pipeline.run_structured_path(
            "Test Game Prompt",
            coder_model="coder-model",
            ux_architect_model="ux-model",
            max_loops=3,
            client=mock_client
        )
        
        self.assertEqual(html, "<!DOCTYPE html><html></html>")
        self.assertTrue(log["verified"])
        self.assertEqual(log["total_loops_run"], 1)
        self.assertEqual(log["total_usage"]["total_tokens"], 172)  # 1+1+5+10+10+15+20+50+50+10 = 172
        self.assertEqual(len(log["steps"]), 3)  # UX, Architect, Coder
        self.assertEqual(len(log["fix_loop_history"]), 1)  # 1 verifier check

    @patch('pipeline.HuggingFaceClient')
    def test_run_structured_path_needs_fix_then_verified(self, mock_client_class):
        """Test the structured path (Path B) when Verifier triggers a fix and then verifies it."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        
        # Mock responses:
        # 1. Genre Classifier
        # 2. UX Designer
        # 3. Architect
        # 4. Coder (Initial Draft)
        # 5. Verifier (Needs Fix)
        # 6. Coder (Fix)
        # 7. Verifier (Verified)
        mock_client.chat_completion.side_effect = [
            # Genre Classifier
            {"choices": [{"message": {"content": "general"}}], "usage": {"prompt_tokens": 1, "completion_tokens": 1}},
            # UX
            {"choices": [{"message": {"content": "UX Spec"}}], "usage": {"prompt_tokens": 5, "completion_tokens": 5}},
            # Architect
            {"choices": [{"message": {"content": "Architect Spec"}}], "usage": {"prompt_tokens": 5, "completion_tokens": 5}},
            # Coder Initial
            {"choices": [{"message": {"content": "```html\n<!DOCTYPE html><html>Draft 1</html>\n```"}}], "usage": {"prompt_tokens": 10, "completion_tokens": 10}},
            # Verifier 1 (Needs Fix)
            {"choices": [{"message": {"content": "[NEEDS_FIX]\n- Add a restart button."}}], "usage": {"prompt_tokens": 20, "completion_tokens": 10}},
            # Coder Fix
            {"choices": [{"message": {"content": "```html\n<!DOCTYPE html><html>Draft 2 with restart</html>\n```"}}], "usage": {"prompt_tokens": 25, "completion_tokens": 15}},
            # Verifier 2 (Verified)
            {"choices": [{"message": {"content": "[VERIFIED] Checked."}}], "usage": {"prompt_tokens": 30, "completion_tokens": 5}}
        ]
        
        html, log = pipeline.run_structured_path(
            "Test Game Prompt",
            coder_model="coder-model",
            ux_architect_model="ux-model",
            max_loops=3,
            client=mock_client
        )
        
        self.assertEqual(html, "<!DOCTYPE html><html>Draft 2 with restart</html>")
        self.assertTrue(log["verified"])
        self.assertEqual(log["total_loops_run"], 2)
        self.assertEqual(log["total_usage"]["total_tokens"], 147)
        self.assertEqual(len(log["fix_loop_history"]), 2)
        self.assertEqual(log["fix_loop_history"][0]["status"], "needs_fix")
        self.assertEqual(log["fix_loop_history"][1]["status"], "verified")

    @patch('pipeline.HuggingFaceClient')
    def test_single_system_message_per_phase(self, mock_client_class):
        """Test that each phase call only contains exactly one system message."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        
        # Mock responses for Genre Classifier, UX, Architect, Coder, and Verifier
        mock_client.chat_completion.side_effect = [
            # Genre Classifier
            {"choices": [{"message": {"content": "physics_runner_platformer"}}]},
            # UX Designer
            {"choices": [{"message": {"content": "UX Spec"}}]},
            # Architect
            {"choices": [{"message": {"content": "Architect Spec"}}]},
            # Coder
            {"choices": [{"message": {"content": "```html\n<!DOCTYPE html><html></html>\n```"}}]},
            # Verifier
            {"choices": [{"message": {"content": "[VERIFIED] Perfect"}}]}
        ]
        
        pipeline.run_structured_path(
            "Runner Game",
            coder_model="coder-model",
            ux_architect_model="ux-model",
            max_loops=1,
            client=mock_client
        )
        
        # Check all calls to chat_completion
        for call_args in mock_client.chat_completion.call_args_list:
            messages = call_args[0][0]  # The first positional argument is the messages list
            system_msgs = [m for m in messages if m.get("role") == "system"]
            self.assertEqual(len(system_msgs), 1, f"Expected exactly 1 system message, got: {system_msgs}")

    @patch('pipeline.HuggingFaceClient')
    def test_verifier_ambiguous_response(self, mock_client_class):
        """Test that verifier feedback lacking both tags does not verify and gets retried/treated as needs_fix."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        
        # Mock responses:
        # 1. Genre Classifier
        # 2. UX
        # 3. Architect
        # 4. Coder
        # 5. Verifier (Ambiguous response)
        # 6. Verifier Retry (Still ambiguous)
        # 7. Coder Fix (because treated as needs_fix)
        # 8. Verifier (Verified)
        mock_client.chat_completion.side_effect = [
            {"choices": [{"message": {"content": "general"}}]},
            {"choices": [{"message": {"content": "UX Spec"}}]},
            {"choices": [{"message": {"content": "Architect Spec"}}]},
            {"choices": [{"message": {"content": "```html\n<!DOCTYPE html><html></html>\n```"}}]},
            # Verifier ambiguous
            {"choices": [{"message": {"content": "This code looks okay but please check the padding."}}]},
            # Verifier retry (still ambiguous)
            {"choices": [{"message": {"content": "Still ambiguous feedback."}}]},
            # Coder Fix
            {"choices": [{"message": {"content": "```html\n<!DOCTYPE html><html>Fixed</html>\n```"}}]},
            # Verifier final
            {"choices": [{"message": {"content": "[VERIFIED] Good now."}}]}
        ]
        
        html, log = pipeline.run_structured_path(
            "Ambiguous test game",
            coder_model="coder-model",
            ux_architect_model="ux-model",
            max_loops=2,
            client=mock_client
        )
        
        self.assertTrue(log["verified"])
        # Check that the first loop was marked as needs_fix due to ambiguous response
        self.assertEqual(log["fix_loop_history"][0]["status"], "needs_fix")
        self.assertIn("ambiguous response", log["fix_loop_history"][0]["verifier_feedback"].lower())

    @patch('pipeline.HuggingFaceClient')
    def test_runner_genre_end_to_end(self, mock_client_class):
        """Test end-to-end flow for physics_runner_platformer genre."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        
        mock_client.chat_completion.side_effect = [
            # Genre classifier
            {"choices": [{"message": {"content": "physics_runner_platformer"}}]},
            # UX
            {"choices": [{"message": {"content": "Neon aesthetics, high jump sounds"}}]},
            # Architect
            {"choices": [{"message": {"content": "Runner blueprint detailing player velocity and obstacles"}}]},
            # Coder
            {"choices": [{"message": {"content": "```html\n<!DOCTYPE html>\n<html>\n<head><style></style></head>\n<body><script></script></body>\n</html>\n```"}}]},
            # Verifier
            {"choices": [{"message": {"content": "[VERIFIED] Code matches runner specs."}}]}
        ]
        
        html, log = pipeline.run_structured_path(
            "Endless Cosmic Runner",
            coder_model="coder-model",
            ux_architect_model="ux-model",
            max_loops=3,
            client=mock_client
        )
        
        self.assertEqual(log["genre"], "physics_runner_platformer")
        self.assertTrue(log["verified"])
        self.assertIn("<!DOCTYPE html>", html)
        self.assertIn("</html>", html)

    @patch('pipeline.HuggingFaceClient')
    def test_shooter_genre_end_to_end(self, mock_client_class):
        """Test end-to-end flow for shooter genre."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        
        mock_client.chat_completion.side_effect = [
            # Genre classifier
            {"choices": [{"message": {"content": "shooter"}}]},
            # UX
            {"choices": [{"message": {"content": "Retro space background, laser sound sweeps"}}]},
            # Architect
            {"choices": [{"message": {"content": "Shooter blueprint detailing ship coordinates and bullets"}}]},
            # Coder
            {"choices": [{"message": {"content": "```html\n<!DOCTYPE html>\n<html>\n<head><style></style></head>\n<body><script></script></body>\n</html>\n```"}}]},
            # Verifier
            {"choices": [{"message": {"content": "[VERIFIED] Code matches shooter specs."}}]}
        ]
        
        html, log = pipeline.run_structured_path(
            "Galaxy Invaders Space Shooter",
            coder_model="coder-model",
            ux_architect_model="ux-model",
            max_loops=3,
            client=mock_client
        )
        
        self.assertEqual(log["genre"], "shooter")
        self.assertTrue(log["verified"])
        self.assertIn("<!DOCTYPE html>", html)
        self.assertIn("</html>", html)

if __name__ == '__main__':
    unittest.main()
