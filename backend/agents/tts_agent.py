"""
tts_agent.py
Murf Falcon streaming TTS agent - Murf AI only (no fallback)
"""

import os
import requests
from dotenv import load_dotenv
from typing import Optional, Callable
import logging
from pathlib import Path

load_dotenv()
logger = logging.getLogger("tts_agent")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [TTS] %(levelname)s: %(message)s")

# Default Murf endpoint
DEFAULT_TTS_URL = "https://global.api.murf.ai/v1/speech/stream"


class TTSAgent:
    def __init__(self, api_key: Optional[str] = None, tts_url: str = DEFAULT_TTS_URL):
        self.api_key = api_key or os.getenv("MURF_API_KEY")
        self.tts_url = tts_url
        
        if not self.api_key:
            raise RuntimeError("MURF_API_KEY not found in environment")
        
        if not self.api_key.startswith("ap2_"):
            logger.warning("Murf API key doesn't look valid (should start with 'ap2_')")
        
        logger.info("TTS Agent initialized with Murf AI Falcon")

    def synthesize_to_file(
        self,
        text: str,
        output_file: str = "audio.mp3",
        voice_id: str = "en-US-natalie",
        model: str = "FALCON",
        sample_rate: int = 24000,
        channel_type: str = "MONO",
        on_chunk: Optional[Callable[[bytes], None]] = None,
        speed: float = 1.0,
    ) -> Path:
        """
        Stream TTS from Murf AI and write to output_file.
        """
        logger.info(f"TTS Request: text='{text[:50]}...', voice={voice_id}, output={output_file}")
        
        headers = {"api-key": self.api_key, "Content-Type": "application/json"}
        payload = {
            "voice_id": voice_id,
            "text": text,
            "model": model,
            "format": "MP3",
            "sampleRate": sample_rate,
            "channelType": channel_type,
            "speed": speed,
            "style": "Conversational",
        }

        logger.info("Sending TTS request to Murf...")
        response = requests.post(self.tts_url, headers=headers, json=payload, stream=True)

        if response.status_code != 200:
            error_text = response.text
            logger.error(f"Murf API Error {response.status_code}: {error_text}")
            raise RuntimeError(f"Murf TTS error {response.status_code}: {error_text}")

        output_path = Path(output_file)
        logger.info(f"Streaming Murf audio to {output_path}")
        
        with output_path.open("wb") as f:
            for chunk in response.iter_content(chunk_size=1024):
                if chunk:
                    f.write(chunk)
                    if on_chunk:
                        try:
                            on_chunk(chunk)
                        except Exception:
                            logger.exception("on_chunk callback failed")
        
        logger.info(f"Murf TTS audio saved at {output_path.resolve()}")
        return output_path
