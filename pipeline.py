import json
import re
import os
import requests
from typing import Dict, Any, List, Tuple, Callable, Optional
import config
import agents

class HuggingFaceClient:
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key if api_key is not None else config.OPENROUTER_API_KEY
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    def chat_completion(self, messages: List[Dict[str, str]], model: str, temperature: float = 0.7, max_tokens: Optional[int] = None) -> Dict[str, Any]:
        """Send a chat completion request to OpenRouter API with automatic retries on connection failures."""
        import time
        if "openrouter.ai" in config.API_URL.lower() and not self.api_key:
            raise ValueError("OpenRouter API Key is not set. Please configure it in your .env file or enter it in the CLI.")
            
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature
        }
        
        resolved_max_tokens = max_tokens if max_tokens is not None else config.DEFAULT_MAX_TOKENS
        if resolved_max_tokens is not None:
            payload["max_tokens"] = resolved_max_tokens
        
        max_retries = 3
        backoff_factor = 2
        
        for attempt in range(max_retries):
            try:
                response = requests.post(
                    f"{config.API_URL}/chat/completions",
                    headers=self.headers,
                    json=payload,
                    timeout=120
                )
                
                # Check status code before raise_for_status to avoid retry on non-retryable codes (400, 401, 403, 404)
                status_code = response.status_code
                if status_code in [400, 401, 403, 404]:
                    try:
                        err_json = response.json()
                        err_detail = json.dumps(err_json)
                    except ValueError:
                        err_detail = response.text
                    raise RuntimeError(f"Non-retryable API HTTP error {status_code}: {err_detail}")
                
                response.raise_for_status()
                resp_json = response.json()
                
                # Validate response JSON shape before accessing it
                if not isinstance(resp_json, dict) or "choices" not in resp_json:
                    raise RuntimeError(f"Malformed API response (missing 'choices'): {json.dumps(resp_json)}")
                choices = resp_json["choices"]
                if not isinstance(choices, list) or len(choices) == 0:
                    raise RuntimeError(f"Malformed API response ('choices' is empty or not a list): {json.dumps(resp_json)}")
                if "message" not in choices[0] or "content" not in choices[0]["message"]:
                    raise RuntimeError(f"Malformed API response (missing 'message.content'): {json.dumps(resp_json)}")
                
                return resp_json
                
            except requests.exceptions.RequestException as e:
                # Determine status code if available
                status_code = None
                if hasattr(e, 'response') and e.response is not None:
                    status_code = e.response.status_code
                
                # Raise immediately on non-retryable codes
                if status_code in [400, 401, 403, 404]:
                    try:
                        err_detail = json.dumps(e.response.json())
                    except Exception:
                        err_detail = e.response.text
                    raise RuntimeError(f"API HTTP error {status_code}: {err_detail}") from e
                
                is_rate_limit = (status_code == 429)
                
                # If it's the last attempt, raise the error
                if attempt == max_retries - 1:
                    error_msg = f"API Request failed after {max_retries} attempts: {str(e)}"
                    if status_code is not None:
                        try:
                            error_detail = e.response.json()
                            error_msg += f" | Details: {json.dumps(error_detail)}"
                        except ValueError:
                            error_msg += f" | Status: {status_code} | Text: {e.response.text}"
                    raise RuntimeError(error_msg) from e
                
                # Determine sleep time
                if is_rate_limit:
                    retry_after = None
                    retry_after_header = e.response.headers.get("Retry-After")
                    if retry_after_header:
                        try:
                            retry_after = float(retry_after_header)
                        except ValueError:
                            pass
                    if not retry_after:
                        try:
                            detail = e.response.json()
                            if isinstance(detail, dict) and "error" in detail:
                                metadata = detail["error"].get("metadata", {})
                                if isinstance(metadata, dict):
                                    retry_after = metadata.get("retry_after_seconds") or metadata.get("retry_after_seconds_raw")
                        except Exception:
                            pass
                    sleep_time = float(retry_after) + 1.0 if retry_after else 10.0
                    print(f"\n[Rate Limit] Too many requests. Waiting for {sleep_time:.2f} seconds before retrying...")
                else:
                    sleep_time = backoff_factor ** attempt
                
                time.sleep(sleep_time)

