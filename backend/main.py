"""
main.py
Flask-based Story Buddy - Interactive Story Teller for Kids
Serves HTML templates and handles WebSocket for real-time audio streaming
"""

from flask import Flask, render_template, jsonify, send_from_directory
from flask_socketio import SocketIO, emit
from flask_cors import CORS
import logging
import os
import re
import base64
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from agents.asr_agent import ASRAgent
from agents.llm_agent import LLMAgent
from agents.tts_agent import TTSAgent
from agents.state import ConversationState

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'story-buddy-secret-key'
CORS(app)

# Initialize SocketIO
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Initialize agents
asr_agent = None
llm_agent = None
tts_agent = None
conversation_state = ConversationState()

# Voice configuration for different languages
VOICE_OPTIONS = {
    "en": {
        "female": "en-US-natalie",
        "male": "en-US-matthew"
    },
    "hi": {
        "female": "hi-IN-namrita",
        "male": "hi-IN-aman"
    }
}

current_voice_gender = "female"  # Default voice gender
current_language = "en"  # Default language

# Ensure directories exist
Path("static/audio").mkdir(parents=True, exist_ok=True)


def get_current_voice_id():
    """Get the voice ID based on current language and gender selection."""
    return VOICE_OPTIONS.get(current_language, VOICE_OPTIONS["en"]).get(current_voice_gender, "en-US-natalie")


def strip_emojis(text: str) -> str:
    """Remove emojis from text before TTS synthesis."""
    # Comprehensive emoji pattern covering most emoji ranges
    emoji_pattern = re.compile(
        "["
        "\U0001F600-\U0001F64F"  # emoticons
        "\U0001F300-\U0001F5FF"  # symbols & pictographs
        "\U0001F680-\U0001F6FF"  # transport & map symbols
        "\U0001F700-\U0001F77F"  # alchemical symbols
        "\U0001F780-\U0001F7FF"  # Geometric Shapes Extended
        "\U0001F800-\U0001F8FF"  # Supplemental Arrows-C
        "\U0001F900-\U0001F9FF"  # Supplemental Symbols and Pictographs
        "\U0001FA00-\U0001FA6F"  # Chess Symbols
        "\U0001FA70-\U0001FAFF"  # Symbols and Pictographs Extended-A
        "\U00002702-\U000027B0"  # Dingbats
        "\U000024C2-\U0001F251"  # Enclosed characters
        "\U0001f926-\U0001f937"  # Additional faces
        "\U00010000-\U0010ffff"  # Supplementary planes
        "\u200d"                 # Zero Width Joiner
        "\u2640-\u2642"          # Gender symbols
        "\u2600-\u2B55"          # Misc symbols
        "\u23cf"                 # Eject symbol
        "\u23e9-\u23f3"          # Media control symbols
        "\u231a-\u231b"          # Watch, hourglass
        "\ufe0f"                 # Variation Selector-16
        "\u3030"                 # Wavy dash
        "]+", 
        flags=re.UNICODE
    )
    # Remove emojis and clean up multiple spaces
    cleaned = emoji_pattern.sub('', text)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    return cleaned


def init_agents():
    """Initialize AI agents on first connection"""
    global asr_agent, llm_agent, tts_agent
    
    if not asr_agent:
        logger.info("Initializing agents...")
        try:
            asr_agent = ASRAgent()
            logger.info("ASR Agent initialized")
        except Exception as e:
            logger.warning(f"ASR Agent initialization failed: {e}")
            asr_agent = None
        
        try:
            llm_agent = LLMAgent()
            logger.info("LLM Agent initialized")
        except Exception as e:
            logger.warning(f"LLM Agent initialization failed: {e}")
            llm_agent = None
        
        try:
            tts_agent = TTSAgent()
            logger.info("TTS Agent initialized")
        except Exception as e:
            logger.warning(f"TTS Agent initialization failed: {e}")
            tts_agent = None
        
        # Register ASR transcript callback if ASR agent exists
        if asr_agent:
            asr_agent.register_on_transcript(on_transcript_received)
        
        logger.info("Agent initialization complete")


