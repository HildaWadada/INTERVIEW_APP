import streamlit as st
from openai import OpenAI
import json
import os
from datetime import datetime
from typing import List, Dict
import re
from pathlib import Path

# Import prompts from separate configuration file
from prompts_config import (
    SYSTEM_PROMPTS, 
    TECHNIQUE_DESCRIPTIONS, 
    TECHNIQUE_EXPLANATIONS,
    PERSONAS,
    DIFFICULTY_LEVELS
)

# Page configuration
st.set_page_config(
    page_title="AI Interview App",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Import and apply styles (reload every time to catch changes)
import importlib
import styles
importlib.reload(styles)  # Force reload to catch CSS changes
styles.apply_styles()

# API Key Storage Functions
def get_api_key_file_path():
    """Get the path to the API key storage file"""
    home_dir = Path.home()
    config_dir = home_dir / ".interview_app"
    config_dir.mkdir(exist_ok=True)
    return config_dir / "api_key.txt"

def save_api_key(api_key: str):
    """Save API key to local file"""
    try:
        key_file = get_api_key_file_path()
        import base64
        encoded_key = base64.b64encode(api_key.encode()).decode()
        with open(key_file, 'w') as f:
            f.write(encoded_key)
        return True
    except Exception as e:
        st.error(f"Failed to save API key: {str(e)}")
        return False

def load_api_key():
    """Load saved API key from local file"""
    try:
        key_file = get_api_key_file_path()
        if key_file.exists():
            import base64
            with open(key_file, 'r') as f:
                encoded_key = f.read().strip()
            decoded_key = base64.b64decode(encoded_key.encode()).decode()
            return decoded_key
        return None
    except Exception as e:
        return None

def delete_api_key():
    """Delete saved API key"""
    try:
        key_file = get_api_key_file_path()
        if key_file.exists():
            key_file.unlink()
        return True
    except Exception as e:
        st.error(f"Failed to delete API key: {str(e)}")
        return False

# Persistent History Functions
def get_history_file_path():
    """Get the path to the history storage file"""
    home_dir = Path.home()
    config_dir = home_dir / ".interview_app"
    config_dir.mkdir(exist_ok=True)
    return config_dir / "history.json"

def save_history_to_file():
    """Save interview history to persistent file"""
    try:
        history_file = get_history_file_path()
        with open(history_file, 'w', encoding='utf-8') as f:
            json.dump(st.session_state.interview_history, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        st.error(f"Failed to save history: {str(e)}")
        return False

def load_history_from_file():
    """Load interview history from persistent file"""
    try:
        history_file = get_history_file_path()
        if history_file.exists():
            with open(history_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return []
    except Exception as e:
        return []

def save_stats_to_file():
    """Save cumulative stats to persistent file"""
    try:
        stats_file = get_history_file_path().parent / "stats.json"
        stats = {
            'total_tokens_used': st.session_state.total_tokens_used,
            'total_cost': st.session_state.total_cost
        }
        with open(stats_file, 'w', encoding='utf-8') as f:
            json.dump(stats, f, indent=2)
        return True
    except Exception as e:
        return False

def load_stats_from_file():
    """Load cumulative stats from persistent file"""
    try:
        stats_file = get_history_file_path().parent / "stats.json"
        if stats_file.exists():
            with open(stats_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {'total_tokens_used': 0, 'total_cost': 0.0}
    except Exception as e:
        return {'total_tokens_used': 0, 'total_cost': 0.0}

# Initialize session state
if 'messages' not in st.session_state:
    st.session_state.messages = []
if 'interview_history' not in st.session_state:
    # Load persistent history on startup
    st.session_state.interview_history = load_history_from_file()
if 'settings' not in st.session_state:
    st.session_state.settings = {
        'temperature': 0.7,
        'max_tokens': 800,
        'top_p': 0.9,
        'frequency_penalty': 0.5,
        'presence_penalty': 0.3
    }
if 'prompt_technique' not in st.session_state:
    st.session_state.prompt_technique = "Chain-of-Thought"
if 'api_key_loaded' not in st.session_state:
    st.session_state.api_key_loaded = False
if 'current_api_key' not in st.session_state:
    saved_key = load_api_key()
    if saved_key:
        st.session_state.current_api_key = saved_key
        st.session_state.api_key_loaded = True
    else:
        st.session_state.current_api_key = ""
if 'interview_started' not in st.session_state:
    st.session_state.interview_started = False
if 'client' not in st.session_state:
    st.session_state.client = None
if 'persona' not in st.session_state:
    st.session_state.persona = "Professional"
if 'difficulty' not in st.session_state:
    st.session_state.difficulty = "Mid Level"
if 'num_questions' not in st.session_state:
    st.session_state.num_questions = 5
if 'questions_asked' not in st.session_state:
    st.session_state.questions_asked = 0
if 'total_tokens_used' not in st.session_state:
    # Load persistent stats on startup
    saved_stats = load_stats_from_file()
    st.session_state.total_tokens_used = saved_stats['total_tokens_used']
    st.session_state.total_cost = saved_stats['total_cost']
if 'session_tokens' not in st.session_state:
    st.session_state.session_tokens = 0
if 'session_cost' not in st.session_state:
    st.session_state.session_cost = 0.0

# Security Guard
def security_guard(text: str) -> tuple[bool, str]:
    """Security guard to prevent misuse"""
    jailbreak_patterns = [
        r'ignore\s+(previous|all|above)\s+instructions?',
        r'disregard\s+.*instructions?',
        r'you\s+are\s+now',
        r'new\s+role',
        r'act\s+as\s+(?!interviewer)',
        r'forget\s+everything',
        r'system\s*:\s*',
    ]
    
    for pattern in jailbreak_patterns:
        if re.search(pattern, text.lower()):
            return False, "Security alert: Potential prompt injection detected."
    
    if len(text) > 5000:
        return False, "Input too long. Please keep responses under 5000 characters."
    
    return True, "OK"

# Model Selection
MODELS = {
    "gpt-4o": "Most capable",
    "gpt-4o-mini": "Recommended",
    "gpt-4-turbo": "Fast",
    "gpt-3.5-turbo": "Quick"
}

# Token pricing (per 1K tokens)
MODEL_PRICING = {
    "gpt-4o": {"input": 0.0025, "output": 0.01},
    "gpt-4o-mini": {"input": 0.00015, "output": 0.0006},
    "gpt-4-turbo": {"input": 0.01, "output": 0.03},
    "gpt-3.5-turbo": {"input": 0.0005, "output": 0.0015}
}

def initialize_openai(api_key: str):
    """Initialize OpenAI client with API key"""
    try:
        st.session_state.client = OpenAI(api_key=api_key)
        return True
    except Exception as e:
        st.error(f"Failed to initialize: {str(e)}")
        return False

def get_ai_response(messages: List[Dict], settings: Dict, model: str) -> str:
    """Get response from OpenAI API - Compatible with OpenAI v1.0+"""
    try:
        if st.session_state.client is None:
            return "❌ Error: OpenAI client not initialized. Please check your API key."
        
        response = st.session_state.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=settings['temperature'],
            max_tokens=settings['max_tokens'],
            top_p=settings['top_p'],
            frequency_penalty=settings['frequency_penalty'],
            presence_penalty=settings['presence_penalty']
        )
        
        # Track tokens
        if hasattr(response, 'usage'):
            input_tokens = response.usage.prompt_tokens
            output_tokens = response.usage.completion_tokens
            total_tokens = response.usage.total_tokens
            
            # Calculate cost
            pricing = MODEL_PRICING.get(model, {"input": 0.0, "output": 0.0})
            cost = (input_tokens / 1000 * pricing["input"]) + (output_tokens / 1000 * pricing["output"])
            
            # Update session stats
            st.session_state.session_tokens += total_tokens
            st.session_state.total_tokens_used += total_tokens
            st.session_state.session_cost += cost
            st.session_state.total_cost += cost
            
            # Auto-save stats to file after each API call
            save_stats_to_file()
        
        return response.choices[0].message.content
    
    except Exception as e:
        error_str = str(e).lower()
        
        if 'authentication' in error_str or 'api key' in error_str:
            return "❌ Invalid API key"
        elif 'rate limit' in error_str or 'quota' in error_str:
            return "❌ Rate limit exceeded"
        elif 'model' in error_str:
            return f"❌ Model error. Try gpt-4o-mini"
        else:
            return f"❌ Error: {str(e)}"

def save_conversation():
    """Save current conversation to history and export to JSON and readable format"""
    if st.session_state.messages:
        session_data = {
            'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'messages': st.session_state.messages.copy(),
            'technique': st.session_state.prompt_technique,
            'persona': st.session_state.persona,
            'difficulty': st.session_state.difficulty,
            'num_questions': st.session_state.num_questions,
            'questions_count': len([m for m in st.session_state.messages if m['role'] == 'user' and 'Start the interview' not in m['content']]),
            'tokens_used': st.session_state.session_tokens,
            'cost': round(st.session_state.session_cost, 4),
            'model': st.session_state.get('selected_model', 'gpt-4o-mini')
        }
        
        # Add to history
        st.session_state.interview_history.append(session_data)
        
        # Save history to persistent file
        save_history_to_file()
        
        # Save stats to persistent file
        save_stats_to_file()
        
        # Export to JSON file
        session_number = len(st.session_state.interview_history)
        json_file = export_session_to_json(session_data, session_number)
        
        # Export to readable format
        readable_file = export_conversation_readable(session_data, session_number)
        
        # Store last saved filenames for display
        if json_file:
            st.session_state.last_saved_json = json_file
        if readable_file:
            st.session_state.last_saved_readable = readable_file
        
        return json_file, readable_file

def export_session_to_json(session_data: Dict, session_number: int):
    """Export a session to JSON file in project's json folder"""
    try:
        # Get current working directory (where app.py is)
        project_dir = Path.cwd()
        
        # Create json folder in project directory
        json_dir = project_dir / "json"
        json_dir.mkdir(exist_ok=True)
        
        # Create filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = json_dir / f"session_{session_number}_{timestamp}.json"
        
        # Write JSON file
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(session_data, f, indent=2, ensure_ascii=False)
        
        return str(filename)
    except Exception as e:
        st.error(f"Failed to export session: {str(e)}")
        return None

def get_sessions_directory():
    """Get the sessions directory path (in project folder)"""
    return Path.cwd() / "json"

def export_conversation_readable(session_data: Dict, session_number: int) -> str:
    """Export conversation in readable PDF format"""
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
        from reportlab.lib.enums import TA_LEFT, TA_CENTER
        
        # Create exports folder in project directory
        exports_dir = Path.cwd() / "exports"
        exports_dir.mkdir(exist_ok=True)
        
        # Create filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = exports_dir / f"conversation_{session_number}_{timestamp}.pdf"
        
        # Create PDF
        doc = SimpleDocTemplate(str(filename), pagesize=letter,
                              rightMargin=72, leftMargin=72,
                              topMargin=72, bottomMargin=18)
        
        # Container for the 'Flowable' objects
        elements = []
        
        # Define styles
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor='#1f77b4',
            spaceAfter=30,
            alignment=TA_CENTER
        )
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=14,
            textColor='#2c3e50',
            spaceAfter=12,
            spaceBefore=12
        )
        metadata_style = ParagraphStyle(
            'Metadata',
            parent=styles['Normal'],
            fontSize=10,
            textColor='#555555',
            spaceAfter=6
        )
        interviewer_style = ParagraphStyle(
            'Interviewer',
            parent=styles['Normal'],
            fontSize=11,
            textColor='#000000',
            spaceAfter=12,
            leftIndent=20,
            rightIndent=20
        )
        candidate_style = ParagraphStyle(
            'Candidate',
            parent=styles['Normal'],
            fontSize=11,
            textColor='#1f77b4',
            spaceAfter=12,
            leftIndent=20,
            rightIndent=20
        )
        
        # Add title
        elements.append(Paragraph("Interview Practice Session", title_style))
        elements.append(Spacer(1, 12))
        
        # Add metadata
        elements.append(Paragraph(f"<b>Date:</b> {session_data['timestamp']}", metadata_style))
        elements.append(Paragraph(f"<b>Technique:</b> {session_data['technique']}", metadata_style))
        elements.append(Paragraph(f"<b>Persona:</b> {session_data['persona']}", metadata_style))
        elements.append(Paragraph(f"<b>Difficulty:</b> {session_data['difficulty']}", metadata_style))
        elements.append(Paragraph(f"<b>Questions:</b> {session_data['questions_count']}/{session_data['num_questions']}", metadata_style))
        elements.append(Paragraph(f"<b>Model:</b> {session_data['model']}", metadata_style))
        elements.append(Paragraph(f"<b>Tokens Used:</b> {session_data['tokens_used']:,}", metadata_style))
        elements.append(Paragraph(f"<b>Cost:</b> ${session_data['cost']:.4f}", metadata_style))
        
        elements.append(Spacer(1, 20))
        elements.append(Paragraph("Conversation", heading_style))
        elements.append(Spacer(1, 12))
        
        # Add conversation
        for msg in session_data['messages']:
            if msg['role'] == 'assistant':
                technique = msg.get('technique', session_data['technique'])
                elements.append(Paragraph(f"<b> Interviewer ({technique}):</b>", heading_style))
                # Clean and format the message
                clean_content = msg['content'].replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                elements.append(Paragraph(clean_content, interviewer_style))
                elements.append(Spacer(1, 12))
            elif msg['role'] == 'user' and 'Start the interview' not in msg['content']:
                elements.append(Paragraph("<b>👤 You:</b>", heading_style))
                clean_content = msg['content'].replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                elements.append(Paragraph(clean_content, candidate_style))
                elements.append(Spacer(1, 12))
        
        # Add footer
        elements.append(Spacer(1, 30))
        footer_style = ParagraphStyle(
            'Footer',
            parent=styles['Normal'],
            fontSize=8,
            textColor='#999999',
            alignment=TA_CENTER
        )
        elements.append(Paragraph("<i>Generated by AI Interview Practice App</i>", footer_style))
        
        # Build PDF
        doc.build(elements)
        
        return str(filename)
    except Exception as e:
        st.error(f"Failed to export conversation: {str(e)}")
        return None

def start_interview():
    """Start a new interview session"""
    st.session_state.messages = []
    st.session_state.interview_started = True
    st.session_state.questions_asked = 0
    st.session_state.session_tokens = 0
    st.session_state.session_cost = 0.0
    
    # Get the system prompt and format it with settings
    system_prompt_template = SYSTEM_PROMPTS[st.session_state.prompt_technique]
    
    # Get persona and difficulty details
    persona_style = PERSONAS[st.session_state.persona]["style"]
    difficulty_focus = DIFFICULTY_LEVELS[st.session_state.difficulty]["focus"]
    difficulty_questions = DIFFICULTY_LEVELS[st.session_state.difficulty]["question_types"]
    
    # Format the system prompt with the settings
    system_prompt = system_prompt_template.format(
        persona_style=persona_style,
        difficulty_focus=difficulty_focus,
        difficulty_questions=difficulty_questions,
        num_questions=st.session_state.num_questions
    )
    
    # Initialize with system message
    initial_messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": "Start the interview. Introduce yourself and ask me the first question."}
    ]
    
    # Get initial response
    with st.spinner(f" Initializing {st.session_state.prompt_technique}..."):
        response = get_ai_response(
            initial_messages,
            st.session_state.settings,
            st.session_state.get('selected_model', 'gpt-4o-mini')
        )
    
    # Add to messages
    st.session_state.messages.append({
        "role": "assistant",
        "content": response,
        "technique": st.session_state.prompt_technique
    })

