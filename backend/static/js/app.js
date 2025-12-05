// Story Buddy - Interactive Storyteller for Kids
// ======================================

class StoryBuddy {
    constructor() {
        this.socket = null;
        this.mediaRecorder = null;
        this.audioContext = null;
        this.isRecording = false;
        this.audioChunks = [];
        this.currentLanguage = 'en';
        this.currentVoiceGender = 'female';

        this.initializeElements();
        this.connectSocket();
        this.setupEventListeners();
        this.initializeWaveform();
    }

    initializeElements() {
        this.micButton = document.getElementById('mic-button');
        this.micStatus = document.getElementById('mic-status');
        this.statusText = document.getElementById('status-text');
        this.statusTextSidebar = document.getElementById('status-text-sidebar');
        this.statusDot = document.getElementById('status-dot');
        this.statusDotSidebar = document.getElementById('status-dot-sidebar');
        this.messagesContainer = document.getElementById('messages');
        this.waveformCanvas = document.getElementById('waveform');
        this.waveformCtx = this.waveformCanvas.getContext('2d');
        this.textInput = document.getElementById('text-input');
        this.sendButton = document.getElementById('send-button');
        this.newStoryButton = document.getElementById('new-story-btn');
        this.languageSelect = document.getElementById('language-select');
        this.voiceGenderSelect = document.getElementById('voice-gender');

        // Remove welcome message when first message arrives
        this.welcomeMessageRemoved = false;

        console.log('✓ Story Buddy elements initialized');
    }

    connectSocket() {
        console.log('Initializing Socket.IO connection...');

        this.socket = io({
            transports: ['websocket', 'polling'],
            upgrade: true,
            reconnection: true,
            reconnectionAttempts: 5,
            reconnectionDelay: 1000
        });

        this.socket.on('connect', () => {
            console.log('✓ Connected to Story Buddy server');
            this.updateStatus('Connected! 🌟', true);
            this.micButton.disabled = false;
        });

        this.socket.on('disconnect', (reason) => {
            console.log('✗ Disconnected:', reason);
            this.updateStatus('Disconnected 😢', false);
            this.micButton.disabled = true;
        });

        this.socket.on('connect_error', (error) => {
            console.error('Connection error:', error);
            this.updateStatus('Connection Failed', false);
        });

        this.socket.on('status', (data) => {
            console.log('Status:', data.message);
        });

        this.socket.on('transcript', (data) => {
            this.addMessage('user', data.text);
            this.showThinking();
        });

        this.socket.on('assistant_reply', (data) => {
            // Skip error fallback messages
            if (data.text && data.text.includes("Something went wrong")) {
                console.log('Ignoring error fallback message');
                this.removeThinking();
                return;
            }
            // Store the reply but don't show it yet - wait for TTS
            this.pendingAssistantReply = data.text;
            console.log('Story reply received, waiting for TTS...');
        });

        this.socket.on('tts_audio', (data) => {
            this.removeThinking();
            if (this.pendingAssistantReply) {
                this.addMessage('assistant', this.pendingAssistantReply);
                this.pendingAssistantReply = null;
            }
            this.playAudio(data.url);
        });

        this.socket.on('error', (data) => {
            console.error('Error:', data.message);
        });

        this.socket.on('story_cleared', () => {
            this.resetStoryUI();
        });
    }

