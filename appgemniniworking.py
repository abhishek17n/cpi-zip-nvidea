import streamlit as st
import zipfile
import io
import os
import json
from pathlib import Path
from typing import Dict, Any
from dotenv import load_dotenv

from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, END
from pydantic import BaseModel, Field

# ========================= CONFIGURATION =========================
load_dotenv()

st.set_page_config(
    page_title="SAP CPI iFlow Generator",
    page_icon="🧠",
    layout="wide"
)

st.title("🧠 SAP CPI Agentic iFlow ZIP Generator")
st.markdown("**Powered by Google Gemini** • Generates ready-to-import iFlow ZIP files")

# ====================== API KEY ======================
if "gemini_api_key" not in st.session_state:
    st.session_state.gemini_api_key = os.getenv("GOOGLE_API_KEY", "")

api_key = st.sidebar.text_input(
    "🔑 Gemini API Key",
    value=st.session_state.gemini_api_key,
    type="password",
    help="Get your free API key from https://aistudio.google.com/app/apikey"
)

if api_key:
    st.session_state.gemini_api_key = api_key

# Model Selection
model_options = {
    "gemini-3.1-pro": "Gemini 3.1 Pro (Best Quality)",
    "gemini-3-flash": "Gemini 3 Flash (Fast & Efficient)",
    "gemini-2.5-pro": "Gemini 2.5 Pro",
    "gemini-2.5-flash-lite": "Gemini 2.5 Flash Lite"
}

selected_model = st.sidebar.selectbox(
    "Select Gemini Model",
    options=list(model_options.keys()),
    format_func=lambda x: model_options[x]
)

if not api_key:
    st.warning("⚠️ Please enter your Gemini API Key in the sidebar to continue.")
    st.stop()

# Initialize LLM
llm = ChatGoogleGenerativeAI(
    model=selected_model,
    google_api_key=api_key,
    temperature=0.2,
    max_tokens=4096,
    top_p=0.95,
)

st.sidebar.success(f"✅ Connected to **{model_options[selected_model]}**")

# ====================== TEMPLATES ======================
TEMPLATE_DIR = Path("templates")

if not TEMPLATE_DIR.exists():
    st.error("❌ 'templates' folder not found! Please create it and add at least one base iFlow .zip file.")
    st.stop()

available_templates = [f.name for f in TEMPLATE_DIR.glob("*.zip")]

if not available_templates:
    st.error("❌ No .zip files found in 'templates/' folder. Please add base iFlow templates.")
    st.stop()

# ====================== AGENT STATE ======================
class AgentState(BaseModel):
    user_prompt: str = Field(...)
    chosen_template: str = Field(...)
    iflow_name: str = Field(...)
    iflow_id: str = Field(...)
    iflow_spec: Dict[str, Any] = Field(default_factory=dict)
    groovy_scripts: Dict[str, str] = Field(default_factory=dict)
    final_zip_bytes: bytes = Field(default=b"")

# ====================== AGENT NODES ======================
def supervisor_node(state: AgentState):
    prompt = f"""You are an expert SAP CPI Integration Consultant.

User Request: {state.user_prompt}

Available base templates: {available_templates}

Choose the most suitable template and suggest proper naming.

Return **only** valid JSON:
{{
  "chosen_template": "exact_template_name.zip",
  "iflow_name": "Human Readable iFlow Name",
  "iflow_id": "com_company_your_iflow_id_in_lowercase_with_underscore"
}}
"""
    response = llm.invoke(prompt)
    try:
        data = json.loads(response.content.strip())
        state.chosen_template = data.get("chosen_template", available_templates[0])
        state.iflow_name = data.get("iflow_name", "Generated CPI iFlow")
        state.iflow_id = data.get("iflow_id", "com_company_generated_iflow")
    except:
        state.chosen_template = available_templates[0]
        state.iflow_name = "Generated CPI iFlow"
        state.iflow_id = "com_company_generated_iflow"
    return state


def designer_node(state: AgentState):
    prompt = f"""Design a clean and efficient SAP CPI iFlow for the following requirement:

{state.user_prompt}

Return only JSON:
{{
  "steps": ["list of steps"],
  "description": "short description",
  "parameters": ["any externalized parameters"]
}}
"""
    response = llm.invoke(prompt)
    try:
        state.iflow_spec = json.loads(response.content.strip())
    except:
        state.iflow_spec = {
            "steps": ["HTTPS Sender", "Groovy Script", "Content Modifier", "HTTPS Receiver"],
            "description": "Generated integration flow"
        }
    return state


def groovy_node(state: AgentState):
    prompt = f"""Write high-quality, production-ready Groovy scripts for this SAP CPI iFlow.

Requirement: {state.user_prompt}
Flow Spec: {json.dumps(state.iflow_spec, indent=2)}

Follow CPI best practices:
- Proper logging using messageLog
- Good error handling
- Clean code with comments
- Use of exchange properties where appropriate

Return only JSON object with script names as keys:
{{
  "main.groovy": "full groovy code here",
  "helper.groovy": "another script if needed"
}}
"""
    response = llm.invoke(prompt)
    try:
        state.groovy_scripts = json.loads(response.content.strip())
    except:
        state.groovy_scripts = {
            "main.groovy": "// Auto-generated Groovy Script\nreturn message;"
        }
    return state


