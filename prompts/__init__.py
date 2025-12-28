"""
Prompts package for LLMPlay-MVP.
"""

from pathlib import Path

PROMPTS_DIR = Path(__file__).parent


def load_prompt(name: str) -> str:
    """
    Load prompt content from file.
    
    Args:
        name: Prompt name (without .md extension)
        
    Returns:
        Prompt content as string
    """
    prompt_file = PROMPTS_DIR / f"{name}.md"
    if not prompt_file.exists():
        raise FileNotFoundError(f"Prompt not found: {prompt_file}")
    
    return prompt_file.read_text(encoding="utf-8")


def load_system_prompt() -> str:
    """Load the system prompt."""
    return load_prompt("system")


def load_game_prompt(game_name: str) -> str:
    """
    Load game-specific prompt.
    
    Args:
        game_name: Game name (e.g., '2048', 'sokoban')
        
    Returns:
        Game prompt content
    """
    return load_prompt(game_name.lower())
