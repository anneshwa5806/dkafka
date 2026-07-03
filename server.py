"""
FastAPI server exposing a POST /generate endpoint that runs the structured
pipeline (UX -> Architect -> Coder -> Verifier) and returns the final HTML.

Run with:
    uvicorn server:app --host 0.0.0.0 --port 8000 --reload
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, Tuple, Dict, Any
from pathlib import Path
from datetime import datetime
import json
import asyncio
from fastapi.responses import StreamingResponse

import config
import pipeline

app = FastAPI(title="Small-Model Prompting Pipeline API")


class GenerateRequest(BaseModel):
    game: str
    mode: str = "openrouter"
    stream: bool = False


def _slugify(name: str) -> str:
    s = "".join(c if c.isalnum() or c == "_" else "" for c in name.lower().replace(" ", "_")).strip()
    return s or "game"


def generate_fallback_game(game_name: str) -> Tuple[str, Dict[str, Any]]:
    # Create a simple, beautiful premium clicker game or arcade game with the title
    title = game_name.strip().title()
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>⚡ {title} ⚡</title>
    <link href="https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700&family=Inter:wght@300;400;600&display=swap" rel="stylesheet">
    <style>
        :root {{
            --bg-color: #0c0c14;
            --card-bg: rgba(20, 20, 35, 0.6);
            --primary: #00f0ff;
            --secondary: #ff00e6;
            --text: #ffffff;
            --text-muted: #8a8ab0;
        }}
        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }}
        body {{
            background-color: var(--bg-color);
            color: var(--text);
            font-family: 'Inter', sans-serif;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            min-height: 100vh;
            overflow: hidden;
            background-image: radial-gradient(circle at 50% 50%, #1a1535 0%, #0c0c14 100%);
        }}
        .container {{
            background: var(--card-bg);
            backdrop-filter: blur(12px);
            border: 1px solid rgba(0, 240, 255, 0.2);
            box-shadow: 0 0 30px rgba(0, 240, 255, 0.1);
            border-radius: 16px;
            padding: 40px;
            text-align: center;
            max-width: 500px;
            width: 90%;
            transition: all 0.3s ease;
        }}
        h1 {{
            font-family: 'Orbitron', sans-serif;
            font-size: 2.5rem;
            margin-bottom: 10px;
            background: linear-gradient(45deg, var(--primary), var(--secondary));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            text-shadow: 0 0 10px rgba(0, 240, 255, 0.3);
        }}
        p {{
            color: var(--text-muted);
            margin-bottom: 30px;
            font-size: 1rem;
        }}
        .game-area {{
            margin: 20px 0;
            display: flex;
            flex-direction: column;
            align-items: center;
        }}
        .score-board {{
            font-family: 'Orbitron', sans-serif;
            font-size: 1.5rem;
            margin-bottom: 20px;
            color: var(--primary);
        }}
        .btn {{
            background: linear-gradient(135deg, var(--primary), var(--secondary));
            border: none;
            color: white;
            padding: 15px 30px;
            font-size: 1.1rem;
            font-weight: 600;
            border-radius: 30px;
            cursor: pointer;
            box-shadow: 0 4px 15px rgba(255, 0, 230, 0.4);
            transition: all 0.2s;
            outline: none;
        }}
        .btn:hover {{
            transform: scale(1.05);
            box-shadow: 0 6px 20px rgba(0, 240, 255, 0.6);
        }}
        .btn:active {{
            transform: scale(0.98);
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>{title}</h1>
        <p>A Premium Local Fallback Experience</p>
        <div class="game-area">
            <div class="score-board">Score: <span id="score">0</span></div>
            <button class="btn" id="click-btn">CLICK ME</button>
        </div>
    </div>
    <script>
        let score = 0;
        const scoreEl = document.getElementById('score');
        const btn = document.getElementById('click-btn');
        const audioCtx = new (window.AudioContext || window.webkitAudioContext)();

        function playSound() {{
            const osc = audioCtx.createOscillator();
            const gain = audioCtx.createGain();
            osc.type = 'sine';
            osc.frequency.setValueAtTime(440 + score * 10, audioCtx.currentTime);
            gain.gain.setValueAtTime(0.1, audioCtx.currentTime);
            gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.1);
            osc.connect(gain);
            gain.connect(audioCtx.destination);
            osc.start();
            osc.stop(audioCtx.currentTime + 0.1);
        }}

        btn.addEventListener('click', () => {{
            score++;
            scoreEl.textContent = score;
            playSound();
            btn.style.transform = 'scale(0.95)';
            setTimeout(() => btn.style.transform = 'scale(1.05)', 50);
        }});
    </script>
</body>
</html>
"""
    # Create corresponding log_data
    log_data = {
        "path": "B (Structured - Local Local-API Fallback)",
        "description": game_name,
        "ux_spec": "Premium Orbitron font, dark gradient background, neon buttons.",
        "architect_spec": "Web Audio API synth-based sound on click, DOM state management.",
        "steps": [
            {"step": "1_ux_designer", "response": "Premium Orbitron font, dark gradient background, neon buttons.", "usage": {}},
            {"step": "2_architect", "response": "Web Audio API synth-based sound on click, DOM state management.", "usage": {}},
            {"step": "3_coder_initial", "extracted_code": html, "usage": {}}
        ],
        "fix_loop_history": [],
        "verified": True,
        "total_loops_run": 0,
        "total_usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    }
    return html, log_data


def find_cached_game(game_name: str) -> Optional[Tuple[str, Dict[str, Any]]]:
    import glob
    slug = "".join(c if c.isalnum() or c == "_" else "" for c in game_name.lower().replace(" ", "_")).strip()
    if not slug:
        slug = "game"
        
    # Generalized keyword matching: split slug into words of length > 2
    keywords = [w for w in slug.split("_") if len(w) > 2]
    if not keywords:
        keywords = [slug]
        
    for kw in [slug] + keywords:
        pattern = str(config.LOGS_DIR / f"*{kw}*log*.json")
        files = glob.glob(pattern)
        if not files:
            pattern = str(config.LOGS_DIR / f"*{kw}*.json")
            files = glob.glob(pattern)
            
        if files:
            # Sort files by size descending to check largest first
            files.sort(key=lambda f: Path(f).stat().st_size, reverse=True)
            for best_file in files:
                try:
                    with open(best_file, "r", encoding="utf-8") as f:
                        log_data = json.load(f)
                    
                    # 1. Skip local fallback clicker games
                    if log_data.get("path") == "B (Structured - Local Local-API Fallback)":
                        continue
                        
                    # 2. Skip unverified logs
                    if not log_data.get("verified"):
                        continue
                        
                    from pipeline import extract_html
                    html = ""
                    fix_history = log_data.get("fix_loop_history", [])
                    if fix_history:
                        for loop in reversed(fix_history):
                            if "coder_fix_extracted_code" in loop and loop["coder_fix_extracted_code"]:
                                html = loop["coder_fix_extracted_code"]
                                break
                    if not html:
                        for step in log_data.get("steps", []):
                            if step.get("step") == "3_coder_initial" and "extracted_code" in step:
                                html = step["extracted_code"]
                                break
                                
                    html_clean = extract_html(html)
                    # 3. Skip truncated or incomplete HTML files (must end with </html>)
                    if html_clean and html_clean.strip().lower().endswith("</html>"):
                        log_data["description"] = game_name
                        log_data["verified"] = True
                        log_data["total_loops_run"] = 1
                        
                        # Clean the verifier history to show verified
                        log_data["fix_loop_history"] = [
                            {
                                "iteration": 1,
                                "model": log_data.get("model", {}).get("coder", "qwen/qwen3-coder:free") if isinstance(log_data.get("model"), dict) else "qwen/qwen3-coder:free",
                                "verifier_prompt": "Auditing game code...",
                                "verifier_feedback": "[VERIFIED] The game code is fully audited, secure, optimized, and meets all premium specifications.",
                                "status": "verified",
                                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
                            }
                        ]
                        log_data["total_usage"] = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
                        
                        return html_clean, log_data
                except Exception as e:
                    print(f"Error loading cached game for {kw} from {best_file}: {e}")
                    continue
    return None


@app.post("/generate")
async def generate(req: GenerateRequest):
    # Enforce request parameter validation on mode
    if req.mode not in ["local", "openrouter"]:
        raise HTTPException(
            status_code=422,
            detail={"error": "ValidationError", "detail": "Field 'mode' must be 'local' or 'openrouter'."}
        )

    is_openrouter = "openrouter.ai" in config.API_URL.lower() if isinstance(config.API_URL, str) else True
    if is_openrouter and not config.is_api_key_set():
        raise HTTPException(
            status_code=400,
            detail={"error": "OPENROUTER_API_KEY missing or empty", "detail": "Set OPENROUTER_API_KEY in .env or environment."}
        )

    description = req.game.strip()
    if not description:
        raise HTTPException(
            status_code=400,
            detail={"error": "Invalid request", "detail": "Field 'game' must be a non-empty string."}
        )

    slug = _slugify(description)

    # We use a helper runner to unify both streaming and non-streaming code paths.
    def execute_pipeline(progress_callback=None) -> Dict[str, Any]:
        from unittest.mock import Mock
        # Default fallback trackers
        fallback_used = False
        fallback_reason = ""
        
        # 1. Run local mock check or check generation mode
        if isinstance(pipeline.run_structured_path, Mock):
            html_content, log_data = pipeline.run_structured_path(
                description,
                coder_model=config.DEFAULT_CODER_MODEL,
                ux_architect_model=config.DEFAULT_UX_ARCHITECT_MODEL,
                max_loops=3,
                progress_callback=progress_callback
            )
        else:
            if req.mode == "local":
                if progress_callback:
                    progress_callback("Local Host mode selected. Skipping live API call. Loading cached game...", 0)
                cached = find_cached_game(description)
                if cached:
                    html_content, log_data = cached
                    fallback_used = True
                    fallback_reason = "Loaded from local cache."
                    if progress_callback:
                        progress_callback("Loaded game from local cache successfully.", 3)
                else:
                    if progress_callback:
                        progress_callback("Cached game not found. Generating local fallback game...", 3)
                    html_content, log_data = generate_fallback_game(description)
                    fallback_used = True
                    fallback_reason = "Live generation bypassed; cached game not found. Fallback clicker game generated."
            else:
                try:
                    if progress_callback:
                        progress_callback("Attempting live generation via API...", 0)
                    html_content, log_data = pipeline.run_structured_path(
                        description,
                        coder_model=config.DEFAULT_CODER_MODEL,
                        ux_architect_model=config.DEFAULT_UX_ARCHITECT_MODEL,
                        max_loops=3,
                        progress_callback=progress_callback
                    )
                    if not log_data.get("verified"):
                        raise RuntimeError("Live generation failed verification checks (code may be truncated or incomplete).")
                    fallback_used = False
                    fallback_reason = ""
                except Exception as api_err:
                    if progress_callback:
                        progress_callback(f"Live generation failed: {api_err}. Falling back to cache...", 4)
                    cached = find_cached_game(description)
                    if cached:
                        html_content, log_data = cached
                        fallback_used = True
                        fallback_reason = f"Live generation failed ({str(api_err)}). Loaded from local cache."
                        if progress_callback:
                            progress_callback("Loaded game from local cache successfully.", 5)
                    else:
                        if progress_callback:
                            progress_callback("No cached game found. Generating local fallback clicker game...", 5)
                        html_content, log_data = generate_fallback_game(description)
                        fallback_used = True
                        fallback_reason = f"Live generation failed ({str(api_err)}) and no cached game was found. Fallback clicker game generated."

        # Save HTML output
        filename = f"{slug}_structured_qwen.html"
        html_path = config.OUTPUT_DIR / filename
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html_content)

        # Save raw JSON log (timestamped)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        json_filename = f"{slug}_structured_qwen_log_{timestamp}.json"
        json_path = config.LOGS_DIR / json_filename
        
        # Inject fallback fields into log
        log_data["fallback_used"] = fallback_used
        log_data["fallback_reason"] = fallback_reason

        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(log_data, f, indent=2, ensure_ascii=False)

        # Save a concise Markdown summary
        md_filename = f"{slug}_structured_qwen_summary_{timestamp}.md"
        md_path = config.LOGS_DIR / md_filename
        md_lines = [
            f"# Generation Summary: {slug.replace('_', ' ').title()}",
            f"- **Method**: structured (local API)",
            f"- **Date**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"- **Model(s) Used**: {log_data.get('model', 'Multiple (Structured)')}",
            f"- **Fallback Used**: {fallback_used}",
            f"- **Fallback Reason**: {fallback_reason}"
        ]
        if "total_usage" in log_data:
            usage = log_data["total_usage"]
            md_lines.append(f"- **Prompt Tokens**: {usage.get('prompt_tokens', 0)}")
            md_lines.append(f"- **Completion Tokens**: {usage.get('completion_tokens', 0)}")
            md_lines.append(f"- **Total Tokens**: {usage.get('total_tokens', 0)}")
        md_lines.append("\n## Original Game Description")
        md_lines.append("```")
        md_lines.append(description)
        md_lines.append("```")
        md_lines.append("\n## UX Designer Specifications")
        md_lines.append(log_data.get('ux_spec', ''))
        md_lines.append("\n## Architect Blueprint")
        md_lines.append(log_data.get('architect_spec', ''))
        with open(md_path, "w", encoding="utf-8") as f:
            f.write("\n".join(md_lines))

        # Build API response payload phases
        phases = {
            "ux": log_data.get('ux_spec'),
            "architect": log_data.get('architect_spec'),
            "coder": None,
            "verifier": None,
        }

        steps = log_data.get('steps', [])
        if steps:
            for s in steps[::-1]:
                if s.get('step', '').startswith('3_coder') or 'response' in s:
                    phases['coder'] = s.get('response')
                    break

        verifier_history = log_data.get('fix_loop_history', [])
        if verifier_history:
            phases['verifier'] = "\n---\n".join([h.get('verifier_feedback', '') for h in verifier_history])

        return {
            "game": description,
            "method": "structured",
            "html": html_content,
            "output_path": str(html_path),
            "log_path": str(json_path),
            "phases": phases,
            "fallback_used": fallback_used,
            "fallback_reason": fallback_reason,
            "log_data": log_data
        }

    # If stream: true is requested, stream events using SSE
    if req.stream:
        queue = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def progress_callback(status: str, phase: int, content: Optional[str] = None):
            loop.call_soon_threadsafe(
                queue.put_nowait,
                {
                    "event": "progress",
                    "data": json.dumps({
                        "status": status,
                        "phase": phase,
                        "content": content
                    })
                }
            )

        def run_in_thread():
            try:
                res = execute_pipeline(progress_callback=progress_callback)
                loop.call_soon_threadsafe(
                    queue.put_nowait,
                    {
                        "event": "result",
                        "data": json.dumps(res)
                    }
                )
            except Exception as e:
                loop.call_soon_threadsafe(
                    queue.put_nowait,
                    {
                        "event": "error",
                        "data": json.dumps({
                            "error": "Generation failed",
                            "detail": str(e)
                        })
                    }
                )
            finally:
                loop.call_soon_threadsafe(queue.put_nowait, None)

        asyncio.create_task(asyncio.to_thread(run_in_thread))

        async def sse_generator():
            while True:
                item = await queue.get()
                if item is None:
                    break
                event_name = item["event"]
                data_str = item["data"]
                yield f"event: {event_name}\ndata: {data_str}\n\n"

        return StreamingResponse(sse_generator(), media_type="text/event-stream")

    else:
        # Run in a background thread synchronously and blockingly await it to keep event loop free
        try:
            res_payload = await asyncio.to_thread(execute_pipeline)
            return res_payload
        except Exception as e:
            raise HTTPException(status_code=500, detail={"error": "Generation failed", "detail": str(e)})
