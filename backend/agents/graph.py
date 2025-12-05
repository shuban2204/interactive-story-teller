"""
graph.py
A lightweight "LangGraph-like" orchestrator for the voice assistant.
It composes ASR, LLM and TTS agents into a simple pipeline:
    listen -> get transcript -> get llm reply -> tts speak -> (loop)

This is intentionally synchronous/asynchronous-friendly and simple to adapt into
a true LangGraph graph definition if you later install the langgraph SDK.
"""

import asyncio
import logging
import threading
from typing import Callable, Optional

from agents.asr_agent import ASRAgent
from agents.tts_agent import TTSAgent
from agents.llm_agent import LLMAgent
from agents.state import ConversationState

logger = logging.getLogger("graph")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [GRAPH] %(levelname)s: %(message)s")


class LangGraphWorkflow:
    def __init__(self, asr_agent: ASRAgent, llm_agent: LLMAgent, tts_agent: TTSAgent):
        self.asr = asr_agent
        self.llm = llm_agent
        self.tts = tts_agent
        self.state = ConversationState()
        self._running = False

        # connect ASR transcript callback
        self.asr.register_on_transcript(self._on_transcript)

        # optional hooks
        self.on_response: Optional[Callable[[str], None]] = None

    def _on_transcript(self, transcript: str, formatted: bool, metadata: dict):
        """
        Called by ASR agent when a new turn/transcript arrives.
        We will schedule a coroutine to handle the LLM + TTS pipeline.
        """
        logger.info(f"Transcript received (formatted={formatted}): {transcript}")
        # append to conversation state
        self.state.append_user(transcript)

        # schedule async handling so ASR thread remains responsive
        asyncio.run_coroutine_threadsafe(self._handle_turn_async(transcript), asyncio.get_event_loop())

    async def _handle_turn_async(self, transcript: str):
        # Decide prompt / context for LLM
        context = self.state.as_messages()
        # Get LLM reply
        logger.info("Querying LLM for a reply...")
        try:
            reply = self.llm.generate_response(transcript, context=context)
        except Exception as e:
            logger.exception("LLM generation failed")
            reply = "Sorry, I encountered an error while thinking."

        # Update state
        self.state.append_assistant(reply)

        # Trigger optional callback
        if self.on_response:
            try:
                self.on_response(reply)
            except Exception:
                logger.exception("on_response hook failed")

        # Synthesize reply via TTS (blocking IO). Consider making this non-blocking if using playback.
        try:
            outfile = f"response_{self.state.turn_count():03d}.mp3"
            logger.info(f"Synthesizing TTS for reply to {outfile}...")
            self.tts.synthesize_to_file(reply, output_file=outfile)
            logger.info(f"TTS written to {outfile}")
        except Exception:
            logger.exception("TTS synthesis failed")

    def start(self, use_microphone: bool = True):
        """
        Start the pipeline by starting the ASR agent (which opens websocket to AssemblyAI).
        """
        if self._running:
            logger.warning("Workflow already running")
            return
        self._running = True

        # If asyncio event loop isn't running, start one in a background thread.
        try:
            loop = asyncio.get_event_loop()
            if not loop.is_running():
                # Create & start new event loop in background thread
                def _start_loop(loop):
                    asyncio.set_event_loop(loop)
                    loop.run_forever()

                new_loop = asyncio.new_event_loop()
                t = threading.Thread(target=_start_loop, args=(new_loop,), daemon=True)
                t.start()
                # set the global loop to new_loop so run_coroutine_threadsafe can target it
                asyncio.set_event_loop(new_loop)
        except Exception:
            # best-effort ignore; depending on hosting environment (uvicorn) an event loop may already run
            pass

        # Start ASR
        self.asr.start(use_microphone=use_microphone)
        logger.info("LangGraphWorkflow started.")

    def stop(self):
        if not self._running:
            return
        self._running = False
        self.asr.stop()
        logger.info("LangGraphWorkflow stopped.")
