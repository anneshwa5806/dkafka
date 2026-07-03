import unittest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

import server


class TestServerAPI(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(server.app)

    @patch('server.config')
    def test_generate_missing_token(self, mock_config):
        mock_config.is_api_key_set.return_value = False
        resp = self.client.post('/generate', json={"game": "dino"})
        self.assertEqual(resp.status_code, 400)
        data = resp.json()
        self.assertIn('error', data['detail'])

    def test_generate_invalid_mode(self):
        """Test that invalid mode is rejected with a 422 ValidationError."""
        resp = self.client.post('/generate', json={"game": "dino", "mode": "invalid-mode"})
        self.assertEqual(resp.status_code, 422)
        data = resp.json()
        self.assertIn('error', data['detail'])
        self.assertIn('mode', data['detail']['detail'])

    @patch('server.pipeline')
    @patch('server.config')
    def test_generate_success(self, mock_config, mock_pipeline):
        import tempfile
        from pathlib import Path
        
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            mock_config.is_api_key_set.return_value = True
            mock_config.OUTPUT_DIR = tmp_path
            mock_config.LOGS_DIR = tmp_path
            mock_config.DEFAULT_CODER_MODEL = "coder-model"
            mock_config.DEFAULT_UX_ARCHITECT_MODEL = "ux-model"

            fake_html = "<!DOCTYPE html><html><body>game</body></html>"
            fake_log = {
                "ux_spec": "UX Spec",
                "architect_spec": "Architect Spec",
                "steps": [],
                "fix_loop_history": [],
                "verified": True,
            }

            mock_pipeline.run_structured_path.return_value = (fake_html, fake_log)

            resp = self.client.post('/generate', json={"game": "dino", "mode": "openrouter"})
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data['game'], 'dino')
            self.assertEqual(data['method'], 'structured')
            self.assertEqual(data['html'], fake_html)
            self.assertIn('output_path', data)
            self.assertIn('log_path', data)
            self.assertIn('phases', data)
            self.assertEqual(data['fallback_used'], False)
            self.assertEqual(data['fallback_reason'], '')

    @patch('server.pipeline')
    @patch('server.config')
    def test_generate_streaming(self, mock_config, mock_pipeline):
        """Test that stream=True returns text/event-stream with progress and result events."""
        import tempfile
        from pathlib import Path
        
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            mock_config.is_api_key_set.return_value = True
            mock_config.OUTPUT_DIR = tmp_path
            mock_config.LOGS_DIR = tmp_path
            mock_config.DEFAULT_CODER_MODEL = "coder-model"
            mock_config.DEFAULT_UX_ARCHITECT_MODEL = "ux-model"

            fake_html = "<!DOCTYPE html><html><body>game</body></html>"
            fake_log = {
                "ux_spec": "UX Spec",
                "architect_spec": "Architect Spec",
                "steps": [],
                "fix_loop_history": [],
                "verified": True,
            }

            # Define side effect to call the callback, then return
            def run_mock(description, coder_model, ux_architect_model, max_loops, progress_callback=None):
                if progress_callback:
                    progress_callback("Mock progress", 1, "some info")
                return fake_html, fake_log

            mock_pipeline.run_structured_path.side_effect = run_mock

            resp = self.client.post('/generate', json={"game": "dino", "mode": "openrouter", "stream": True})
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.headers.get("content-type"), "text/event-stream; charset=utf-8")
            
            # Read streaming response chunks
            events = resp.text.strip().split("\n\n")
            self.assertTrue(len(events) >= 2)
            
            # First event should be progress
            self.assertIn("event: progress", events[0])
            self.assertIn("Mock progress", events[0])
            
            # Last event should be result
            self.assertIn("event: result", events[-1])
            self.assertIn(fake_html, events[-1])


if __name__ == '__main__':
    unittest.main()
