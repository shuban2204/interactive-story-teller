"""
state.py
Simple conversation state for Story Buddy.
No database persistence - just in-memory session tracking.
"""

from typing import List, Dict
import logging

logger = logging.getLogger("state")


class ConversationState:
    """Simple in-memory conversation state for a single storytelling session."""
    
    def __init__(self):
        self.history: List[Dict[str, str]] = []
        self.current_language: str = "en"
        logger.info("ConversationState initialized (in-memory)")
    
    def append_user(self, text: str):
        """Add a user message to history."""
        self.history.append({"role": "user", "content": text})
    
    def append_assistant(self, text: str):
        """Add an assistant message to history."""
        self.history.append({"role": "assistant", "content": text})
    
    def as_messages(self) -> List[Dict[str, str]]:
        """Return history as list of message dicts."""
        return [dict(m) for m in self.history]
    
    def clear(self):
        """Clear conversation history for a new story."""
        self.history = []
        logger.info("Conversation cleared")
    
    def set_language(self, language: str):
        """Set the current language."""
        self.current_language = language
        logger.info(f"Language set to: {language}")
    
    def get_language(self) -> str:
        """Get the current language."""
        return self.current_language
    
    def turn_count(self) -> int:
        """Count assistant turns."""
        return sum(1 for msg in self.history if msg["role"] == "assistant")