def packager_node(state: AgentState):
    """Package everything into a valid CPI iFlow ZIP"""
    template_path = TEMPLATE_DIR / state.chosen_template
    
    with zipfile.ZipFile(template_path, 'r') as z:
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as new_zip:
            for item in z.infolist():
                data = z.read(item.filename)
                
                if "MANIFEST.MF" in item.filename:
                    content = data.decode('utf-8')
                    # Update manifest
                    content = content.replace("Bundle-Name: .*", f"Bundle-Name: {state.iflow_name}", 1) if "Bundle-Name" in content else content
                    content = content.replace("Bundle-SymbolicName: .*", f"Bundle-SymbolicName: {state.iflow_id}", 1) if "Bundle-SymbolicName" in content else content
                    content = content.replace("Origin-Bundle-Name: .*", f"Origin-Bundle-Name: {state.iflow_name}", 1) if "Origin-Bundle-Name" in content else content
                    content = content.replace("Origin-Bundle-SymbolicName: .*", f"Origin-Bundle-SymbolicName: {state.iflow_id}", 1) if "Origin-Bundle-SymbolicName" in content else content
                    new_zip.writestr(item.filename, content)
                else:
                    new_zip.writestr(item.filename, data)
            
            # Add generated Groovy scripts
            for script_name, code in state.groovy_scripts.items():
                new_zip.writestr(f"src/main/resources/script/{script_name}", code.encode('utf-8'))
    
    zip_buffer.seek(0)
    state.final_zip_bytes = zip_buffer.read()
    return state


# ====================== BUILD LANGGRAPH ======================
workflow = StateGraph(AgentState)

workflow.add_node("supervisor", supervisor_node)
workflow.add_node("designer", designer_node)
workflow.add_node("groovy", groovy_node)
workflow.add_node("packager", packager_node)

workflow.set_entry_point("supervisor")
workflow.add_edge("supervisor", "designer")
workflow.add_edge("designer", "groovy")
workflow.add_edge("groovy", "packager")
workflow.add_edge("packager", END)

agent = workflow.compile()

# ====================== STREAMLIT UI ======================
user_prompt = st.text_area(
    "Describe your SAP CPI iFlow in natural language:",
    placeholder="Create an iFlow that receives sales orders from Salesforce via REST, transforms the data using Groovy, and posts it to S/4HANA OData API",
    height=150
)

col1, col2 = st.columns([3, 1])

with col1:
    if st.button("🚀 Generate iFlow ZIP", type="primary", use_container_width=True):
        if not user_prompt:
            st.error("Please enter a description for the iFlow")
        else:
            with st.spinner(f"🤖 Gemini is generating your iFlow using {model_options[selected_model]}..."):
                try:
                    initial_state = AgentState(
                        user_prompt=user_prompt,
                        chosen_template="",
                        iflow_name="",
                        iflow_id=""
                    )
                    
                    result = agent.invoke(initial_state)
                    
                    st.success("✅ iFlow generated successfully!")
                    
                    # Display details
                    # st.subheader("iFlow Details")
                    # st.json({
                    #     "iFlow Name": result.iflow_name,
                    #     "iFlow ID": result.iflow_id,
                    #     "Template Used": result.chosen_template,
                    #     "Groovy Scripts Generated": list(result.groovy_scripts.keys())
                    # })
                    
                    # # Download button
                    # st.download_button(
                    #     label="📥 Download Ready-to-Import iFlow ZIP",
                    #     data=result.final_zip_bytes,
                    #     file_name=f"{result.iflow_id}.zip",
                    #     mime="application/zip",
                    #     use_container_width=True
                    # )
                    # Display details
                    st.subheader("iFlow Details")
                    st.json({
                        "iFlow Name": result.get("iflow_name"),
                        "iFlow ID": result.get("iflow_id"),
                        "Template Used": result.get("chosen_template"),
                        "Groovy Scripts Generated": list(result.get("groovy_scripts", {}).keys())
                    })

                    # Download button
                    st.download_button(
                        label="📥 Download Ready-to-Import iFlow ZIP",
                        data=result.get("final_zip_bytes"),
                        file_name=f"{result.get('iflow_id')}.zip",
                        mime="application/zip",
                        use_container_width=True
                    )
                except Exception as e:
                    st.error(f"Error during generation: {str(e)}")

with col2:
    st.info("**How to use:**\n"
            "1. Enter your requirement\n"
            "2. Click Generate\n"
            "3. Download the ZIP\n"
            "4. Import it directly into your BTP CPI tenant")

st.caption("Note: This tool runs completely outside your BTP trial → zero impact on your 2 GB quota")