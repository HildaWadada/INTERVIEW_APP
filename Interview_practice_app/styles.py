"""
Styles Configuration
Contains all CSS styling for the AI Interview Practice App
"""

APP_STYLES = """
<style>
/* ===== Main Headers ===== */

/* Main app background */
[data-testid="stAppViewContainer"] {
    background-color: #f0f8ff;  /* Light blue, change to any color you like */
}

.main-header {
    font-size: 2.5rem;
    font-weight: bold;
    color: #1f77b4;
    text-align: center;
    margin-bottom: 1rem;
}
.sub-header {
    font-size: 1.2rem;
    color: #555;
    text-align: center;
    margin-bottom: 2rem;
}

/* ===== Chat Messages ===== */
.chat-message {
    padding: 1rem;
    border-radius: 0.5rem;
    margin-bottom: 1rem;
    word-wrap: break-word;
}
.interviewer-message {
    background-color: #fff3e0;
    border-left: 4px solid #ff9800;
}
.candidate-message {
    background-color: #e3f2fd;
    border-left: 4px solid #2196f3;
}

/* ===== Technique Badge ===== */
.technique-badge {
    background-color: #4caf50;
    color: white;
    padding: 0.25rem 0.75rem;
    border-radius: 1rem;
    font-size: 0.85rem;
    font-weight: bold;
    display: inline-block;
    margin-bottom: 0.5rem;
}


/* ===== Info/Warning/Success Boxes ===== */
.info-box { background-color: #e8f5e9; border: 1px solid #4caf50; border-radius: 0.5rem; padding: 1rem; margin: 1rem 0; }
.warning-box { background-color: #fff3cd; border: 1px solid #ffc107; border-radius: 0.5rem; padding: 1rem; margin: 1rem 0; }
.success-box { background-color: #d4edda; border: 1px solid #28a745; border-radius: 0.5rem; padding: 1rem; margin: 1rem 0; }

/* ===== Sidebar ===== */
[data-testid="stSidebar"] { background-color: #f0f8ff; }

/* ===== Buttons ===== */
.stButton>button {
    background-color: #1f77b4; /* Default button color */
    color: white;
    border-radius: 0.5rem;
    padding: 0.5rem 1rem;
    font-weight: bold;
    transition: all 0.3s ease;
}
.stButton>button:hover {
    background-color: #0d5c91; /* Hover color */
    transform: translateY(-2px);
    box-shadow: 0 4px 8px rgba(0,0,0,0.1);
}

/* Top menu bar (hamburger + share) */
[data-testid="stToolbar"] {
    background-color: #1f77b4 !important; /* Your color */
}

/* Change text/icons color */
[data-testid="stToolbar"] svg, 
[data-testid="stToolbar"] button {
    color: white !important; /* Make icons white */
}


/* ===== Progress Bar ===== */
.stProgress>div>div>div { background-color: ; }

/* ===== Metrics ===== */
[data-testid="stMetricValue"] { font-size: 1.2rem; font-weight: 600; }

/* ===== Expander Headers ===== */
.streamlit-expanderHeader { font-weight: 600; font-size: 1.1rem;  }

/* ===== Custom Scrollbar ===== */
::-webkit-scrollbar { width: 8px; height: 8px; }
::-webkit-scrollbar-track { background: #f1f1f1; }
::-webkit-scrollbar-thumb { background: #888; border-radius: 4px; }
::-webkit-scrollbar-thumb:hover { background: #555; }
</style>
"""

def apply_styles():
    """Apply all custom styles to Streamlit app"""
    import streamlit as st
    st.markdown(APP_STYLES, unsafe_allow_html=True)
