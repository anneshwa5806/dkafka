import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Tuple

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
    """Ensure the Hugging Face Token is configured."""
    if not config.is_api_key_set():
        console.print(Panel.fit(
            "[yellow]Hugging Face Token (HF_TOKEN) not found in environment or .env file![/yellow]\n"
            "To use this pipeline, you need a Hugging Face User Access Token.\n"
            "You can get one from: [cyan]https://huggingface.co/settings/tokens[/cyan]",
            title="API Configuration Required",
            border_style="yellow"
        ))
        api_key = Prompt.ask("[bold green]Enter your Hugging Face Token (HF_TOKEN)[/bold green]", password=True)
        if api_key.strip():
            config.save_api_key(api_key)
            console.print("[green]✓ Hugging Face Token saved to .env file![/green]\n")
        else:
            console.print("[red]✗ Token cannot be empty. Exiting.[/red]")
            sys.exit(1)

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

def run_baseline(slug: str, description: str, coder_model: str) -> Dict[str, Any]:
    console.print(Panel(f"[bold cyan]Running Path A: The Baseline (Simple Prompt)[/bold cyan]\nModel: [green]{coder_model}[/green]"))
    
    with Status("[bold yellow]Generating game in a single API call...[/bold yellow]", console=console) as status:
        try:
            html_content, log_data = pipeline.run_baseline_path(description, coder_model=coder_model)
            html_path = save_html_output(slug, "simple", html_content)
            json_path, md_path = save_log_data(slug, "simple", log_data)
            
            return {
                "success": True,
                "html_path": html_path,
                "json_path": json_path,
                "md_path": md_path,
                "tokens": log_data["usage"]["prompt_tokens"] + log_data["usage"]["completion_tokens"]
            }
        except Exception as e:
            console.print_exception()
            return {"success": False, "error": str(e)}

def run_structured(slug: str, description: str, coder_model: str, ux_architect_model: str, max_loops: int) -> Dict[str, Any]:
    console.print(Panel(
        f"[bold magenta]Running Path B: The Structured Sequence[/bold magenta]\n"
        f"UX/Architect Model: [green]{ux_architect_model}[/green]\n"
        f"Coder/Verifier Model: [green]{coder_model}[/green]",
        title="Path B"
    ))
    
    # Simple callback to update status spinner text
    status_obj = Status("[bold yellow]Initializing structured pipeline...[/bold yellow]", console=console)
    
    def update_status(text: str, step_num: int):
        status_obj.update(f"[bold yellow][Step {step_num}/5] {text}[/bold yellow]")

    status_obj.start()
    try:
        html_content, log_data = pipeline.run_structured_path(
            description,
            coder_model=coder_model,
            ux_architect_model=ux_architect_model,
            max_loops=max_loops,
            progress_callback=update_status
        )
        status_obj.stop()
        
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
        status_obj.stop()
        console.print_exception()
        return {"success": False, "error": str(e)}

def main():
    console.print(Panel.fit(
        "      [bold cyan]⚡ The Small-Model Prompting Pipeline ⚡[/bold cyan]      \n"
        "Generate and refine HTML-based browser games using Hugging Face Serverless API.",
        border_style="cyan"
    ))
    
    check_and_setup_api_key()
    
    # 1. Ask for the name of the game
    description = Prompt.ask("[bold green]Enter the name of the game[/bold green]")
    while not description.strip():
        description = Prompt.ask("[red]Game name cannot be empty. Please enter the name of the game[/red]")
        
    # Create a safe slug for filenames
    slug = "".join(c if c.isalnum() or c == "_" else "" for c in description.lower().replace(" ", "_")).strip()
    if not slug:
        slug = "game"
        
    # 2. Ask whether to use Simple Prompt or Structured Prompt
    console.print("\n[bold]Select Prompting Method:[/bold]")
    console.print("  [cyan]1[/cyan] : Simple Prompt")
    console.print("  [cyan]2[/cyan] : Structured Prompt")
    
    choice = Prompt.ask("Choice", choices=["1", "2"], default="2")
    
    coder_model = config.DEFAULT_CODER_MODEL
    ux_architect_model = config.DEFAULT_UX_ARCHITECT_MODEL
    max_loops = 3
    
    results = {}
    
    # 2. Run selected path
    if choice == "1":
        results["baseline"] = run_baseline(slug, description, coder_model)
    elif choice == "2":
        results["structured"] = run_structured(slug, description, coder_model, ux_architect_model, max_loops)
        
    # 3. Print summary table
    console.print("\n" + "=" * 60 + "\n")
    console.print("[bold green]Execution Complete! Here is your summary:[/bold green]\n")
    
    summary_table = Table(title="Pipeline Results", show_header=True, header_style="bold magenta")
    summary_table.add_column("Path", style="cyan")
    summary_table.add_column("Status", style="green")
    summary_table.add_column("Tokens Used", justify="right")
    summary_table.add_column("HTML Output File", style="yellow")
    summary_table.add_column("Log / Summary Files", style="blue")
    
    if "baseline" in results:
        res = results["baseline"]
        if res["success"]:
            summary_table.add_row(
                "Path A: Baseline",
                "[green]Success[/green]",
                f"{res['tokens']:,}",
                str(res["html_path"].resolve()),
                f"JSON: {res['json_path'].name}\nMD: {res['md_path'].name}"
            )
        else:
            summary_table.add_row("Path A: Baseline", f"[red]Failed: {res['error']}[/red]", "-", "-", "-")
            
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
