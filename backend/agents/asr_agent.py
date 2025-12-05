"""
asr_agent.py
AssemblyAI real-time streaming ASR agent (class form)
Based on your provided asr_test.py reference script.

Features:
- Uses sounddevice to capture microphone audio (PCM16)
- Streams raw audio to AssemblyAI realtime websocket
- Thread-safe queue for audio frames
- Callbacks for interim / turn / termination messages
- Ability to accept external audio bytes (e.g., from frontend) and push into streaming queue
- Save recorded WAV on close

Usage:
    from agents.asr_agent import ASRAgent
    agent = ASRAgent()
    agent.register_on_transcript(callback_fn)   # callback_fn(transcript: str, formatted: bool, metadata: dict)
    agent.start()   # starts mic capture + websocket
    agent.stop()    # graceful shutdown
"""

import json
import wave
import queue
import threading
import time
from datetime import datetime
from urllib.parse import urlencode
from typing import Callable, Optional

import sounddevice as sd
import websocket
from dotenv import load_dotenv
import os
import logging

load_dotenv()

logger = logging.getLogger("asr_agent")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [ASR] %(levelname)s: %(message)s")

# Default config (can be overridden when constructing ASRAgent)
DEFAULT_SAMPLE_RATE = 16000
DEFAULT_CHANNELS = 1
DEFAULT_BLOCK_SIZE = 800  # ~50ms @ 16kHz


