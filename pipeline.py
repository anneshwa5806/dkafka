import json
import re
import requests
from typing import Dict, Any, List, Tuple, Callable, Optional
from config import HF_TOKEN, API_URL, DEFAULT_CODER_MODEL, DEFAULT_UX_ARCHITECT_MODEL, DEFAULT_MAX_TOKENS
import agents

class HuggingFaceClient:
    def __init__(self, api_key: str = HF_TOKEN):
        self.api_key = api_key
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    def chat_completion(self, messages: List[Dict[str, str]], model: str, temperature: float = 0.7, max_tokens: Optional[int] = DEFAULT_MAX_TOKENS) -> Dict[str, Any]:
        """Send a chat completion request to Hugging Face Serverless Inference API with automatic retries on connection failures."""
        import time
        if not self.api_key:
            raise ValueError("Hugging Face Token is not set. Please configure it in your .env file or enter it in the CLI.")
            
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        
        max_retries = 3
        backoff_factor = 2
        
        for attempt in range(max_retries):
            try:
                response = requests.post(
                    f"{API_URL}/chat/completions",
                    headers=self.headers,
                    json=payload,
                    timeout=120
                )
                response.raise_for_status()
                return response.json()
            except (requests.exceptions.RequestException, requests.exceptions.ChunkedEncodingError) as e:
                is_rate_limit = False
                retry_after = None
                
                # Detect HTTP 429 Rate Limit
                if hasattr(e, 'response') and e.response is not None:
                    if e.response.status_code == 429:
                        is_rate_limit = True
                        # Try to get Retry-After header
                        retry_after_header = e.response.headers.get("Retry-After")
                        if retry_after_header:
                            try:
                                retry_after = float(retry_after_header)
                            except ValueError:
                                pass
                        
                        # Try to get retry_after_seconds from response body
                        if not retry_after:
                            try:
                                detail = e.response.json()
                                if isinstance(detail, dict) and "error" in detail:
                                    metadata = detail["error"].get("metadata", {})
                                    if isinstance(metadata, dict):
                                        retry_after = metadata.get("retry_after_seconds") or metadata.get("retry_after_seconds_raw")
                            except (ValueError, AttributeError):
                                pass
                
                # If it's the last attempt, raise the error
                if attempt == max_retries - 1:
                    error_msg = f"API Request failed after {max_retries} attempts: {str(e)}"
                    if hasattr(e, 'response') and e.response is not None:
                        try:
                            error_detail = e.response.json()
                            error_msg += f" | Details: {json.dumps(error_detail)}"
                        except ValueError:
                            error_msg += f" | Status: {e.response.status_code} | Text: {e.response.text}"
                    raise RuntimeError(error_msg)
                
                # Determine sleep time
                if is_rate_limit:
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

def run_baseline_path(
    description: str,
    coder_model: str = DEFAULT_CODER_MODEL,
    client: Optional[HuggingFaceClient] = None
) -> Tuple[str, Dict[str, Any]]:
    """
    Path A: Simple Prompt.
    Sends the user's description to the coder model with a simple instruction to build the game.
    """
    if client is None:
        client = HuggingFaceClient()
        
    messages = [
        {"role": "system", "content": "You are an expert web developer. Your task is to build a complete, single-file HTML browser game (including all CSS and JS) based on the user's prompt. Return ONLY the complete HTML code. Do not include any introductory or concluding explanation."},
        {"role": "user", "content": f"Build a game based on this description: {description}"}
    ]
    
    response_json = client.chat_completion(messages, model=coder_model, temperature=0.7)
    
    raw_content = response_json["choices"][0]["message"]["content"]
    clean_html = extract_html(raw_content)
    
    usage = response_json.get("usage", {"prompt_tokens": 0, "completion_tokens": 0})
    
    log_data = {
        "path": "A (Baseline)",
        "model": coder_model,
        "prompt": description,
        "system_prompt": messages[0]["content"],
        "raw_response": raw_content,
        "clean_html": clean_html,
        "usage": usage
    }
    
    return clean_html, log_data