def extract_html(text: str) -> str:
    """Extract HTML code from LLM response, handling markdown blocks or raw HTML."""
    text_clean = text.strip()
    
    # 1. Try to find ```html ... ```
    html_match = re.search(r"```html\s*(.*?)\s*```", text_clean, re.DOTALL | re.IGNORECASE)
    if html_match:
        return html_match.group(1).strip()
        
    # 2. Try to find general ``` ... ``` that contains html
    code_match = re.search(r"```\s*(<!DOCTYPE html>.*?)\s*```", text_clean, re.DOTALL | re.IGNORECASE)
    if code_match:
        return code_match.group(1).strip()
        
    # 3. Try to find <html> ... </html> or <!DOCTYPE html> ... </html>
    html_tag_match = re.search(r"(<!DOCTYPE html>.*?</html>)", text_clean, re.DOTALL | re.IGNORECASE)
    if html_tag_match:
        return html_tag_match.group(1).strip()
        
    html_tag_match2 = re.search(r"(<html.*?</html>)", text_clean, re.DOTALL | re.IGNORECASE)
    if html_tag_match2:
        return html_tag_match2.group(1).strip()
        
    # 4. Handle truncated markdown blocks (e.g. starts with ```html or ``` but lacks closing ```)
    if text_clean.lower().startswith("```html"):
        text_clean = re.sub(r"^```html\s*", "", text_clean, flags=re.IGNORECASE).strip()
    elif text_clean.startswith("```"):
        text_clean = re.sub(r"^```\s*", "", text_clean).strip()
        
    if text_clean.endswith("```"):
        text_clean = text_clean[:-3].strip()
        
    return text_clean

def check_javascript_syntax(js_content: str) -> Optional[str]:
    """Runs node --check on javascript content if node is available."""
    import subprocess
    import tempfile
    import shutil
    if shutil.which("node") is None:
        return None  # Node not available, skip syntax check
    
    with tempfile.NamedTemporaryFile(suffix=".js", delete=False, mode="w", encoding="utf-8") as f:
        f.write(js_content)
        temp_name = f.name
        
    try:
        res = subprocess.run(["node", "--check", temp_name], capture_output=True, text=True, timeout=5)
        if res.returncode != 0:
            err = res.stderr.replace(temp_name, "script.js")
            return err
    except Exception as e:
        return f"Syntax check execution failed: {str(e)}"
    finally:
        try:
            os.unlink(temp_name)
        except Exception:
            pass
    return None

def programmatic_pre_check(html_code: str) -> Tuple[bool, Optional[str]]:
    """Runs cheap local syntax and structure checks on HTML and JS."""
    html_stripped = html_code.strip()
    if not html_stripped.lower().endswith("</html>"):
        return False, "Code does not end with </html>. It may have been truncated during generation."
        
    # Check balanced script/style tags
    open_scripts = len(re.findall(r"<script\b", html_stripped, re.IGNORECASE))
    close_scripts = len(re.findall(r"</script\s*>", html_stripped, re.IGNORECASE))
    if open_scripts != close_scripts:
        return False, f"Unbalanced <script> tags: found {open_scripts} opening and {close_scripts} closing tags."
        
    open_styles = len(re.findall(r"<style\b", html_stripped, re.IGNORECASE))
    close_styles = len(re.findall(r"</style\s*>", html_stripped, re.IGNORECASE))
    if open_styles != close_styles:
        return False, f"Unbalanced <style> tags: found {open_styles} opening and {close_styles} closing tags."
        
    # Extract javascript for node syntax check if available
    script_contents = []
    for m in re.finditer(r"<script\b[^>]*>(.*?)</script\s*>", html_stripped, re.DOTALL | re.IGNORECASE):
        script_contents.append(m.group(1))
        
    if script_contents:
        combined_js = "\n".join(script_contents)
        syntax_err = check_javascript_syntax(combined_js)
        if syntax_err:
            return False, f"JavaScript syntax error:\n{syntax_err}"
            
    return True, None

