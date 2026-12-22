from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional
from code_explainer.models import ExplainerScript


class BaseExplainer(ABC):
    """Abstract base class for explanation generators."""

    @abstractmethod
    def generate_script(
        self,
        source_code: str,
        file_path: Optional[Path] = None,
        target_duration: Optional[float] = None
    ) -> ExplainerScript:
        """
        Generate a structured educational script from the provided source code.

        Args:
            source_code: The raw code text to explain.
            file_path: Optional path to the source file for metadata.
            target_duration: Optional target video length in seconds.

        Returns:
            An ExplainerScript instance with ordered segments.
        """
        pass