def run_structured_path(
    description: str,
    coder_model: str = DEFAULT_CODER_MODEL,
    ux_architect_model: str = DEFAULT_UX_ARCHITECT_MODEL,
    max_loops: int = 3,
    client: Optional[HuggingFaceClient] = None,
    progress_callback: Optional[Callable[[str, int], None]] = None
) -> Tuple[str, Dict[str, Any]]:
    """
    Path B: Structured Sequence.
    Executes a multi-agent sequence: UX Designer -> Architect -> Coder -> Verifier (Fix Loop).
    """
    if client is None:
        client = HuggingFaceClient()
        
    log_steps = []
    total_prompt_tokens = 0
    total_completion_tokens = 0
    
    def add_usage(resp_json: Dict[str, Any]):
        nonlocal total_prompt_tokens, total_completion_tokens
        u = resp_json.get("usage", {})
        total_prompt_tokens += u.get("prompt_tokens", 0)
        total_completion_tokens += u.get("completion_tokens", 0)

    # ----------------------------------------------------
    # Step 1: UX Designer
    # ----------------------------------------------------
    if progress_callback:
        progress_callback("UX Designer is reviewing game feel and aesthetics...", 1)
        
    ux_messages = [
        {"role": "system", "content": agents.UX_DESIGNER_SYSTEM},
        {"role": "user", "content": agents.UX_DESIGNER_USER_TEMPLATE.format(description=description)}
    ]
    
    ux_response = client.chat_completion(ux_messages, model=ux_architect_model, temperature=0.7)
    ux_spec = ux_response["choices"][0]["message"]["content"]
    add_usage(ux_response)
    
    log_steps.append({
        "step": "1_ux_designer",
        "model": ux_architect_model,
        "prompt": ux_messages[-1]["content"],
        "response": ux_spec,
        "usage": ux_response.get("usage", {})
    })

    # ----------------------------------------------------
    # Step 2: Architect
    # ----------------------------------------------------
    if progress_callback:
        progress_callback("Architect is designing code structure and data flow...", 2)
        
    arch_messages = [
        {"role": "system", "content": agents.ARCHITECT_SYSTEM},
        {"role": "user", "content": agents.ARCHITECT_USER_TEMPLATE.format(description=description, ux_spec=ux_spec)}
    ]
    
    arch_response = client.chat_completion(arch_messages, model=ux_architect_model, temperature=0.5)
    architect_spec = arch_response["choices"][0]["message"]["content"]
    add_usage(arch_response)
    
    log_steps.append({
        "step": "2_architect",
        "model": ux_architect_model,
        "prompt": arch_messages[-1]["content"],
        "response": architect_spec,
        "usage": arch_response.get("usage", {})
    })

    # ----------------------------------------------------
    # Step 3: Coder (Initial Draft)
    # ----------------------------------------------------
    if progress_callback:
        progress_callback("Coder is writing the initial game code...", 3)
        
    coder_messages = [
        {"role": "system", "content": agents.CODER_SYSTEM},
        {"role": "user", "content": agents.CODER_USER_TEMPLATE.format(description=description, ux_spec=ux_spec, architect_spec=architect_spec)}
    ]
    
    coder_response = client.chat_completion(coder_messages, model=coder_model, temperature=0.5)
    raw_code = coder_response["choices"][0]["message"]["content"]
    current_code = extract_html(raw_code)
    add_usage(coder_response)
    
    log_steps.append({
        "step": "3_coder_initial",
        "model": coder_model,
        "prompt": coder_messages[-1]["content"],
        "response": raw_code,
        "extracted_code": current_code,
        "usage": coder_response.get("usage", {})
    })

    # ----------------------------------------------------
    # Step 4: Verifier (The Fix Loop)
    # ----------------------------------------------------
    verified = False
    loop_count = 0
    fix_history = []
    
    while not verified and loop_count < max_loops:
        loop_count += 1
        if progress_callback:
            progress_callback(f"Verifier is auditing the code (Iteration {loop_count}/{max_loops})...", 4)
            
        verifier_messages = [
            {"role": "system", "content": agents.VERIFIER_SYSTEM},
            {"role": "user", "content": agents.VERIFIER_USER_TEMPLATE.format(
                description=description,
                ux_spec=ux_spec,
                architect_spec=architect_spec,
                code=current_code
            )}
        ]
        
        verifier_response = client.chat_completion(verifier_messages, model=coder_model, temperature=0.2)
        verifier_feedback = verifier_response["choices"][0]["message"]["content"].strip()
        add_usage(verifier_response)
        
        is_needs_fix = verifier_feedback.startswith("[NEEDS_FIX]")
        is_verified = verifier_feedback.startswith("[VERIFIED]")
        
        # Log this verifier step
        step_log = {
            "iteration": loop_count,
            "model": coder_model,
            "verifier_prompt": verifier_messages[-1]["content"],
            "verifier_feedback": verifier_feedback,
            "usage": verifier_response.get("usage", {})
        }
        
        if is_verified or not is_needs_fix:
            # If the model didn't output [NEEDS_FIX] (or explicitly output [VERIFIED]), we consider it good
            verified = True
            step_log["status"] = "verified"
            fix_history.append(step_log)
            break
            
        # It needs a fix! Re-trigger the Coder
        step_log["status"] = "needs_fix"
        
        if progress_callback:
            progress_callback(f"Verifier found issues. Coder is applying fixes (Iteration {loop_count}/{max_loops})...", 5)
            
        coder_fix_messages = [
            {"role": "system", "content": agents.CODER_SYSTEM},
            {"role": "user", "content": agents.CODER_FIX_USER_TEMPLATE.format(
                description=description,
                ux_spec=ux_spec,
                architect_spec=architect_spec,
                feedback=verifier_feedback,
                previous_code=current_code
            )}
        ]
        
        fix_response = client.chat_completion(coder_fix_messages, model=coder_model, temperature=0.4)
        raw_fixed_code = fix_response["choices"][0]["message"]["content"]
        current_code = extract_html(raw_fixed_code)
        add_usage(fix_response)
        
        step_log["coder_fix_prompt"] = coder_fix_messages[-1]["content"]
        step_log["coder_fix_response"] = raw_fixed_code
        step_log["coder_fix_extracted_code"] = current_code
        step_log["fix_usage"] = fix_response.get("usage", {})
        
        fix_history.append(step_log)

    # Gather final logging data
    log_data = {
        "path": "B (Structured)",
        "description": description,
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
        }
    }
    
    return current_code, log_data
