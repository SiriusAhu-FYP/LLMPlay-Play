"""
Base test utilities for LLMPlay-MVP testing.
"""

import csv
import json
import os
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path


RESULTS_DIR = Path(__file__).parent / "results"


@dataclass
class ModelTestResult:
    """Result of testing a single model."""

    model: str
    game: str
    timestamp: str
    iterations: int = 0
    native_tool_calls: int = 0  # Function calling success
    parsed_tool_calls: int = 0  # Text parsing fallback success
    failed_calls: int = 0
    total_duration_s: float = 0.0
    avg_call_duration_s: float = 0.0
    errors: list[str] = field(default_factory=list)
    notes: str = ""

    @property
    def success_rate(self) -> float:
        total = self.native_tool_calls + self.parsed_tool_calls + self.failed_calls
        if total == 0:
            return 0.0
        return (self.native_tool_calls + self.parsed_tool_calls) / total * 100


@dataclass
class SokobanTestResult:
    """Result of testing a single model on Sokoban."""

    model: str
    timestamp: str
    completed: bool = False          # Whether level was completed
    total_moves: int = 0             # Total individual moves executed
    attempts: int = 0                # Number of LLM requests made
    resets: int = 0                  # Number of level resets
    total_duration_s: float = 0.0
    avg_attempt_duration_s: float = 0.0
    errors: list[str] = field(default_factory=list)
    notes: str = ""

    @property
    def moves_per_attempt(self) -> float:
        if self.attempts == 0:
            return 0.0
        return self.total_moves / self.attempts


def get_next_result_id(game: str) -> str:
    """Get next result ID (0001, 0002, etc.) for a game."""
    game_dir = RESULTS_DIR / game
    game_dir.mkdir(parents=True, exist_ok=True)

    existing = list(game_dir.glob("*.csv"))
    if not existing:
        return "0001"

    # Find highest number
    max_num = 0
    for f in existing:
        try:
            num = int(f.stem.split("_")[0])
            max_num = max(max_num, num)
        except (ValueError, IndexError):
            pass

    return f"{max_num + 1:04d}"


def save_results(results: list[ModelTestResult], game: str) -> Path:
    """Save test results to CSV file."""
    result_id = get_next_result_id(game)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{result_id}_{timestamp}.csv"

    game_dir = RESULTS_DIR / game
    game_dir.mkdir(parents=True, exist_ok=True)
    filepath = game_dir / filename

    fieldnames = [
        "model",
        "game",
        "timestamp",
        "iterations",
        "native_tool_calls",
        "parsed_tool_calls",
        "failed_calls",
        "success_rate",
        "total_duration_s",
        "avg_call_duration_s",
        "errors",
        "notes",
    ]

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in results:
            row = asdict(r)
            row["success_rate"] = f"{r.success_rate:.1f}%"
            row["errors"] = "; ".join(r.errors) if r.errors else ""
            writer.writerow(row)

    return filepath


def load_results(filepath: Path) -> list[dict]:
    """Load results from CSV file."""
    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader)


def save_sokoban_results(results: list[SokobanTestResult]) -> Path:
    """Save Sokoban test results to CSV file."""
    result_id = get_next_result_id("sokoban")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{result_id}_{timestamp}.csv"

    game_dir = RESULTS_DIR / "sokoban"
    game_dir.mkdir(parents=True, exist_ok=True)
    filepath = game_dir / filename

    fieldnames = [
        "model",
        "timestamp",
        "completed",
        "total_moves",
        "attempts",
        "resets",
        "moves_per_attempt",
        "total_duration_s",
        "avg_attempt_duration_s",
        "errors",
        "notes",
    ]

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in results:
            row = asdict(r)
            row["completed"] = "YES" if r.completed else "NO"
            row["moves_per_attempt"] = f"{r.moves_per_attempt:.1f}"
            row["errors"] = "; ".join(r.errors) if r.errors else ""
            writer.writerow(row)

    return filepath
