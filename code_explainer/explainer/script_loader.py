from __future__ import annotations

import json
from pathlib import Path
from typing import Optional
import yaml
from code_explainer.explainer.local_explainer import LocalExplainer
from code_explainer.models import ExplainerScript


def load_custom_script(script_path: Path) -> ExplainerScript:
    """
    Load and validate an educational script from a JSON or YAML file.
    """
    if not script_path.exists():
        raise FileNotFoundError(f"Custom script file not found: {script_path}")

    content = script_path.read_text(encoding="utf-8")
    ext = script_path.suffix.lower()

    if ext in [".yaml", ".yml"]:
        raw_data = yaml.safe_load(content)
    elif ext == ".json":
        raw_data = json.loads(content)
    else:
        # Try JSON first, then YAML
        try:
            raw_data = json.loads(content)
        except Exception:
            raw_data = yaml.safe_load(content)

    if not isinstance(raw_data, dict):
        raise ValueError(f"Custom script in {script_path} must be a dictionary/object structure.")

    return ExplainerScript.model_validate(raw_data)


def dump_template_script(
    source_file: Path,
    output_path: Path,
    format: str = "json"
) -> Path:
    """
    Generate an editable custom script template from a source file using the LocalExplainer.
    """
    if not source_file.exists():
        raise FileNotFoundError(f"Source file not found: {source_file}")

    code = source_file.read_text(encoding="utf-8")
    explainer = LocalExplainer()
    script = explainer.generate_script(code, file_path=source_file)

    script_dict = script.model_dump(mode="json")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if format.lower() in ["yaml", "yml"] or output_path.suffix.lower() in [".yaml", ".yml"]:
        with open(output_path, "w", encoding="utf-8") as f:
            yaml.dump(script_dict, f, sort_keys=False, allow_unicode=True)
    else:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(script_dict, f, indent=2, ensure_ascii=False)

    return output_path