class ASRAgent:
    def __init__(
        self,
        api_key: Optional[str] = None,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        channels: int = DEFAULT_CHANNELS,
        block_size: int = DEFAULT_BLOCK_SIZE,
        format_turns: bool = True,
        endpoint: Optional[str] = None,
    ):
        """
        Create an ASRAgent instance.

        :param api_key: AssemblyAI API key (reads ASSEMBLYAI_API_KEY from .env if None)
        :param sample_rate: sample rate in Hz (default 16000)
        :param channels: audio channels (default 1)
        :param block_size: frames per block for sounddevice callback
        :param format_turns: whether to ask server for formatted turns
        :param endpoint: override websocket endpoint (default uses AssemblyAI with params)
        """
        self.api_key = api_key or os.getenv("ASSEMBLYAI_API_KEY")
        if not self.api_key:
            raise RuntimeError("ASSEMBLYAI_API_KEY not found in environment")

        self.sample_rate = sample_rate
        self.channels = channels
        self.block_size = block_size
        self.format_turns = format_turns

        self._audio_queue = queue.Queue()
        self._recorded_frames = []
        self._stop_event = threading.Event()

        # callbacks
        self._on_transcript: Optional[Callable[[str, bool, dict], None]] = None
        self._on_begin: Optional[Callable[[dict], None]] = None
        self._on_termination: Optional[Callable[[dict], None]] = None
        self._on_error: Optional[Callable[[Exception], None]] = None

        # websocket
        conn_params = {"sample_rate": self.sample_rate, "format_turns": str(self.format_turns).lower()}
        if endpoint:
            self.api_endpoint = endpoint
        else:
            self.api_endpoint = f"wss://streaming.assemblyai.com/v3/ws?{urlencode(conn_params)}"

        self._ws_app: Optional[websocket.WebSocketApp] = None
        self._ws_thread: Optional[threading.Thread] = None
        self._stream: Optional[sd.InputStream] = None

    # -----------------------
    # Registration callbacks
    # -----------------------
    def register_on_transcript(self, fn: Callable[[str, bool, dict], None]):
        """fn(transcript, formatted, metadata)"""
        self._on_transcript = fn

    def register_on_begin(self, fn: Callable[[dict], None]):
        self._on_begin = fn

    def register_on_termination(self, fn: Callable[[dict], None]):
        self._on_termination = fn

    def register_on_error(self, fn: Callable[[Exception], None]):
        self._on_error = fn

    # -----------------------
    # Sounddevice callback
    # -----------------------
    def _audio_callback(self, indata, frames, time_info, status):
        if status:
            logger.warning(f"Audio status: {status}")
        # indata is numpy array with dtype int16 (if configured)
        audio_bytes = indata.tobytes()
        self._audio_queue.put(audio_bytes)
        self._recorded_frames.append(audio_bytes)

    # -----------------------
    # WebSocket handlers
    # -----------------------
    def _on_open(self, ws):
        logger.info("WebSocket connection opened.")
        logger.info(f"Connected to {self.api_endpoint}")

        def send_audio_loop():
            logger.info("Audio sender thread started.")
            while not self._stop_event.is_set():
                try:
                    frame = self._audio_queue.get(timeout=0.1)
                    ws.send(frame, websocket.ABNF.OPCODE_BINARY)
                except queue.Empty:
                    continue
                except Exception as e:
                    logger.exception("Error sending audio frame")
                    self._stop_event.set()
                    if self._on_error:
                        self._on_error(e)
                    break
            logger.info("Audio sender thread ending.")

        threading.Thread(target=send_audio_loop, daemon=True).start()

    def _on_message(self, ws, message):
        try:
            data = json.loads(message)
            msg_type = data.get("type")

            if msg_type == "Begin":
                logger.debug(f"Session started: ID={data.get('id')}")
                if self._on_begin:
                    self._on_begin(data)

            elif msg_type == "Turn":
                transcript = data.get("transcript", "")
                formatted = data.get("turn_is_formatted", False)
                if self._on_transcript:
                    self._on_transcript(transcript, formatted, data)
                else:
                    # default print behavior
                    if formatted:
                        print("\r" + " " * 80 + "\r", end="")
                        print(transcript)
                    else:
                        print(f"\r{transcript}", end="")

            elif msg_type == "Termination":
                logger.info(f"Session ended. Audio duration: {data.get('audio_duration_seconds', 0)}s")
                if self._on_termination:
                    self._on_termination(data)

        except Exception as e:
            logger.exception("Error processing ASR message")
            if self._on_error:
                self._on_error(e)

    def _on_error(self, ws, error):
        logger.error(f"WebSocket error: {error}")
        self._stop_event.set()
        if self._on_error:
            self._on_error(error)

    def _on_close(self, ws, code, msg):
        logger.info(f"WebSocket closed: Code={code}, Msg={msg}")
        # ensure WAV is written
        self._save_wav()

    # -----------------------
    # Public methods
    # -----------------------
    def start(self, use_microphone: bool = True):
        """
        Start the ASR agent. If use_microphone=True, start sounddevice InputStream and websocket.
        If False, only starts websocket; external audio bytes can be fed via push_audio_bytes().
        """
        logger.info("Starting ASR agent...")
        self._stop_event.clear()

        # setup input stream only if microphone is enabled
        if use_microphone:
            logger.info("Initializing microphone input stream...")
            self._stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="int16",
                blocksize=self.block_size,
                callback=self._audio_callback,
            )
            self._stream.start()
            logger.info("Microphone ready. Capturing audio...")

        headers = {"Authorization": self.api_key}
        self._ws_app = websocket.WebSocketApp(
            self.api_endpoint,
            header=headers,
            on_open=self._on_open,
            on_message=self._on_message,
            on_error=self._on_error,
            on_close=self._on_close,
        )

        # run websocket in background thread
        self._ws_thread = threading.Thread(target=self._ws_app.run_forever, daemon=True)
        self._ws_thread.start()

        logger.info("ASR websocket started.")

    def stop(self):
        """Graceful shutdown: stop sending audio, ask server to terminate, close ws and mic."""
        logger.info("Stopping ASR agent...")
        self._stop_event.set()

        try:
            if self._ws_app:
                try:
                    # polite termination message (AssemblyAI expects {"type": "Terminate"})
                    self._ws_app.send(json.dumps({"type": "Terminate"}))
                except Exception:
                    pass
                time.sleep(0.5)
                try:
                    self._ws_app.close()
                except Exception:
                    pass
        finally:
            if self._stream:
                try:
                    self._stream.stop()
                    self._stream.close()
                except Exception:
                    pass
            logger.info("ASR stopped.")

    def push_audio_bytes(self, audio_bytes: bytes):
        """
        External caller may feed raw PCM16 bytes (matching sample_rate & channels) into the pipeline.
        This is useful when receiving audio over a WebSocket from frontend.
        """
        self._audio_queue.put(audio_bytes)
        self._recorded_frames.append(audio_bytes)

    def _save_wav(self, filename: Optional[str] = None):
        if not self._recorded_frames:
            logger.info("No audio recorded; skipping WAV save.")
            return None

        filename = filename or f"asr_recorded_{datetime.now().strftime('%Y%m%d_%H%M%S')}.wav"
        logger.info(f"Saving WAV → {filename}")
        try:
            with wave.open(filename, "wb") as wf:
                wf.setnchannels(self.channels)
                wf.setsampwidth(2)  # 16-bit PCM
                wf.setframerate(self.sample_rate)
                wf.writeframes(b"".join(self._recorded_frames))
            logger.info(f"WAV saved: {filename}")
            return filename
        except Exception as e:
            logger.exception("Error saving WAV")
            return None
