cf api https://api.cf.us10-001.hana.ondemand.com
cf login

cpi-iflow-agent-sf.cfapps.us10-001.hana.ondemand.com

langchain-google-genai>=2.0.0

# Core Framework
langgraph>=0.2.0
langchain>=0.3.0

# Gemini Integration

langchain-nvidia-ai-endpoints==0.3.5

# UI
streamlit>=1.38.0

# Utilities
python-dotenv>=1.0.0
pydantic>=2.0.0

# Optional but recommended for better ZIP handling and debugging
zipfile36>=0.1.3 ; python_version < "3.12"   # Only needed for older Python