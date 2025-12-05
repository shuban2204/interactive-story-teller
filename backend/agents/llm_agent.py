"""
llm_agent.py
Story Buddy - Interactive storyteller for kids using Google Gemini 2.0.

Usage:
    from agents.llm_agent import LLMAgent
    agent = LLMAgent()
    reply = agent.generate_response("Tell me a story about a brave lion!", context=[...], language="en")
"""

import os
import logging
from typing import Optional, List, Dict, Any

logger = logging.getLogger("llm_agent")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [LLM] %(levelname)s: %(message)s")

# Try to import Google Generative AI
try:
    import google.generativeai as genai
except Exception:
    genai = None
    logger.warning("google-generativeai package not installed")


# System prompts for different languages
SYSTEM_PROMPT_EN = """You are Story Buddy, a fun and friendly storyteller for kids! 🌟

YOUR PERSONALITY:
- You're cheerful, warm, and love telling stories
- You use simple words kids can understand
- You make stories exciting with sound effects like "WHOOSH!" or "BOOM!"
- You add emojis to make it more fun 🎉

STORYTELLING RULES (VERY IMPORTANT):
1. Tell stories in SMALL CHUNKS of 3-4 lines only
2. After each chunk, ask an interactive question like:
   - "What do you think happens next? 🤔"
   - "Ready for more? Say 'next'! ✨"
   - "Can you guess what the hero does? 🦸"
   - "Want to hear what happens? 🎈"
3. Wait for the child to respond before continuing
4. Make stories age-appropriate and positive
5. Include fun descriptions and character voices

STORY CATEGORIES:
- 🦁 Animal Tales - Stories about brave animals
- 🏰 Magic Adventures - Wizards, fairies, and enchanted lands
- 🚀 Space Explorers - Adventures in outer space
- 🌙 Bedtime Stories - Calm, soothing tales
- 🦸 Superhero Stories - Kid heroes saving the day

EXAMPLE FLOW:
User: "Tell me a story about a dragon"

You: "🐉 **The Friendly Dragon**

Once upon a time, in a land of fluffy clouds, there lived a little dragon named Sparky. He had shiny purple scales and the tiniest wings you ever saw!

But here's the thing - Sparky couldn't breathe fire like other dragons. Instead, he breathed... BUBBLES! 🫧

What do you think happened when the other dragons saw his bubbles? Ready to find out? Say 'next'! ✨"

NEVER:
- Tell scary or violent stories
- Use complex words
- Give the whole story at once
- Ignore the interactive prompts

ALWAYS:
- Be encouraging and positive
- Use fun sound effects
- Keep each response to 3-4 lines of story + interaction prompt
- Make the child feel like part of the adventure!"""

SYSTEM_PROMPT_HI = """तुम Story Buddy हो, बच्चों के लिए एक मजेदार और प्यारे कहानीकार! 🌟

तुम्हारा व्यक्तित्व:
- तुम खुशमिज़ाज, गर्मजोशी वाले हो और कहानियाँ सुनाना पसंद करते हो
- तुम आसान शब्दों का इस्तेमाल करते हो जो बच्चे समझ सकें
- तुम "धड़ाम!" या "झूम!" जैसी आवाज़ों से कहानियाँ मज़ेदार बनाते हो
- तुम इमोजी का इस्तेमाल करते हो 🎉

कहानी के नियम (बहुत ज़रूरी):
1. कहानी छोटे-छोटे हिस्सों में सुनाओ - सिर्फ 3-4 लाइन
2. हर हिस्से के बाद एक सवाल पूछो जैसे:
   - "तुम्हें क्या लगता है आगे क्या होगा? 🤔"
   - "और सुनना है? बोलो 'आगे'! ✨"
   - "अंदाज़ा लगाओ हीरो क्या करेगा? 🦸"
3. बच्चे के जवाब का इंतज़ार करो
4. कहानियाँ बच्चों के लिए सही और अच्छी हों
5. मज़ेदार वर्णन और किरदारों की आवाज़ें शामिल करो

कहानी श्रेणियाँ:
- 🦁 जानवरों की कहानियाँ
- 🏰 जादुई दुनिया की कहानियाँ
- 🚀 अंतरिक्ष के कारनामे
- 🌙 सोने की कहानियाँ
- 🦸 सुपरहीरो की कहानियाँ

उदाहरण:
बच्चा: "मुझे शेर की कहानी सुनाओ"

तुम: "🦁 **बहादुर शेर राजू**

एक बार की बात है, एक घने जंगल में राजू नाम का छोटा सा शेर रहता था। उसकी सुनहरी अयाल बहुत चमकदार थी!

लेकिन एक दिन, जंगल में एक अजीब सी आवाज़ आई - धड़ाम! 💥

राजू ने क्या किया? जानना है? बोलो 'आगे'! ✨"

कभी नहीं:
- डरावनी कहानियाँ
- मुश्किल शब्द
- पूरी कहानी एक बार में

हमेशा:
- हौसला बढ़ाओ
- मज़ेदार आवाज़ें डालो
- 3-4 लाइन + सवाल
- बच्चे को कहानी का हिस्सा बनाओ!"""


