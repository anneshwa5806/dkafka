import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Tuple, Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt, Confirm
from rich.status import Status
from rich.markdown import Markdown

import config
import pipeline

console = Console()

def check_and_setup_api_key():
    """Ensure the OpenRouter API Key is configured, or bypass since we use the local FastAPI API."""
    if not config.is_api_key_set():
        console.print("[yellow]Note: OpenRouter API Key not set. Local FastAPI API is used for generation.[/yellow]\n")

def save_html_output(slug: str, method: str, html_content: str) -> Path:
    """Save the generated HTML file."""
    filename = f"{slug}_{method}_qwen.html"
    filepath = config.OUTPUT_DIR / filename
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html_content)
    return filepath

def save_log_data(slug: str, method: str, log_data: Dict[str, Any]) -> Tuple[Path, Path]:
    """Save raw JSON logs and a human-readable Markdown summary."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Save raw JSON
    json_filename = f"{slug}_{method}_qwen_log_{timestamp}.json"
    json_filepath = config.LOGS_DIR / json_filename
    with open(json_filepath, "w", encoding="utf-8") as f:
        json.dump(log_data, f, indent=2, ensure_ascii=False)
        
    # Generate and save Markdown summary
    md_filename = f"{slug}_{method}_qwen_summary_{timestamp}.md"
    md_filepath = config.LOGS_DIR / md_filename
    
    md_content = []
    md_content.append(f"# Generation Summary: {slug.replace('_', ' ').title()}")
    md_content.append(f"- **Method**: {log_data.get('path')}")
    md_content.append(f"- **Date**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    md_content.append(f"- **Model(s) Used**: {log_data.get('model', 'Multiple (Structured)')}")
    
    if "total_usage" in log_data:
        usage = log_data["total_usage"]
        md_content.append(f"- **Prompt Tokens**: {usage.get('prompt_tokens', 0)}")
        md_content.append(f"- **Completion Tokens**: {usage.get('completion_tokens', 0)}")
        md_content.append(f"- **Total Tokens**: {usage.get('total_tokens', 0)}")
    elif "usage" in log_data:
        usage = log_data["usage"]
        md_content.append(f"- **Prompt Tokens**: {usage.get('prompt_tokens', 0)}")
        md_content.append(f"- **Completion Tokens**: {usage.get('completion_tokens', 0)}")
        md_content.append(f"- **Total Tokens**: {usage.get('prompt_tokens', 0) + usage.get('completion_tokens', 0)}")
        
    md_content.append("\n## Original Game Description")
    if method == "simple":
        md_content.append(f"```\n{log_data.get('prompt')}\n```")
    else:
        md_content.append(f"```\n{log_data.get('description')}\n```")
        
    if method == "structured":
        md_content.append("\n## UX Designer Specifications")
        md_content.append(f"{log_data.get('ux_spec')}")
        
        md_content.append("\n## Architect Blueprint")
        md_content.append(f"{log_data.get('architect_spec')}")
        
        md_content.append("\n## Verifier & Fix Loop History")
        md_content.append(f"- **Final Verification Status**: {'[VERIFIED]' if log_data.get('verified') else '[NOT FULLY VERIFIED]'}")
        md_content.append(f"- **Total Fix Loops Run**: {log_data.get('total_loops_run')}")
        
        for idx, loop in enumerate(log_data.get("fix_loop_history", [])):
            md_content.append(f"\n### Iteration {loop.get('iteration')}")
            md_content.append(f"**Verifier Feedback**:\n{loop.get('verifier_feedback')}")
            if "coder_fix_prompt" in loop:
                md_content.append("\n*Coder was re-triggered to apply fixes.*")
                
    with open(md_filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(md_content))
        
    return json_filepath, md_filepath


def clean_ascii(text: str) -> str:
    if not text:
        return ""
    replacements = {
        "\u2713": "*",
        "\u2717": "x",
        "\u2718": "x",
        "\u2192": "->",
        "\u2013": "-",
        "\u2014": "--",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    return text.encode('ascii', errors='replace').decode('ascii')


def run_structured(slug: str, description: str, coder_model: str, ux_architect_model: str, max_loops: int, mode: str = "openrouter") -> Dict[str, Any]:
    console.print(Panel(
        f"[bold magenta]Running Path B: The Structured Sequence via Local FastAPI[/bold magenta]\n"
        f"Local API Server: [green]http://127.0.0.1:{config.SERVER_PORT}[/green]\n"
        f"Generation Mode: [cyan]{mode.upper()}[/cyan]",
        title="Path B"
    ))
    
    # Simple callback to update status spinner text
    status_obj = Status("[bold yellow]Initializing structured pipeline...[/bold yellow]", console=console)
    spinner_active = False
    
    def update_status(text: str, step_num: int, detail: Optional[str] = None):
        nonlocal spinner_active
        if detail is None:
            status_obj.update(f"[bold yellow][Step {step_num}/5] {text}...[/bold yellow]")
            if not spinner_active:
                status_obj.start()
                spinner_active = True
        else:
            if spinner_active:
                status_obj.stop()
                spinner_active = False
            
            detail_clean = clean_ascii(detail)
            
            # Print the dynamic panel for each phase
            if step_num == 1:
                console.print(Panel(detail_clean.strip(), title=f"[bold green]* Phase 1: UX Specifications[/bold green]", border_style="green"))
            elif step_num == 2:
                console.print(Panel(detail_clean.strip(), title=f"[bold blue]* Phase 2: Technical Architecture Blueprint[/bold blue]", border_style="blue"))
            elif step_num == 3:
                console.print(Panel(detail_clean.strip(), title=f"[bold yellow]* Phase 3: Initial Code Generation[/bold yellow]", border_style="yellow"))
            elif step_num == 4:
                if detail_clean.startswith("[VERIFIED]"):
                    console.print(Panel(detail_clean.strip(), title=f"[bold green]* Phase 4: Verifier Audit - VERIFIED[/bold green]", border_style="green"))
                else:
                    console.print(Panel(detail_clean.strip(), title=f"[bold red]x Phase 4: Verifier Audit - NEEDS FIX[/bold red]", border_style="red"))
            elif step_num == 5:
                console.print(Panel(detail_clean.strip(), title=f"[bold magenta]* Phase 5: Coder Applied Fixes[/bold magenta]", border_style="magenta"))

    try:
        import requests
        host = "127.0.0.1" if config.SERVER_HOST == "0.0.0.0" else config.SERVER_HOST
        api_url = f"http://{host}:{config.SERVER_PORT}/generate"
        
        # Check if local FastAPI server is running
        server_running = False
        try:
            resp = requests.get(f"http://{host}:{config.SERVER_PORT}/docs", timeout=2)
            if resp.status_code == 200:
                server_running = True
        except requests.exceptions.RequestException:
            pass
            
        if not server_running:
            raise RuntimeError(
                f"Local FastAPI server is not running on {host}:{config.SERVER_PORT}.\n"
                f"Please start it in another terminal window first using:\n"
                f"uvicorn server:app --host {config.SERVER_HOST} --port {config.SERVER_PORT} --reload"
            )
            
        update_status("Sending request to local FastAPI server", 1)
        
        response = requests.post(api_url, json={"game": description, "mode": mode}, timeout=120)
        response.raise_for_status()
        res_data = response.json()
        
        if spinner_active:
            status_obj.stop()
            spinner_active = False
            
        html_content = res_data["html"]
        log_data = res_data["log_data"]
        
        # Display the specifications in the terminal
        ux_spec = res_data["phases"].get("ux", "")
        arch_spec = res_data["phases"].get("architect", "")
        update_status("UX Specifications", 1, ux_spec)
        update_status("Technical Architecture Blueprint", 2, arch_spec)
        
        coder_resp = res_data["phases"].get("coder", "")
        if coder_resp:
            update_status("Initial Code Generation", 3, f"Initial code generated successfully.\nCode length: {len(coder_resp)} characters.")
            
        verifier_resp = res_data["phases"].get("verifier", "")
        if verifier_resp:
            status_tag = "[VERIFIED]" if log_data.get("verified") else "[NEEDS FIX]"
            update_status(f"Verifier Audit - {status_tag}", 4, verifier_resp)
            
        html_path = save_html_output(slug, "structured", html_content)
        json_path, md_path = save_log_data(slug, "structured", log_data)
        
        return {
            "success": True,
            "html_path": html_path,
            "json_path": json_path,
            "md_path": md_path,
            "tokens": log_data["total_usage"]["total_tokens"],
            "verified": log_data["verified"],
            "loops": log_data["total_loops_run"]
        }
    except Exception as e:
        if spinner_active:
            status_obj.stop()
            spinner_active = False
        console.print_exception()
        return {"success": False, "error": str(e)}

def main():
    console.print(Panel.fit(
        "      [bold cyan]* The Small-Model Prompting Pipeline *[/bold cyan]      \n"
        "Generate and refine HTML-based browser games using OpenRouter API.",
        border_style="cyan"
    ))
    
    check_and_setup_api_key()
    
    # 1. Ask for the name of the game
    description = Prompt.ask("[bold green]Enter the name of the game[/bold green]")
    while not description.strip():
        description = Prompt.ask("[red]Game name cannot be empty. Please enter the name of the game[/red]")
        
    # 2. Ask for the generation mode (Local Host vs Open Router)
    console.print("\n[bold cyan]Select Generation Mode:[/bold cyan]")
    console.print("  [bold green]1.[/bold green] Local Host (Use Cached logs / Local Fallback)")
    console.print("  [bold green]2.[/bold green] Open Router (Through Open Router API)")
    mode_choice = Prompt.ask("[bold green]Enter choice[/bold green]", choices=["1", "2"], default="1")
    mode = "local" if mode_choice == "1" else "openrouter"

    # Create a safe slug for filenames
    slug = "".join(c if c.isalnum() or c == "_" else "" for c in description.lower().replace(" ", "_")).strip()
    if not slug:
        slug = "game"
        
    coder_model = config.DEFAULT_CODER_MODEL
    ux_architect_model = config.DEFAULT_UX_ARCHITECT_MODEL
    max_loops = 3
    
    results = {}
    results["structured"] = run_structured(slug, description, coder_model, ux_architect_model, max_loops, mode=mode)
        
    # 3. Print summary table
    console.print("\n" + "=" * 60 + "\n")
    console.print("[bold green]Execution Complete! Here is your summary:[/bold green]\n")
    
    summary_table = Table(title="Pipeline Results", show_header=True, header_style="bold magenta")
    summary_table.add_column("Path", style="cyan")
    summary_table.add_column("Status", style="green")
    summary_table.add_column("Tokens Used", justify="right")
    summary_table.add_column("HTML Output File", style="yellow")
    summary_table.add_column("Log / Summary Files", style="blue")
            
    if "structured" in results:
        res = results["structured"]
        if res["success"]:
            status_str = "[green]Verified[/green]" if res["verified"] else "[yellow]Not Verified (Max Loops)[/yellow]"
            summary_table.add_row(
                f"Path B: Structured\n(Loops: {res['loops']})",
                status_str,
                f"{res['tokens']:,}",
                str(res["html_path"].resolve()),
                f"JSON: {res['json_path'].name}\nMD: {res['md_path'].name}"
            )
        else:
            summary_table.add_row("Path B: Structured", f"[red]Failed: {res['error']}[/red]", "-", "-", "-")
            
    console.print(summary_table)
    console.print("\n[bold green]You can open the generated HTML files in any web browser to play the games![/bold green]")

if __name__ == "__main__":
    main()