def run_baseline_path(
    description: str,
    coder_model: Optional[str] = None,
    client: Optional[HuggingFaceClient] = None
) -> Tuple[str, Dict[str, Any]]:
    """Path A: Simple Prompt. Baseline path removed."""
    raise RuntimeError("Baseline path removed. Use run_structured_path for structured generation.")

def run_structured_path(
    description: str,
    coder_model: Optional[str] = None,
    ux_architect_model: Optional[str] = None,
    max_loops: int = 3,
    client: Optional[HuggingFaceClient] = None,
    progress_callback: Optional[Callable[[str, int, Optional[str]], None]] = None,
    max_token_cap: int = 30000
) -> Tuple[str, Dict[str, Any]]:
    """
    Path B: Structured Sequence (UX Designer -> Architect -> Coder -> Verifier Loop)
    optimized for genre-awareness, robustness, and token-efficiency.
    """
    if coder_model is None:
        coder_model = config.DEFAULT_CODER_MODEL
    if ux_architect_model is None:
        ux_architect_model = config.DEFAULT_UX_ARCHITECT_MODEL

    if client is None:
        client = HuggingFaceClient()

    log_steps: List[Dict[str, Any]] = []
    total_prompt_tokens = 0
    total_completion_tokens = 0

    def add_usage(resp_json: Dict[str, Any]):
        nonlocal total_prompt_tokens, total_completion_tokens
        u = resp_json.get("usage", {})
        total_prompt_tokens += u.get("prompt_tokens", 0)
        total_completion_tokens += u.get("completion_tokens", 0)
        
        # Enforce token expenditure hard cap
        total_tokens_spent = total_prompt_tokens + total_completion_tokens
        if total_tokens_spent > max_token_cap:
            raise RuntimeError(f"Token usage limit exceeded: Spent {total_tokens_spent} tokens, cap is {max_token_cap}.")

    # ----------------------------------------------------
    # Genre Classification Phase (Fast & Cheap)
    # ----------------------------------------------------
    if progress_callback:
        progress_callback("Classifying game genre...", 0, None)
        
    classify_messages = [
        {"role": "system", "content": agents.GENRE_CLASSIFIER_SYSTEM},
        {"role": "user", "content": agents.GENRE_CLASSIFIER_USER_TEMPLATE.format(description=description)}
    ]
    
    try:
        classify_response = client.chat_completion(classify_messages, model=ux_architect_model, temperature=0.0, max_tokens=20)
        genre = classify_response["choices"][0]["message"]["content"].strip().lower()
        genre = re.sub(r"[^a-z_]", "", genre)
        add_usage(classify_response)
        
        valid_genres = ["board_grid", "physics_runner_platformer", "puzzle_match", "shooter", "card_turn_based", "general"]
        if genre not in valid_genres:
            genre = "general"
    except Exception as e:
        print(f"Genre classification failed, falling back to general: {e}")
        genre = "general"

    genre_blueprint = agents.GENRE_BLUEPRINTS.get(genre, agents.GENRE_BLUEPRINTS["general"])
    
    budget_map = {
        "board_grid": 300,
        "physics_runner_platformer": 450,
        "puzzle_match": 400,
        "shooter": 450,
        "card_turn_based": 350,
        "general": 350
    }
    budget_lines = budget_map.get(genre, 350)

    if progress_callback:
        progress_callback(f"Classified genre as: {genre.replace('_', ' ').upper()}", 0, genre)

    # ----------------------------------------------------
    # Phase 1: UX Designer
    # ----------------------------------------------------
    if progress_callback:
        progress_callback("UX Designer is reviewing game feel and aesthetics...", 1, None)

    ux_messages = [
        {"role": "system", "content": agents.UX_DESIGNER_SYSTEM},
        {"role": "user", "content": agents.UX_DESIGNER_USER_TEMPLATE.format(description=description)}
    ]

    ux_response = client.chat_completion(ux_messages, model=ux_architect_model, temperature=0.7, max_tokens=800)
    ux_spec = ux_response["choices"][0]["message"]["content"]
    add_usage(ux_response)

    if progress_callback:
        progress_callback("UX Designer specifications generated", 1, ux_spec)

    log_steps.append({
        "step": "1_ux_designer",
        "model": ux_architect_model,
        "prompt": ux_messages[-1]["content"],
        "response": ux_spec,
        "usage": ux_response.get("usage", {})
    })

    # ----------------------------------------------------
    # Phase 2: Architect
    # ----------------------------------------------------
    if progress_callback:
        progress_callback("Architect is designing code structure and data flow...", 2, None)

    arch_messages = [
        {"role": "system", "content": agents.ARCHITECT_SYSTEM},
        {"role": "user", "content": agents.ARCHITECT_USER_TEMPLATE.format(
            description=description,
            ux_spec=ux_spec,
            genre=genre.replace('_', ' ').title(),
            genre_blueprint=genre_blueprint
        )}
    ]

    arch_response = client.chat_completion(arch_messages, model=ux_architect_model, temperature=0.5, max_tokens=4000)
    architect_spec = arch_response["choices"][0]["message"]["content"]
    add_usage(arch_response)

    if progress_callback:
        progress_callback("Architect blueprint generated", 2, architect_spec)

    log_steps.append({
        "step": "2_architect",
        "model": ux_architect_model,
        "prompt": arch_messages[-1]["content"],
        "response": architect_spec,
        "usage": arch_response.get("usage", {})
    })

    # ----------------------------------------------------
    # Phase 3: Coder (Initial Draft)
    # ----------------------------------------------------
    if progress_callback:
        progress_callback("Coder is writing the initial game code...", 3, None)

    coder_messages = [
        {"role": "system", "content": agents.CODER_SYSTEM.format(budget_lines=budget_lines)},
        {"role": "user", "content": agents.CODER_USER_TEMPLATE.format(
            description=description,
            ux_spec=ux_spec,
            architect_spec=architect_spec
        )}
    ]

    coder_response = client.chat_completion(coder_messages, model=coder_model, temperature=0.5, max_tokens=8192)
    raw_code = coder_response["choices"][0]["message"]["content"]
    current_code = extract_html(raw_code)
    add_usage(coder_response)

    if progress_callback:
        progress_callback("Coder initial code generated", 3, f"Initial game code generated successfully.\nCode length: {len(current_code)} characters.")

    log_steps.append({
        "step": "3_coder_initial",
        "model": coder_model,
        "prompt": coder_messages[-1]["content"],
        "response": raw_code,
        "extracted_code": current_code,
        "usage": coder_response.get("usage", {})
    })

    # ----------------------------------------------------
    # Phase 4: Verifier (Fix Loop)
    # ----------------------------------------------------
    verified = False
    loop_count = 0
    fix_history: List[Dict[str, Any]] = []

    while not verified and loop_count < max_loops:
        loop_count += 1
        if progress_callback:
            progress_callback(f"Verifier is auditing the code (Iteration {loop_count}/{max_loops})...", 4, None)

        # 1. Programmatic pre-check first
        pre_pass, pre_err = programmatic_pre_check(current_code)
        
        if not pre_pass:
            # Programmatic precheck failed, skip LLM call
            verifier_feedback = f"[NEEDS_FIX] Programmatic structural/syntax check failed:\n{pre_err}"
            is_verified = False
            is_needs_fix = True
            
            step_log = {
                "iteration": loop_count,
                "model": "programmatic_pre_check",
                "verifier_prompt": "Programmatic structural verification",
                "verifier_feedback": verifier_feedback,
                "status": "needs_fix",
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
            }
            if progress_callback:
                progress_callback(f"Programmatic audit failed (Iteration {loop_count}/{max_loops})", 4, verifier_feedback)
        else:
            # 2. Run LLM verifier since precheck passed
            verifier_messages = [
                {"role": "system", "content": agents.VERIFIER_SYSTEM},
                {"role": "user", "content": agents.VERIFIER_USER_TEMPLATE.format(
                    description=description,
                    ux_spec=ux_spec,
                    architect_spec=architect_spec,
                    code=current_code
                )}
            ]

            verifier_response = client.chat_completion(verifier_messages, model=coder_model, temperature=0.2, max_tokens=800)
            verifier_feedback = verifier_response["choices"][0]["message"]["content"].strip()
            add_usage(verifier_response)

            if progress_callback:
                progress_callback(f"Verifier LLM audit completed (Iteration {loop_count}/{max_loops})", 4, verifier_feedback)

            is_needs_fix = verifier_feedback.startswith("[NEEDS_FIX]")
            is_verified = verifier_feedback.startswith("[VERIFIED]")

            # Attempt a single retry if neither tag is present
            if not is_needs_fix and not is_verified:
                retry_messages = verifier_messages + [
                    {"role": "assistant", "content": verifier_feedback},
                    {"role": "user", "content": "Please start your response with either [VERIFIED] or [NEEDS_FIX] to indicate the verification status."}
                ]
                try:
                    retry_response = client.chat_completion(retry_messages, model=coder_model, temperature=0.2, max_tokens=800)
                    verifier_feedback = retry_response["choices"][0]["message"]["content"].strip()
                    add_usage(retry_response)
                    is_needs_fix = verifier_feedback.startswith("[NEEDS_FIX]")
                    is_verified = verifier_feedback.startswith("[VERIFIED]")
                except Exception:
                    pass

                # If still ambiguous, treat as needs_fix
                if not is_needs_fix and not is_verified:
                    verifier_feedback = f"[NEEDS_FIX] Verifier returned ambiguous response:\n{verifier_feedback}"
                    is_needs_fix = True

            step_log = {
                "iteration": loop_count,
                "model": coder_model,
                "verifier_prompt": verifier_messages[-1]["content"],
                "verifier_feedback": verifier_feedback,
                "status": "verified" if is_verified else "needs_fix",
                "usage": verifier_response.get("usage", {})
            }

        if is_verified:
            verified = True
            fix_history.append(step_log)
            break

        # Needs fix: prepare coder fix prompt (keep only current code + current verifier feedback)
        if progress_callback:
            progress_callback(f"Verifier found issues. Coder is applying fixes (Iteration {loop_count}/{max_loops})...", 5, None)

        coder_fix_messages = [
            {"role": "system", "content": agents.CODER_SYSTEM.format(budget_lines=budget_lines)},
            {"role": "user", "content": agents.CODER_FIX_USER_TEMPLATE.format(
                description=description,
                ux_spec=ux_spec,
                architect_spec=architect_spec,
                feedback=verifier_feedback,
                previous_code=current_code
            )}
        ]

        fix_response = client.chat_completion(coder_fix_messages, model=coder_model, temperature=0.4, max_tokens=8192)
        raw_fixed_code = fix_response["choices"][0]["message"]["content"]
        current_code = extract_html(raw_fixed_code)
        add_usage(fix_response)

        if progress_callback:
            progress_callback(f"Coder fix applied (Iteration {loop_count}/{max_loops})", 5, f"Fixed code generated successfully.\nCode length: {len(current_code)} characters.")

        step_log["coder_fix_prompt"] = coder_fix_messages[-1]["content"]
        step_log["coder_fix_response"] = raw_fixed_code
        step_log["coder_fix_extracted_code"] = current_code
        step_log["fix_usage"] = fix_response.get("usage", {})

        fix_history.append(step_log)

    log_data = {
        "path": "B (Structured)",
        "description": description,
        "genre": genre,
        "ux_spec": ux_spec,
        "architect_spec": architect_spec,
        "steps": log_steps,
        "fix_loop_history": fix_history,
        "verified": verified,
        "total_loops_run": loop_count,
        "total_usage": {
            "prompt_tokens": total_prompt_tokens,
            "completion_tokens": total_completion_tokens,
            "total_tokens": total_prompt_tokens + total_completion_tokens
        },
        "model": {
            "ux_architect": ux_architect_model,
            "coder": coder_model
        }
    }

    return current_code, log_data
