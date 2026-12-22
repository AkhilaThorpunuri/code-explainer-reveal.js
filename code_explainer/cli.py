from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional
import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, TextColumn, BarColumn, TimeElapsedColumn

# Ensure Windows PowerShell/cmd stdout handles UTF-8 properly
if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from code_explainer import __version__
from code_explainer.pipeline import ExplainerPipeline
from code_explainer.explainer.script_loader import dump_template_script

app = typer.Typer(
    name="code-explainer",
    help="Convert source-code files into complete educational videos.",
    add_completion=False,
    no_args_is_help=True
)

console = Console(legacy_windows=False)



def version_callback(value: bool):
    if value:
        console.print(f"[bold cyan]code-explainer[/] version [green]{__version__}[/]")
        raise typer.Exit()


@app.callback()
def main(
    version: Optional[bool] = typer.Option(
        None,
        "--version",
        "-v",
        help="Show code-explainer version and exit.",
        callback=version_callback,
        is_eager=True,
    ),
):
    pass


@app.command("generate")
def generate(
    source_file: Optional[Path] = typer.Argument(
        None,
        help="Path to the source-code file to explain (e.g. main.py, script.js)."
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Destination path for the final MP4 video."
    ),
    script: Optional[Path] = typer.Option(
        None,
        "--script",
        "-s",
        help="Optional path to a custom JSON or YAML explanation script."
    ),
    use_gemini: bool = typer.Option(
        False,
        "--use-gemini",
        help="Use Google Gemini API to generate explanation scripts (requires GEMINI_API_KEY)."
    ),
    target_duration: Optional[float] = typer.Option(
        None,
        "--target-duration",
        "-d",
        help="Target video duration in seconds (guides script pacing and slide holding)."
    ),
    voice_id: Optional[str] = typer.Option(
        None,
        "--voice-id",
        help="ElevenLabs Voice ID (defaults to ELEVENLABS_VOICE_ID env var or 'Rachel')."
    ),
    api_key: Optional[str] = typer.Option(
        None,
        "--api-key",
        help="ElevenLabs API Key (defaults to ELEVENLABS_API_KEY env var)."
    ),
    gemini_key: Optional[str] = typer.Option(
        None,
        "--gemini-api-key",
        help="Google Gemini API Key (defaults to GEMINI_API_KEY env var)."
    ),
    offline: bool = typer.Option(
        False,
        "--offline",
        help="Run completely offline using local AST analyzer and synthesized tones without API calls."
    ),
    keep_temp: bool = typer.Option(
        False,
        "--keep-temp",
        help="Preserve intermediate HTML slides and recorded audio/video artifacts in temp dir."
    ),
):
    """
    Generate an educational video from a source code file or custom script.
    """
    if not source_file and not script:
        console.print("[bold red]Error:[/] You must provide either a source-code file or a --script file.", style="red")
        raise typer.Exit(code=1)

    if source_file and not source_file.exists():
        console.print(f"[bold red]Error:[/] Source file not found: [yellow]{source_file}[/]")
        raise typer.Exit(code=1)

    if script and not script.exists():
        console.print(f"[bold red]Error:[/] Custom script file not found: [yellow]{script}[/]")
        raise typer.Exit(code=1)

    console.print(Panel.fit(
        f"[bold cyan]Code Explainer Video Generator[/]\n"
        f"Source: [green]{source_file or script}[/]\n"
        f"Mode: [yellow]{'Offline Fallback' if offline else 'Full Production'}[/] | "
        f"AI: [magenta]{'Google Gemini' if use_gemini else 'Local AST'}[/]",
        border_style="cyan"
    ))

    try:
        pipeline = ExplainerPipeline(
            elevenlabs_api_key=api_key,
            elevenlabs_voice_id=voice_id,
            gemini_api_key=gemini_key,
            keep_temp=keep_temp,
            offline=offline
        )

        with Progress(
            TextColumn("[cyan]•[/cyan] [progress.description]{task.description}"),
            BarColumn(),
            TimeElapsedColumn(),
            console=console
        ) as progress:
            task = progress.add_task("[cyan]Initializing pipeline...", total=5)

            def on_progress(msg: str, step: int):
                progress.update(task, description=f"[cyan]{msg}", completed=step)

            final_video = pipeline.run(
                source_file=source_file,
                custom_script=script,
                output_path=output,
                use_gemini=use_gemini,
                target_duration=target_duration,
                progress_callback=on_progress
            )

        console.print(Panel.fit(
            f"[bold green]Video successfully generated![/]\n"
            f"File: [bold white]{final_video.resolve()}[/]\n"
            f"Size: [cyan]{final_video.stat().st_size / (1024 * 1024):.2f} MB[/]",
            border_style="green"
        ))

    except Exception as exc:
        console.print(f"\n[bold red]Generation Failed:[/] {exc}\n")
        if "API Key" in str(exc) or "ELEVENLABS" in str(exc):
            console.print(
                "[yellow]Tip:[/] You can run with [bold]--offline[/] to test video generation locally "
                "without connecting to the ElevenLabs API, or add your key to [bold].env[/]."
            )
        raise typer.Exit(code=1)


@app.command("init-script")
def init_script(
    source_file: Path = typer.Argument(
        ...,
        help="Path to source-code file from which to scaffold the explanation script."
    ),
    output: Path = typer.Option(
        Path("custom_script.json"),
        "--output",
        "-o",
        help="Path where the editable script template should be written (.json or .yaml)."
    ),
):
    """
    Scaffold an editable custom explanation script template from any source-code file.
    """
    if not source_file.exists():
        console.print(f"[bold red]Error:[/] Source file not found: [yellow]{source_file}[/]")
        raise typer.Exit(code=1)

    try:
        out = dump_template_script(source_file, output)
        console.print(Panel.fit(
            f"[bold green]Script template generated successfully![/]\n"
            f"File: [bold white]{out.resolve()}[/]\n"
            f"You can now edit the slide titles, narration text, and highlight line ranges,\n"
            f"then run: [cyan]code-explainer generate --script {out}[/]",
            border_style="green"
        ))
    except Exception as exc:
        console.print(f"[bold red]Failed to create template:[/] {exc}")
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
