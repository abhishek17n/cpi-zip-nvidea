import streamlit as st
import zipfile
import io
import os
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, Any
from dotenv import load_dotenv

from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, END
from pydantic import BaseModel, Field

# ========================= CONFIGURATION =========================
load_dotenv()

st.set_page_config(
    page_title="SAP CPI iFlow Generator Pro",
    page_icon="🧠",
    layout="wide"
)

st.title("🧠 SAP CPI Agentic iFlow Generator")
st.markdown("**Enterprise Grade** • XML Injection • Groovy Logic • Bundle Management")

# ====================== API KEY & MODEL ======================
if "gemini_api_key" not in st.session_state:
    st.session_state.gemini_api_key = os.getenv("GOOGLE_API_KEY", "")

api_key = st.sidebar.text_input("🔑 Gemini API Key", value=st.session_state.gemini_api_key, type="password")
selected_model = st.sidebar.selectbox("Model", ["gemini-1.5-pro", "gemini-1.5-flash"])

if not api_key:
    st.warning("⚠️ Enter API Key to proceed.")
    st.stop()

llm = ChatGoogleGenerativeAI(model=selected_model, google_api_key=api_key, temperature=0.1)

# ====================== TEMPLATES ======================
TEMPLATE_DIR = Path("templates")
available_templates = [f.name for f in TEMPLATE_DIR.glob("*.zip")] if TEMPLATE_DIR.exists() else []

if not available_templates:
    st.error("❌ 'templates' folder empty.")
    st.stop()

# ====================== AGENT STATE ======================
class AgentState(BaseModel):
    user_prompt: str
    chosen_template: str = ""
    iflow_name: str = ""
    iflow_id: str = ""
    iflow_spec: Dict[str, Any] = {}
    groovy_scripts: Dict[str, str] = {}
    iflw_xml_custom: str = "" # New: LLM generated XML block
    final_zip_bytes: bytes = b""

# ====================== AGENT NODES ======================
def supervisor_node(state: AgentState):
    prompt = f"Expert SAP Architect: {state.user_prompt}. Available: {available_templates}. Return JSON with chosen_template, iflow_name, iflow_id."
    response = llm.invoke(prompt)
    data = json.loads(re.search(r'\{.*\}', response.content, re.DOTALL).group())
    return {**state.dict(), **data}

def designer_node(state: AgentState):
    prompt = f"""Design the XML for a SAP CPI iFlow: {state.user_prompt}.
    Return JSON: 
    {{
      "description": "...",
      "xml_step": "<bpmn2:callActivity id='MyScriptStep' name='Groovy Logic'><bpmn2:extensionElements><ifl:property><key>script</key><value>main.groovy</value></ifl:property></ifl:extensionElements></bpmn2:callActivity>"
    }}
    """
    response = llm.invoke(prompt)
    data = json.loads(re.search(r'\{.*\}', response.content, re.DOTALL).group())
    return {**state.dict(), "iflow_spec": data, "iflw_xml_custom": data.get("xml_step", "")}

def groovy_node(state: AgentState):
    prompt = f"Write Groovy for: {state.user_prompt}. Return JSON {{ 'filename.groovy': 'code' }}."
    response = llm.invoke(prompt)
    data = json.loads(re.search(r'\{.*\}', response.content, re.DOTALL).group())
    return {**state.dict(), "groovy_scripts": data}

def packager_node(state: AgentState):
    template_path = TEMPLATE_DIR / state["chosen_template"]
    
    # Namespace registration for valid XML output
    ns = {
        'bpmn2': 'http://www.omg.org/spec/BPMN/20100524/MODEL',
        'ifl': 'http:///com.sap.ifl.model/Ifl.xsd',
        'bpmndi': 'http://www.omg.org/spec/BPMN/20100524/DI'
    }
    for prefix, uri in ns.items(): ET.register_namespace(prefix, uri)

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(template_path, 'r') as z:
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as new_zip:
            for item in z.infolist():
                data = z.read(item.filename)
                
                # 1. Update Manifest with Regex (IT Veteran style)
                if "MANIFEST.MF" in item.filename:
                    content = data.decode('utf-8')
                    content = re.sub(r"Bundle-Name:.*", f"Bundle-Name: {state['iflow_name']}", content)
                    content = re.sub(r"Bundle-SymbolicName:.*", f"Bundle-SymbolicName: {state['iflow_id']}", content)
                    new_zip.writestr(item.filename, content)
                
                # 2. Update iFlow XML (Injected Custom Logic)
                elif item.filename.endswith(".iflw"):
                    root = ET.fromstring(data)
                    # We look for the process tag to inject the step
                    process = root.find(".//{http://www.omg.org/spec/BPMN/20100524/MODEL}process")
                    if process is not None and state["iflw_xml_custom"]:
                        new_step = ET.fromstring(state["iflw_xml_custom"])
                        process.append(new_step)
                    new_zip.writestr(item.filename, ET.tostring(root, encoding='utf-8'))
                
                else:
                    new_zip.writestr(item.filename, data)
            
            # 3. Add Scripts
            for name, code in state["groovy_scripts"].items():
                new_zip.writestr(f"src/main/resources/script/{name}", code.encode('utf-8'))
    
    zip_buffer.seek(0)
    return {**state, "final_zip_bytes": zip_buffer.read()}

# ====================== GRAPH SETUP ======================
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

# ====================== UI LOGIC ======================
user_input = st.text_area("Requirement:", height=100)
if st.button("🚀 Generate"):
    result = agent.invoke({"user_prompt": user_input})
    st.success(f"Generated: {result['iflow_id']}")
    st.download_button("Download ZIP", result["final_zip_bytes"], f"{result['iflow_id']}.zip")