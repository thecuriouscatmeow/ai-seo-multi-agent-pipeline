"""
LLM Client — Shared Utility for Agent Analysis
==============================================
Wraps Gemini and Claude for structured analysis.
Ensures agents can call LLMs while maintaining a consistent interface.

Requires:
  - GEMINI_API_KEY or ANTHROPIC_API_KEY in .env
"""

from __future__ import annotations

import os
import json
import logging
from typing import Any
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("llm_client")

class LLMClient:
    def __init__(self, provider: str = "gemini", model_name: str | None = None) -> None:
        self.provider = provider.lower()
        self.api_key = os.getenv("GEMINI_API_KEY") if self.provider == "gemini" else os.getenv("ANTHROPIC_API_KEY")
        
        if self.provider == "gemini":
            self.model_name = model_name or os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
            if self.api_key:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel(self.model_name)
        else:
            self.model_name = model_name or os.getenv("CLAUDE_MODEL", "claude-3-5-sonnet-20241022")

    def generate_json(self, prompt: str, system_instruction: str = "") -> dict:
        """
        Call LLM and enforce JSON response.
        """
        if not self.api_key:
            logger.warning(f"No API key for {self.provider}. Returning empty dict.")
            return {}

        if self.provider == "gemini":
            try:
                # Add JSON enforcement to prompt if not using schema
                full_prompt = f"{system_instruction}\n\n{prompt}\n\nReturn the result ONLY as a JSON object."
                response = self.model.generate_content(full_prompt)
                
                # Extract JSON from response text (it might have markdown blocks)
                text = response.text.strip()
                if "```json" in text:
                    text = text.split("```json")[1].split("```")[0].strip()
                elif "```" in text:
                    text = text.split("```")[1].split("```")[0].strip()
                
                return json.loads(text)
            except Exception as e:
                logger.error(f"Gemini Error: {str(e)}")
                return {"error": "LLM failed", "details": str(e)}
        
        return {"error": "Provider not yet fully implemented"}

    def generate_text(self, prompt: str, system_instruction: str = "") -> str:
        """Call LLM and return raw text."""
        if not self.api_key:
            return "[Error: Missing API Key]"

        if self.provider == "gemini":
            try:
                full_prompt = f"{system_instruction}\n\n{prompt}"
                response = self.model.generate_content(full_prompt)
                return response.text.strip()
            except Exception as e:
                logger.error(f"Gemini Error: {str(e)}")
                return f"[Error: {str(e)}]"
        
        return "[Error: Provider not yet fully implemented]"
