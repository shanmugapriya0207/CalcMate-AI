"""UI-independent data models for CalcMate AI.

Keeping structured result objects here (using only Python's standard library)
makes calculations easy to display in Streamlit today and easy to store in
SQLite or send over an API to desktop/mobile apps later.
"""

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class CalculationResult:
    """Structured result produced by CalcMate AI calculation modules.

    Attributes:
        kind: Category of calculation (e.g., "basic", "power", "root",
            "percentage", "discount", "gst", "expression", "graph").
        expression: Clean mathematical expression string (e.g., "25 + 35").
        result: Raw numeric result, or None for graph-only results.
        formatted_result: Human-friendly string ready for display (e.g., "60").
        steps: Ordered list of step-by-step explanation strings.
        details: Optional key/value breakdown (e.g., original price, GST amount).
        graph_spec: Optional JSON-serializable graph data (expression, bounds, points).
        source: Where the intent came from ("guided", "local", or "gemini").
    """

    kind: str
    expression: str
    result: float | None = None
    formatted_result: str = ""
    steps: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)
    graph_spec: dict[str, Any] | None = None
    source: str = "local"

    def to_dict(self) -> dict[str, Any]:
        """Return a plain dictionary safe for JSON serialization and storage."""
        return asdict(self)