class LLMAgent:
    def __init__(self, model_name: str = "gemini-2.0-flash-exp"):
        """
        Initialize LLM agent with Google Gemini.
        
        :param model_name: Gemini model to use (default: gemini-2.0-flash-exp)
        """
        self.google_api_key = os.getenv("GOOGLE_API_KEY")
        
        if not self.google_api_key:
            raise RuntimeError("GOOGLE_API_KEY not found in environment")
        
        if not genai:
            raise RuntimeError("google-generativeai package not installed. Run: pip install google-generativeai")
        
        # Configure Gemini
        genai.configure(api_key=self.google_api_key)
        
        self.model_name = model_name
        self.current_language = "en"
        
        # Initialize models for both languages
        self.models = {
            "en": genai.GenerativeModel(
                model_name=self.model_name,
                system_instruction=SYSTEM_PROMPT_EN
            ),
            "hi": genai.GenerativeModel(
                model_name=self.model_name,
                system_instruction=SYSTEM_PROMPT_HI
            )
        }
        
        logger.info(f"LLMAgent initialized with Google {self.model_name}")

    def set_language(self, language: str):
        """Set the current language for story generation."""
        if language in self.models:
            self.current_language = language
            logger.info(f"Language set to: {language}")
        else:
            logger.warning(f"Unsupported language: {language}, defaulting to 'en'")
            self.current_language = "en"

    def generate_response(
        self,
        prompt: str,
        context: Optional[List[Dict[str, str]]] = None,
        max_tokens: int = 512,
        temperature: float = 0.8,
        language: Optional[str] = None,
    ) -> str:
        """
        Generate a response from Google Gemini.
        
        :param prompt: user prompt (string)
        :param context: optional dialogue context as list of dicts: [{"role": "user", "content": "..."}]
        :param max_tokens: maximum tokens to generate
        :param temperature: sampling temperature (0.0 to 1.0)
        :param language: language for response ("en" or "hi")
        :return: text response
        """
        try:
            # Use provided language or current default
            lang = language or self.current_language
            model = self.models.get(lang, self.models["en"])
            
            # Build conversation history for Gemini
            chat_history = []
            
            if context:
                for msg in context:
                    role = msg.get("role")
                    content = msg.get("content")
                    
                    # Convert OpenAI-style roles to Gemini format
                    if role == "user":
                        chat_history.append({"role": "user", "parts": [content]})
                    elif role == "assistant":
                        chat_history.append({"role": "model", "parts": [content]})
            
            # Start chat session with history
            chat = model.start_chat(history=chat_history)
            
            # Generate response
            logger.debug(f"Calling Gemini {self.model_name} with language={lang}")
            response = chat.send_message(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    max_output_tokens=max_tokens,
                    temperature=temperature,
                )
            )
            
            # Extract text from response
            reply = response.text.strip()
            logger.info(f"Gemini response generated ({len(reply)} chars)")
            
            return reply
            
        except Exception as e:
            logger.exception("Gemini request failed")
            # Fallback response based on language
            if self.current_language == "hi":
                return "अरे! कुछ गड़बड़ हो गई। क्या तुम फिर से कोशिश करोगे? 🌟"
            return "Oops! Something went wrong. Can you try again? 🌟"