    setupEventListeners() {
        // Toggle recording on click
        this.micButton.addEventListener('click', () => {
            if (this.isRecording) {
                this.stopRecording();
            } else {
                this.startRecording();
            }
        });

        // Language selection
        if (this.languageSelect) {
            this.languageSelect.addEventListener('change', (e) => {
                this.currentLanguage = e.target.value;
                console.log('Language changed to:', this.currentLanguage);
                this.socket.emit('set_language', { language: this.currentLanguage });

                // Update placeholder text based on language
                if (this.currentLanguage === 'hi') {
                    this.textInput.placeholder = 'मुझे एक कहानी सुनाओ...';
                    this.micStatus.textContent = '🎤 बोलने के लिए क्लिक करें!';
                } else {
                    this.textInput.placeholder = 'Tell me a story about...';
                    this.micStatus.textContent = '🎤 Click to speak!';
                }
            });
        }

        // Voice gender selection
        if (this.voiceGenderSelect) {
            this.voiceGenderSelect.addEventListener('change', (e) => {
                this.currentVoiceGender = e.target.value;
                console.log('Voice gender changed to:', this.currentVoiceGender);
                this.socket.emit('set_voice', { voice_gender: this.currentVoiceGender });
            });
        }

        // Story category buttons
        document.querySelectorAll('.category-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                let text = btn.dataset.text;

                // Translate request if Hindi is selected
                if (this.currentLanguage === 'hi') {
                    const translations = {
                        'Tell me an exciting story about brave animals in the jungle!': 'मुझे जंगल के बहादुर जानवरों की कहानी सुनाओ!',
                        'Tell me a magical story about wizards and enchanted castles!': 'मुझे जादूगरों और जादुई महलों की कहानी सुनाओ!',
                        'Tell me an amazing story about astronauts exploring space!': 'मुझे अंतरिक्ष यात्रियों की कहानी सुनाओ!',
                        'Tell me a calm and cozy bedtime story!': 'मुझे एक प्यारी सी सोने की कहानी सुनाओ!',
                        'Tell me a story about a kid superhero saving the day!': 'मुझे एक बच्चे सुपरहीरो की कहानी सुनाओ!'
                    };
                    text = translations[text] || text;
                }

                console.log('Story category clicked:', text);
                this.addMessage('user', text);
                this.showThinking();
                this.socket.emit('user_message', { text });
            });
        });

        // Text input
        this.sendButton.addEventListener('click', () => {
            this.sendTextMessage();
        });

        this.textInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                this.sendTextMessage();
            }
        });

        // New Story Button
        if (this.newStoryButton) {
            this.newStoryButton.addEventListener('click', () => {
                if (this.isRecording) {
                    this.stopRecording();
                }
                this.socket.emit('new_story');
            });
        }
    }

    sendTextMessage() {
        const text = this.textInput.value.trim();
        if (text) {
            console.log('Sending text message:', text);
            this.addMessage('user', text);
            this.showThinking();
            this.socket.emit('user_message', { text });
            this.textInput.value = '';
        }
    }

    async startRecording() {
        try {
            const stream = await navigator.mediaDevices.getUserMedia({
                audio: {
                    channelCount: 1,
                    sampleRate: 16000,
                    echoCancellation: true,
                    noiseSuppression: true
                }
            });

            this.audioContext = new AudioContext({ sampleRate: 16000 });
            const source = this.audioContext.createMediaStreamSource(stream);

            this.analyser = this.audioContext.createAnalyser();
            this.analyser.fftSize = 256;
            source.connect(this.analyser);

            const processor = this.audioContext.createScriptProcessor(1024, 1, 1);

            processor.onaudioprocess = (e) => {
                const inputData = e.inputBuffer.getChannelData(0);
                const pcm16 = new Int16Array(inputData.length);
                for (let i = 0; i < inputData.length; i++) {
                    const s = Math.max(-1, Math.min(1, inputData[i]));
                    pcm16[i] = s < 0 ? s * 0x8000 : s * 0x7FFF;
                }
                const base64Audio = this.arrayBufferToBase64(pcm16.buffer);
                this.socket.emit('audio_data', { audio: base64Audio });
            };

            source.connect(processor);
            processor.connect(this.audioContext.destination);

            this.processor = processor;
            this.stream = stream;
            this.isRecording = true;

            this.micButton.classList.add('recording');
            this.micStatus.textContent = this.currentLanguage === 'hi' ?
                '🔴 रिकॉर्डिंग... रोकने के लिए क्लिक करें' :
                '🔴 Recording... Click to stop';
            this.updateStatus('Recording 🎤', true, 'recording');
            this.animateWaveform();

        } catch (error) {
            console.error('Error accessing microphone:', error);
            const msg = this.currentLanguage === 'hi' ?
                'माइक्रोफ़ोन नहीं मिला। कृपया अनुमति जांचें।' :
                'Could not access microphone. Please check permissions.';
            alert(msg);
        }
    }

    stopRecording() {
        if (this.processor) {
            this.processor.disconnect();
        }

        if (this.stream) {
            this.stream.getTracks().forEach(track => track.stop());
        }

        if (this.audioContext) {
            this.audioContext.close();
        }

        this.isRecording = false;
        this.micButton.classList.remove('recording');
        this.micStatus.textContent = this.currentLanguage === 'hi' ?
            '🎤 बोलने के लिए क्लिक करें!' :
            '🎤 Click to speak!';
        this.updateStatus('Connected! 🌟', true);
        cancelAnimationFrame(this.waveformAnimation);
        this.drawIdleWaveform();
    }

    arrayBufferToBase64(buffer) {
        let binary = '';
        const bytes = new Uint8Array(buffer);
        for (let i = 0; i < bytes.byteLength; i++) {
            binary += String.fromCharCode(bytes[i]);
        }
        return window.btoa(binary);
    }

    updateStatus(text, connected, extraClass = '') {
        this.statusText.textContent = text;
        this.statusTextSidebar.textContent = text;

        this.statusDot.className = 'status-dot';
        this.statusDotSidebar.className = 'dot';

        if (connected) {
            this.statusDot.classList.add('connected');
            this.statusDotSidebar.classList.add('connected');
        }

        if (extraClass) {
            this.statusDot.classList.add(extraClass);
        }
    }

    addMessage(sender, text) {
        // Remove welcome message on first real message
        if (!this.welcomeMessageRemoved) {
            const welcomeMsg = this.messagesContainer.querySelector('.welcome-message');
            if (welcomeMsg) {
                welcomeMsg.remove();
                this.welcomeMessageRemoved = true;
            }
        }

        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${sender}`;

        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';

        // Parse Markdown for assistant messages
        if (sender === 'assistant') {
            if (typeof marked !== 'undefined') {
                marked.setOptions({
                    breaks: true,
                    gfm: true
                });
                contentDiv.innerHTML = marked.parse(text);
            } else {
                contentDiv.textContent = text;
            }
        } else {
            contentDiv.textContent = text;
        }

        messageDiv.appendChild(contentDiv);
        this.messagesContainer.appendChild(messageDiv);

        // Scroll to bottom
        const storyContainer = this.messagesContainer.parentElement;
        storyContainer.scrollTop = storyContainer.scrollHeight;
    }

    playAudio(url) {
        const audio = new Audio(url);
        const filename = url.split('/').pop();

        audio.onended = () => {
            console.log('Audio finished, requesting cleanup:', filename);
            this.socket.emit('audio_played', { filename: filename });
        };

        audio.play().catch(err => console.error('Error playing audio:', err));
    }

    showThinking() {
        this.removeThinking();

        const thinkingDiv = document.createElement('div');
        thinkingDiv.id = 'thinking-indicator';
        thinkingDiv.className = 'message assistant';

        const thinkingText = this.currentLanguage === 'hi' ? 'सोच रहा हूं' : 'Story Buddy is thinking';

        thinkingDiv.innerHTML = `
            <div class="message-content" style="display: flex; align-items: center; gap: 12px;">
                <span style="font-size: 24px;">📚</span>
                <span style="font-style: italic; color: #6C757D; font-weight: 500;">${thinkingText}</span>
                <div class="thinking-dots">
                    <span></span>
                    <span></span>
                    <span></span>
                </div>
            </div>
        `;

        this.messagesContainer.appendChild(thinkingDiv);

        const storyContainer = this.messagesContainer.parentElement;
        storyContainer.scrollTop = storyContainer.scrollHeight;
    }

    removeThinking() {
        const thinkingIndicator = document.getElementById('thinking-indicator');
        if (thinkingIndicator) {
            thinkingIndicator.remove();
        }
    }

    resetStoryUI() {
        console.log('Resetting story UI...');
        this.removeThinking();
        this.pendingAssistantReply = null;
        this.messagesContainer.innerHTML = '';

        // Restore welcome message based on language
        const welcomeTitle = this.currentLanguage === 'hi' ?
            'Story Buddy में आपका स्वागत है! 🌟' :
            'Welcome to Story Buddy! 🌟';
        const welcomeText = this.currentLanguage === 'hi' ?
            'मैं आपका जादुई कहानीकार दोस्त हूं! बाईं ओर से कोई कहानी चुनें, या मुझे बताएं कि आप किस तरह की कहानी सुनना चाहते हैं!' :
            'I\'m your magical storytelling friend! Choose a story category from the left, or tell me what kind of story you\'d like to hear!';

        const welcomeHTML = `
            <div class="welcome-message">
                <div class="welcome-icon">
                    <span class="bounce">📚</span>
                    <span class="sparkle">✨</span>
                </div>
                <h2>${welcomeTitle}</h2>
                <p>${welcomeText}</p>
                <div class="welcome-features">
                    <div class="feature"><span>🎤</span><p>${this.currentLanguage === 'hi' ? 'आवाज़ से बोलें' : 'Use Your Voice'}</p></div>
                    <div class="feature"><span>⌨️</span><p>${this.currentLanguage === 'hi' ? 'या टाइप करें' : 'Or Type'}</p></div>
                    <div class="feature"><span>🎭</span><p>${this.currentLanguage === 'hi' ? 'कहानी चुनें' : 'Pick a Story'}</p></div>
                </div>
                <div class="fun-characters">
                    <span class="float-anim">🦁</span>
                    <span class="float-anim delay-1">🏰</span>
                    <span class="float-anim delay-2">🚀</span>
                    <span class="float-anim delay-3">🧙</span>
                    <span class="float-anim delay-4">🦸</span>
                </div>
            </div>`;
        this.messagesContainer.innerHTML = welcomeHTML;
        this.welcomeMessageRemoved = false;
    }

    initializeWaveform() {
        this.drawIdleWaveform();
    }

    drawIdleWaveform() {
        const ctx = this.waveformCtx;
        const canvas = this.waveformCanvas;
        const width = canvas.width;
        const height = canvas.height;

        ctx.clearRect(0, 0, width, height);
        ctx.fillStyle = 'rgba(255, 255, 255, 0.4)';

        const barCount = 40;
        const barWidth = width / barCount - 2;

        for (let i = 0; i < barCount; i++) {
            const barHeight = (Math.sin(i * 0.5) + 1) * height * 0.15;
            const x = i * (barWidth + 2);
            const y = height / 2 - barHeight / 2;
            ctx.fillRect(x, y, barWidth, barHeight);
        }
    }

    animateWaveform() {
        const ctx = this.waveformCtx;
        const canvas = this.waveformCanvas;
        const width = canvas.width;
        const height = canvas.height;

        const bufferLength = this.analyser.frequencyBinCount;
        const dataArray = new Uint8Array(bufferLength);

        const draw = () => {
            this.waveformAnimation = requestAnimationFrame(draw);

            this.analyser.getByteTimeDomainData(dataArray);

            ctx.clearRect(0, 0, width, height);

            // Create rainbow gradient
            const gradient = ctx.createLinearGradient(0, 0, width, 0);
            gradient.addColorStop(0, '#FF6B6B');
            gradient.addColorStop(0.25, '#FFE66D');
            gradient.addColorStop(0.5, '#4ECDC4');
            gradient.addColorStop(0.75, '#A66DD4');
            gradient.addColorStop(1, '#FF8ED4');
            ctx.fillStyle = gradient;

            const barCount = 40;
            const barWidth = width / barCount - 2;

            for (let i = 0; i < barCount; i++) {
                const dataIndex = Math.floor(i * (bufferLength / barCount));
                const value = dataArray[dataIndex] / 255.0;
                const barHeight = (value - 0.5) * height * 2.5;

                const x = i * (barWidth + 2);
                const y = height / 2;

                ctx.fillRect(x, y - Math.abs(barHeight) / 2, barWidth, Math.abs(barHeight));
            }
        };

        draw();
    }
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    new StoryBuddy();
});