def on_transcript_received(transcript: str, formatted: bool, metadata: dict):
    """Callback when ASR produces a transcript"""
    logger.info(f"Transcript (formatted={formatted}): {transcript}")

    # Only process and display fully formatted transcripts (complete sentences)
    if not formatted:
        logger.debug("Skipping partial transcript, waiting for formatted version")
        return

    # Send transcript to client for display
    socketio.emit('transcript', {
        'text': transcript,
        'formatted': True
    })

    # Process the transcript
    process_user_input(transcript)


def process_user_input(text: str):
    """Process user input and generate story response"""
    global current_language
    
    try:
        logger.info("=" * 50)
        logger.info(f"Processing user input: {text}")
        logger.info("=" * 50)

        if not llm_agent:
            logger.error("LLM agent is None!")
            socketio.emit('assistant_reply', {'text': "Oops! Story Buddy is waking up... Please try again! 🌟"})
            return

        logger.info("Calling Gemini LLM...")
        # Get context BEFORE adding current message to avoid duplicate in Gemini
        context = conversation_state.as_messages()
        logger.info(f"Context has {len(context)} messages")

        response = llm_agent.generate_response(text, context=context, language=current_language)
        
        # Now add user message to conversation state
        conversation_state.append_user(text)
        logger.info(f"LLM Response received: {response}")

        if not response or len(response.strip()) == 0:
            logger.error("Empty response from LLM!")
            if current_language == "hi":
                response = "अरे! मुझे समझ नहीं आया। क्या तुम फिर से बोलोगे? 🌈"
            else:
                response = "Hmm, I didn't catch that. Can you say it again? 🌈"

        conversation_state.append_assistant(response)

        # Send response to client
        logger.info("Sending response to client...")
        socketio.emit('assistant_reply', {'text': response})

        # Generate TTS
        if not tts_agent:
            logger.warning("TTS agent is None - skipping audio generation")
            return

        logger.info("Starting TTS generation...")
        import time
        audio_filename = f"story_{int(time.time())}.mp3"
        audio_path = f"static/audio/{audio_filename}"

        logger.info(f"TTS output path: {audio_path}")
        voice_id = get_current_voice_id()
        logger.info(f"Using voice: {voice_id}")
        # Strip emojis so TTS doesn't try to read them
        tts_text = strip_emojis(response)
        tts_agent.synthesize_to_file(tts_text, audio_path, voice_id=voice_id, speed=1.0)

        # Send audio URL to client
        audio_url = f'/audio/{audio_filename}'
        logger.info(f"Sending audio URL to client: {audio_url}")
        socketio.emit('tts_audio', {'url': audio_url})
        logger.info("TTS audio sent successfully")

    except Exception as e:
        logger.exception("=" * 50)
        logger.exception(f"CRITICAL ERROR processing input: {e}")
        logger.exception("=" * 50)
        error_msg = "Oops! Something funny happened. Let's try again! 🌟"
        socketio.emit('assistant_reply', {'text': error_msg})


# ==================== Flask Routes ====================

@app.route('/')
def index():
    """Serve main page"""
    return render_template('index.html')


@app.route('/audio/<filename>')
def serve_audio(filename):
    """Serve generated audio files"""
    return send_from_directory('static/audio', filename)


@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'message': 'Story Buddy is running! 📚'})


# ==================== SocketIO Events ====================

@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    logger.info("Client connected")
    init_agents()
    
    # Start ASR agent if available
    if asr_agent:
        try:
            asr_agent.start(use_microphone=False)
            emit('status', {'message': 'Connected successfully'})
        except Exception as e:
            logger.exception("Error starting ASR")
            emit('error', {'message': f'Failed to start ASR: {str(e)}'})
    else:
        emit('status', {'message': 'Connected (ASR unavailable - check API keys)'})