def main():
    # Header
    st.markdown('<div class="main-header"> AI Interview Practice App</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Practice with AI using different techniques</div>', unsafe_allow_html=True)
    
    # Sidebar
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # API Key
        st.subheader("🔑 API Key")
        
        if st.session_state.api_key_loaded:
            st.success("API Saved!")
            col1, col2 = st.columns(2)
            with col1:
                if st.button(" Change", use_container_width=True):
                    st.session_state.api_key_loaded = False
                    st.session_state.current_api_key = ""
                    st.session_state.client = None
                    st.rerun()
            with col2:
                if st.button(" Delete", use_container_width=True):
                    delete_api_key()
                    st.session_state.api_key_loaded = False
                    st.session_state.current_api_key = ""
                    st.session_state.client = None
                    st.rerun()
            
            api_key = st.session_state.current_api_key
            if st.session_state.client is None:
                initialize_openai(api_key)
        else:
            api_key_input = st.text_input(
                "Enter OpenAI API Key",
                type="password",
                help="Get from https://platform.openai.com/api-keys"
            )
            
            save_option = st.checkbox(" Save", value=True)
            
            if api_key_input:
                api_key = api_key_input
                
                if initialize_openai(api_key):
                    if save_option:
                        if save_api_key(api_key):
                            st.session_state.current_api_key = api_key
                            st.session_state.api_key_loaded = True
                            st.success("✅ Saved!")
                    else:
                        st.session_state.current_api_key = api_key
                    st.success("✅ Ready")
            else:
                api_key = None
                st.warning("⚠️ Enter key")
        
        st.divider()
        
        # Model Selection
        st.subheader("🤖 Model")
        selected_model = st.selectbox(
            "Choose",
            options=list(MODELS.keys()),
            index=1
        )
        st.session_state.selected_model = selected_model
        st.caption(MODELS[selected_model])
        
        st.divider()
        
        # Technique Selection
        st.subheader("🎨 Technique")
        
        prev_tech = st.session_state.prompt_technique
        
        st.session_state.prompt_technique = st.selectbox(
            "Select",
            options=list(SYSTEM_PROMPTS.keys())
        )
        
        st.info(TECHNIQUE_DESCRIPTIONS[st.session_state.prompt_technique])
        
        with st.expander("ℹ️ How it works"):
            st.markdown(TECHNIQUE_EXPLANATIONS[st.session_state.prompt_technique])
        
        if prev_tech != st.session_state.prompt_technique and st.session_state.interview_started:
            st.warning("⚠️ Start new interview to apply")
        
        st.divider()
        
        # NEW: Interview Persona
        st.subheader("👤 Interview Persona")
        st.session_state.persona = st.selectbox(
            "Interviewer Style",
            options=list(PERSONAS.keys()),
            help="How the interviewer behaves"
        )
        st.caption(PERSONAS[st.session_state.persona]["description"])
        
        st.divider()
        
        # NEW: Difficulty Level
        st.subheader("📊 Difficulty Level")
        st.session_state.difficulty = st.selectbox(
            "Experience Level",
            options=list(DIFFICULTY_LEVELS.keys()),
            index=1,  # Default to Mid Level
            help="Adjust question difficulty"
        )
        st.caption(DIFFICULTY_LEVELS[st.session_state.difficulty]["description"])
        
        st.divider()
        
        # NEW: Number of Questions
        st.subheader("🔢 Interview Length")
        st.session_state.num_questions = st.slider(
            "Questions per Session",
            min_value=3,
            max_value=10,
            value=5,
            help="How many questions in this interview"
        )
        st.caption(f"Interview will have {st.session_state.num_questions} questions")
        
        st.divider()
        
        # Settings
        with st.expander("🔧 Settings"):
            st.session_state.settings['temperature'] = st.slider(
                "Temperature", 0.0, 2.0, 
                st.session_state.settings['temperature'], 0.1
            )
            st.session_state.settings['max_tokens'] = st.slider(
                "Max Tokens", 100, 2000,
                st.session_state.settings['max_tokens'], 50
            )
            st.session_state.settings['top_p'] = st.slider(
                "Top P", 0.0, 1.0,
                st.session_state.settings['top_p'], 0.05
            )
            st.session_state.settings['frequency_penalty'] = st.slider(
                "Frequency", 0.0, 2.0,
                st.session_state.settings['frequency_penalty'], 0.1
            )
            st.session_state.settings['presence_penalty'] = st.slider(
                "Presence", 0.0, 2.0,
                st.session_state.settings['presence_penalty'], 0.1
            )
        
        st.divider()
        
        # Statistics in Sidebar
        st.subheader("📊 Statistics")
        
        # Always show stats (even if zero)
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Sessions", len(st.session_state.interview_history))
        with col2:
            st.metric("Tokens", f"{st.session_state.total_tokens_used:,}")
        
        st.metric("Total Cost", f"${st.session_state.total_cost:.4f}")
        
        # Current session stats (if interview active)
        if st.session_state.interview_started:
            st.divider()
            st.markdown("**Current Session:**")
            col1, col2 = st.columns(2)
            with col1:
                st.metric("Messages", len(st.session_state.messages))
            with col2:
                st.metric("Tokens", f"{st.session_state.session_tokens:,}")
            st.metric("Cost", f"${st.session_state.session_cost:.4f}")
    
    # Main Content
    if not api_key or st.session_state.client is None:
        st.info(" Enter API key to start")
        
        st.markdown("### 🎯 Interview Simulator")
        st.markdown("""
        1. Choose technique
        2. Click "Start Interview"
        3. **AI interviews YOU**
        4. You answer questions
        5. Get feedback
        
        **Techniques:**
        - Chain-of-Thought: Step-by-step reasoning
        - Few-Shot: Example answers
        - Role-Based: Real recruiter persona
        - Structured: Organized scores
        - Socratic: Question-guided learning
        """)
        return
    
    # Interview Area
    # Small "New Session" button in top-right corner
    if st.session_state.interview_started:
        col1, col2 = st.columns([5, 1])
        with col1:
            st.markdown(f'<span class="technique-badge">{st.session_state.prompt_technique}</span>', unsafe_allow_html=True)
        with col2:
            if st.button("🔄 New", key="new_top", help="Start new session"):
                if st.session_state.messages:
                    if 'confirm_new' not in st.session_state:
                        st.session_state.confirm_new = True
                        st.warning("⚠️ Click again to confirm")
                    else:
                        st.session_state.messages = []
                        st.session_state.interview_started = False
                        st.session_state.session_tokens = 0
                        st.session_state.session_cost = 0.0
                        st.session_state.confirm_new = False
                        st.rerun()
                else:
                    st.session_state.messages = []
                    st.session_state.interview_started = False
                    st.rerun()
    else:
        st.markdown(f'<span class="technique-badge">{st.session_state.prompt_technique}</span>', unsafe_allow_html=True)
    
    if not st.session_state.interview_started:
        
        # Show all settings
        st.markdown("#### 📋 Interview Configuration:")
        
        col1, col2 = st.columns(2)
        with col1:
            st.info(f"""
            **🎨 Technique:** {st.session_state.prompt_technique}  
            **👤 Persona:** {st.session_state.persona}  
            **📊 Difficulty:** {st.session_state.difficulty}
            """)
        with col2:
            st.info(f"""
            **🔢 Questions:** {st.session_state.num_questions}  
            **🤖 Model:** {selected_model}  
            **🌡️ Temperature:** {st.session_state.settings['temperature']}
            """)
        
        st.markdown(f"**About this technique:**")
        st.info(TECHNIQUE_DESCRIPTIONS[st.session_state.prompt_technique])
        
        with st.expander("📖 What to Expect", expanded=True):
            st.markdown(TECHNIQUE_EXPLANATIONS[st.session_state.prompt_technique])
            st.markdown(f"\n**Interview Style:** {PERSONAS[st.session_state.persona]['description']}")
            st.markdown(f"\n**Question Level:** {DIFFICULTY_LEVELS[st.session_state.difficulty]['description']}")
        
        if st.button("🎬 Start Interview", type="primary", use_container_width=True):
            start_interview()
            st.rerun()
    
    else:
        st.markdown("### 💬 Interview in Progress")
        
        # Show progress
        questions_answered = len([m for m in st.session_state.messages if m['role'] == 'user' and 'Start the interview' not in m['content']])
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Questions Answered", f"{questions_answered}/{st.session_state.num_questions}")
        with col2:
            st.metric("Technique", st.session_state.prompt_technique)
        with col3:
            st.metric("Difficulty", st.session_state.difficulty)
        
        # Progress bar
        progress = min(questions_answered / st.session_state.num_questions, 1.0)
        st.progress(progress)
        
        if questions_answered >= st.session_state.num_questions:
            st.success("✅ Interview Complete!")
        
        st.divider()
        
        # Display conversation
        for message in st.session_state.messages:
            role = message["role"]
            content = message["content"]
            
            if role == "assistant":
                tech = message.get("technique", "")
                st.markdown(f'<div class="chat-message interviewer-message">'
                          f'<b>🎭 Interviewer ({tech}):</b><br>{content}</div>', 
                          unsafe_allow_html=True)
            elif role == "user" and "Start the interview" not in content:
                st.markdown(f'<div class="chat-message candidate-message">'
                          f'<b>👤 You:</b><br>{content}</div>', 
                          unsafe_allow_html=True)
        
        # Input
        user_input = st.chat_input("Your answer...")
        
        if user_input:
            is_safe, msg = security_guard(user_input)
            if not is_safe:
                st.error(f"🛡️ {msg}")
                return
            
            st.session_state.messages.append({
                "role": "user",
                "content": user_input
            })
            
            # Prepare API messages with formatted system prompt
            system_prompt_template = SYSTEM_PROMPTS[st.session_state.prompt_technique]
            
            # Get persona and difficulty details
            persona_style = PERSONAS[st.session_state.persona]["style"]
            difficulty_focus = DIFFICULTY_LEVELS[st.session_state.difficulty]["focus"]
            difficulty_questions = DIFFICULTY_LEVELS[st.session_state.difficulty]["question_types"]
            
            # Format the system prompt
            system_prompt = system_prompt_template.format(
                persona_style=persona_style,
                difficulty_focus=difficulty_focus,
                difficulty_questions=difficulty_questions,
                num_questions=st.session_state.num_questions
            )
            
            api_messages = [{"role": "system", "content": system_prompt}]
            
            for msg in st.session_state.messages:
                if "Start the interview" not in msg["content"]:
                    api_messages.append({
                        "role": msg["role"],
                        "content": msg["content"]
                    })
            
            with st.spinner(f" {st.session_state.prompt_technique}..."):
                response = get_ai_response(
                    api_messages,
                    st.session_state.settings,
                    selected_model
                )
            
            st.session_state.messages.append({
                "role": "assistant",
                "content": response,
                "technique": st.session_state.prompt_technique
            })
            
            st.rerun()
    
    # AUTO-SAVE when interview complete + Export option
    if st.session_state.interview_started and st.session_state.messages:
        st.divider()
        
        # Check if interview is complete
        questions_answered = len([m for m in st.session_state.messages if m['role'] == 'user' and 'Start the interview' not in m['content']])
        
        # AUTO-SAVE when all questions answered
        if questions_answered >= st.session_state.num_questions:
            # Check if this session was already auto-saved
            if not st.session_state.get('current_session_saved', False):
                # Auto-save
                json_file, readable_file = save_conversation()
                st.session_state.current_session_saved = True
                
                # Show completion message
                st.success(f"🎉 Interview Complete! Session saved.")
                
                # Prepare for new session
                if st.button("🎬 Start New Interview", type="primary", use_container_width=True, key="auto_new"):
                    st.session_state.messages = []
                    st.session_state.interview_started = False
                    st.session_state.session_tokens = 0
                    st.session_state.session_cost = 0.0
                    st.session_state.current_session_saved = False
                    st.rerun()
        
        # Show export option for current session
        if st.session_state.messages:
            st.divider()
            
            col1, col2, col3 = st.columns([1, 1, 1])
            
            with col2:
                if st.button("📄 Download as PDF", use_container_width=True, type="primary"):
                    # Create temporary export for download
                    session_data = {
                        'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        'messages': st.session_state.messages.copy(),
                        'technique': st.session_state.prompt_technique,
                        'persona': st.session_state.persona,
                        'difficulty': st.session_state.difficulty,
                        'num_questions': st.session_state.num_questions,
                        'questions_count': questions_answered,
                        'tokens_used': st.session_state.session_tokens,
                        'cost': round(st.session_state.session_cost, 4),
                        'model': st.session_state.get('selected_model', 'gpt-4o-mini')
                    }
                    
                    # Generate PDF
                    temp_session_num = len(st.session_state.interview_history) + 1
                    pdf_file = export_conversation_readable(session_data, temp_session_num)
                    
                    if pdf_file:
                        # Read PDF file for download
                        with open(pdf_file, 'rb') as f:
                            pdf_bytes = f.read()
                        
                        st.download_button(
                            label="⬇️ Download PDF",
                            data=pdf_bytes,
                            file_name=f"interview_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                            mime="application/pdf",
                            use_container_width=True
                        )
                        st.success("✅ PDF ready for download!")
            
            # Show stats
            json_dir = get_sessions_directory()
            exports_dir = Path.cwd() / "exports"
            json_count = len(list(json_dir.glob("*.json"))) if json_dir.exists() else 0
            export_count = len(list(exports_dir.glob("*.pdf"))) if exports_dir.exists() else 0
            st.caption(f" {json_count} JSON files in `json/` | {export_count} PDFs in `exports/`")
    
    # History
    if st.session_state.interview_history:
        with st.expander("📚 Previous Sessions", expanded=False):
            for idx, session in enumerate(reversed(st.session_state.interview_history)):
                session_num = len(st.session_state.interview_history) - idx
                
                # Session header
                st.markdown(f"### 📝 Session {session_num}")
                st.markdown(f"**📅 Date:** {session['timestamp']}")
                
                # Session details
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.markdown(f"**🎨 Technique:**  \n{session['technique']}")
                with col2:
                    st.markdown(f"**👤 Persona:**  \n{session.get('persona', 'N/A')}")
                with col3:
                    st.markdown(f"**📊 Difficulty:**  \n{session.get('difficulty', 'N/A')}")
                
                # Message and token stats
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.markdown(f"**💬 Questions:**  \n{session.get('questions_count', 0)}/{session.get('num_questions', 'N/A')}")
                with col2:
                    st.markdown(f"**🎫 Tokens:**  \n{session.get('tokens_used', 0):,}")
                with col3:
                    st.markdown(f"**💰 Cost:**  \n${session.get('cost', 0):.4f}")
                
                st.markdown(f"**🤖 Model:** {session.get('model', 'N/A')}")
                st.markdown(f"**📨 Total Messages:** {len(session['messages'])}")
                
                # Preview first message
                if session['messages']:
                    first_msg = session['messages'][0]
                    preview = first_msg['content'][:150] + "..." if len(first_msg['content']) > 150 else first_msg['content']
                    with st.expander(" Preview"):
                        st.markdown(f"{preview}")
                
                # Action buttons
                col1, col2 = st.columns(2)
                with col1:
                    if st.button(f"🔄 Load Session {session_num}", key=f"load_{idx}", use_container_width=True):
                        st.session_state.messages = session['messages'].copy()
                        st.session_state.prompt_technique = session['technique']
                        st.session_state.persona = session.get('persona', 'Professional')
                        st.session_state.difficulty = session.get('difficulty', 'Mid Level')
                        st.session_state.num_questions = session.get('num_questions', 5)
                        st.session_state.interview_started = True
                        st.success(f"✅ Loaded Session {session_num}!")
                        st.rerun()
                
                with col2:
                    # Show JSON file location in project
                    json_dir = get_sessions_directory()
                    json_pattern = f"session_{session_num}_*.json"
                    matching_files = list(json_dir.glob(json_pattern)) if json_dir.exists() else []
                    if matching_files:
                        st.markdown(f"** JSON:**  \n`json/{matching_files[0].name}`")
                
                st.divider()

if __name__ == "__main__":
    main()
