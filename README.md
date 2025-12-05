# Story Buddy 📚✨

> 🎥 **Interactive Story Teller for Kids**

A real-time, voice-interactive storytelling app designed to engage children with magical tales told in small, interactive chunks. Features multilingual support (English & Hindi) with high-quality TTS voices.

## 🌟 Key Features

*   **Interactive Storytelling**: Stories are narrated in 3-4 line chunks with fun prompts to keep kids engaged
*   **Multilingual Support**: Toggle between English 🇺🇸 and Hindi 🇮🇳
*   **Real-time Speech-to-Text**: Powered by **AssemblyAI** for voice commands
*   **Smart Story Generation**: Uses **Google Gemini 2.0 Flash** with a kid-friendly "Story Buddy" persona
*   **High-Quality TTS**: **Murf.ai Falcon** voices for natural-sounding narration
*   **Kid-Friendly UI**: Vibrant colors, fun animations, and playful design

## 🎭 Story Categories

- 🦁 **Animal Tales** - Brave animals in the jungle
- 🏰 **Magic Adventures** - Wizards and enchanted castles
- 🚀 **Space Explorers** - Adventures in outer space
- 🌙 **Bedtime Stories** - Calm, cozy tales
- 🦸 **Superhero Stories** - Kid heroes saving the day

## 🛠️ Prerequisites

*   **Python 3.8+**
*   **API Keys** for:
    *   [AssemblyAI](https://www.assemblyai.com/) (for ASR)
    *   [Google AI Studio](https://aistudio.google.com/) (for Gemini LLM)
    *   [Murf.ai](https://murf.ai/) (for Falcon TTS)

## 🚀 Installation

1.  **Clone the repository**:
    ```bash
    git clone <repository-url>
    cd story-teller
    ```

2.  **Create and activate a virtual environment**:
    ```bash
    # Windows
    python -m venv venv
    venv\Scripts\activate

    # macOS/Linux
    python3 -m venv venv
    source venv/bin/activate
    ```

3.  **Install dependencies**:
    ```bash
    pip install -r backend/requirements.txt
    ```

## ⚙️ Configuration

1.  Create a `.env` file in the `backend` directory:
    ```env
    ASSEMBLYAI_API_KEY=your_assemblyai_api_key
    GOOGLE_API_KEY=your_google_api_key
    MURF_API_KEY=your_murf_api_key
    ```

## ▶️ Usage

1.  **Start the Flask server**:
    ```bash
    cd backend
    python main.py
    ```

2.  **Open your browser** at `http://localhost:5000`

3.  **Start Exploring Stories!**
    *   Choose a story category from the sidebar
    *   Or type/speak your own story request
    *   Say "next" or "continue" to hear more of the story
    *   Switch between English and Hindi anytime

## 🗣️ Voice Options

| Language | Voice | ID |
|----------|-------|-----|
| English Female | Natalie | en-US-natalie |
| English Male | Matthew | en-US-matthew |
| Hindi Female | Namrita | hi-IN-namrita |
| Hindi Male | Aman | hi-IN-aman |

## 📂 Project Structure

```
story-teller/
├── backend/
│   ├── agents/
│   │   ├── asr_agent.py    # AssemblyAI streaming ASR
│   │   ├── llm_agent.py    # Gemini with Story Buddy persona
│   │   ├── tts_agent.py    # Murf Falcon TTS
│   │   └── state.py        # Simple conversation state
│   ├── static/
│   │   ├── css/style.css   # Kid-friendly UI styles
│   │   └── js/app.js       # Frontend logic
│   ├── templates/
│   │   └── index.html      # Main page
│   ├── main.py             # Flask server
│   └── requirements.txt    # Dependencies
└── README.md
```

## 📝 Notes

*   **Murf Falcon TTS**: Uses Murf's Falcon model for high-quality voice narration
*   **Microphone**: Required for voice interaction