@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    logger.info("Client disconnected")
    
    # Stop ASR agent
    if asr_agent:
        try:
            asr_agent.stop()
        except Exception as e:
            logger.exception("Error stopping ASR")

    # Clear audio folder
    try:
        audio_dir = Path("static/audio")
        if audio_dir.exists():
            for file in audio_dir.glob("*"):
                if file.is_file():
                    file.unlink()
            logger.info("Cleared static/audio folder")
    except Exception as e:
        logger.exception("Error clearing audio folder")


@socketio.on('audio_data')
def handle_audio_data(data):
    """Handle incoming audio data from client"""
    try:
        # Data is base64 encoded PCM16 audio
        audio_bytes = base64.b64decode(data['audio'])
        
        # Push to ASR agent
        if asr_agent:
            asr_agent.push_audio_bytes(audio_bytes)
    except Exception as e:
        logger.exception("Error handling audio data")
        emit('error', {'message': str(e)})


@socketio.on('user_message')
def handle_user_message(data):
    """Handle text message from user"""
    text = data.get('text', '')
    logger.info(f"User message: {text}")
    process_user_input(text)


@socketio.on('set_voice')
def handle_set_voice(data):
    """Handle voice selection change"""
    global current_voice_gender
    voice_gender = data.get('voice_gender', 'female')
    current_voice_gender = voice_gender
    voice_id = get_current_voice_id()
    logger.info(f"Voice changed to: {voice_id}")
    emit('status', {'message': f'Voice changed to {voice_gender}'})


@socketio.on('set_language')
def handle_set_language(data):
    """Handle language selection change"""
    global current_language
    language = data.get('language', 'en')
    if language in ['en', 'hi']:
        current_language = language
        conversation_state.set_language(language)
        if llm_agent:
            llm_agent.set_language(language)
        logger.info(f"Language changed to: {current_language}")
        emit('status', {'message': f'Language changed to {language}'})
    else:
        emit('error', {'message': 'Unsupported language'})


@socketio.on('new_story')
def handle_new_story():
    """Handle new story request - clears conversation and starts fresh"""
    logger.info("Starting new story requested by user")
    
    # Clear conversation state
    conversation_state.clear()
    
    # Delete ASR recordings in backend root
    try:
        root_dir = Path(".")
        count = 0
        for file in root_dir.glob("asr_recorded_*.wav"):
            try:
                file.unlink()
                count += 1
            except Exception as e:
                logger.error(f"Failed to delete {file}: {e}")
        logger.info(f"Deleted {count} ASR recording files")
    except Exception as e:
        logger.error(f"Error clearing ASR recordings: {e}")

    # Clear TTS audio folder
    try:
        audio_dir = Path("static/audio")
        if audio_dir.exists():
            for file in audio_dir.glob("*"):
                if file.is_file():
                    file.unlink()
            logger.info("Cleared static/audio folder")
    except Exception as e:
        logger.warning(f"Error clearing audio folder: {e}")

    emit('story_cleared')
    emit('status', {'message': 'Ready for a new story! 📚'})


@socketio.on('audio_played')
def handle_audio_played(data):
    """Delete audio file after it has been played"""
    filename = data.get('filename')
    if filename:
        try:
            audio_path = Path("static/audio") / filename
            if audio_path.exists() and audio_path.is_file():
                audio_path.unlink()
                logger.info(f"Deleted played audio: {filename}")
        except Exception as e:
            logger.warning(f"Failed to delete audio {filename}: {e}")


# ==================== Main ====================

if __name__ == '__main__':
    logger.info("Starting Story Buddy - Interactive Story Teller for Kids! 📚✨")
    logger.info("Server will be available at http://localhost:5000")
    
    socketio.run(
        app,
        host='0.0.0.0',
        port=5000,
        debug=True,
        allow_unsafe_werkzeug=True
    )
