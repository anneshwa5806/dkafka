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
        """Test the baseline path (Path A) execution with mocked API call."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        
        mock_response = {
            "choices": [
                {
                    "message": {
                        "content": "```html\n<!DOCTYPE html><html></html>\n```"
                    }
                }
            ],
            "usage": {
                "prompt_tokens": 10,
                "completion_tokens": 20
            }
        }
        mock_client.chat_completion.return_value = mock_response
        
        html, log_data = pipeline.run_baseline_path("Test Game Prompt", client=mock_client)
        
        self.assertEqual(html, "<!DOCTYPE html><html></html>")
        self.assertEqual(log_data["path"], "A (Baseline)")
        self.assertEqual(log_data["usage"]["prompt_tokens"], 10)
        self.assertEqual(log_data["usage"]["completion_tokens"], 20)
        mock_client.chat_completion.assert_called_once()

    @patch('pipeline.HuggingFaceClient')
    def test_run_structured_path_verified_immediately(self, mock_client_class):
        """Test the structured path (Path B) when verified on the first try."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        
        # Mock responses for UX, Architect, Coder, and Verifier (Verified immediately)
        mock_client.chat_completion.side_effect = [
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
        self.assertEqual(log["total_usage"]["total_tokens"], 170)  # 5+10+10+15+20+50+50+10 = 170
        self.assertEqual(len(log["steps"]), 3)  # UX, Architect, Coder
        self.assertEqual(len(log["fix_loop_history"]), 1)  # 1 verifier check

    @patch('pipeline.HuggingFaceClient')
    def test_run_structured_path_needs_fix_then_verified(self, mock_client_class):
        """Test the structured path (Path B) when Verifier triggers a fix and then verifies it."""
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client
        
        # Mock responses:
        # 1. UX Designer
        # 2. Architect
        # 3. Coder (Initial Draft)
        # 4. Verifier (Needs Fix)
        # 5. Coder (Fix)
        # 6. Verifier (Verified)
        mock_client.chat_completion.side_effect = [
            # UX
            {"choices": [{"message": {"content": "UX Spec"}}], "usage": {"prompt_tokens": 5, "completion_tokens": 5}},
            # Architect
            {"choices": [{"message": {"content": "Architect Spec"}}], "usage": {"prompt_tokens": 5, "completion_tokens": 5}},
            # Coder Initial
            {"choices": [{"message": {"content": "```html\nDraft 1\n```"}}], "usage": {"prompt_tokens": 10, "completion_tokens": 10}},
            # Verifier 1 (Needs Fix)
            {"choices": [{"message": {"content": "[NEEDS_FIX]\n- Add a restart button."}}], "usage": {"prompt_tokens": 20, "completion_tokens": 10}},
            # Coder Fix
            {"choices": [{"message": {"content": "```html\nDraft 2 with restart\n```"}}], "usage": {"prompt_tokens": 25, "completion_tokens": 15}},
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
        
        self.assertEqual(html, "Draft 2 with restart")
        self.assertTrue(log["verified"])
        self.assertEqual(log["total_loops_run"], 2)
        self.assertEqual(log["total_usage"]["total_tokens"], 145)
        self.assertEqual(len(log["fix_loop_history"]), 2)
        self.assertEqual(log["fix_loop_history"][0]["status"], "needs_fix")
        self.assertEqual(log["fix_loop_history"][1]["status"], "verified")

if __name__ == '__main__':
    unittest.main()
