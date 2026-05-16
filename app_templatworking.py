import streamlit as st
import zipfile
import io
import time
import yaml
from pathlib import Path
from jinja2 import Environment, FileSystemLoader

# ========================= CONFIG =========================
st.set_page_config(
    page_title="SAP CPI Rule-Based iFlow Generator",
    layout="wide",
    page_icon="📋"
)

st.title("📋 SAP CPI Rule-Based iFlow ZIP Generator")
st.markdown("**Fully Offline • Rule-Based • Zero LLM • Low Memory Usage**")

st.sidebar.success("✅ Pure Rule-Based Mode | No API Key Required")

# ====================== EXECUTION LOG ======================
execution_log = st.sidebar.empty()

def log_step(current_step: str):
    steps = {
        "supervisor": "🔍 Pattern Matching & Naming",
        "designer": "📐 Flow Structure Design",
        "groovy": "📝 Generating Groovy Scripts",
        "packager": "📦 Creating iFlow ZIP Package"
    }
    
    log_text = "**Execution Progress:**\n\n"
    for step, desc in steps.items():
        if step == current_step:
            log_text += f"→ **{desc}** (Running...)\n"
        elif list(steps.keys()).index(step) < list(steps.keys()).index(current_step):
            log_text += f"✅ {desc}\n"
        else:
            log_text += f"⏳ {desc}\n"
    execution_log.markdown(log_text)

# ====================== LOAD RULES & TEMPLATES ======================
RULES_FILE = Path("rules.yaml")
TEMPLATE_DIR = Path("templates")
GROOVY_TEMPLATE_DIR = Path("groovy_templates")

if not RULES_FILE.exists():
    st.error("❌ `rules.yaml` not found in the root folder!")
    st.stop()

if not TEMPLATE_DIR.exists() or not any(TEMPLATE_DIR.glob("*.zip")):
    st.error("❌ `templates/` folder is empty or missing. Please add at least one base iFlow `.zip` file.")
    st.stop()

if not GROOVY_TEMPLATE_DIR.exists():
    st.warning("⚠️ `groovy_templates/` folder not found. Some Groovy scripts may fail.")

# Load rules
with open(RULES_FILE, encoding="utf-8") as f:
    rules = yaml.safe_load(f)

available_templates = [f.name for f in TEMPLATE_DIR.glob("*.zip")]

# Jinja2 environments
groovy_env = Environment(loader=FileSystemLoader(GROOVY_TEMPLATE_DIR))
manifest_env = Environment(loader=FileSystemLoader("."))

# ====================== AGENT STATE ======================
class AgentState:
    def __init__(self, user_prompt: str):
        self.user_prompt = user_prompt
        self.chosen_template: str = ""
        self.iflow_name: str = ""
        self.iflow_id: str = ""
        self.iflow_spec: dict = {}
        self.groovy_scripts: dict = {}
        self.final_zip_bytes: bytes = b""

# ====================== RULE-BASED NODES ======================
def supervisor_node(state: AgentState):
    log_step("supervisor")
    time.sleep(0.6)

    user_lower = state.user_prompt.lower()
    
    for pattern in rules.get("patterns", []):
        if any(kw.lower() in user_lower for kw in pattern.get("keywords", [])):
            state.chosen_template = pattern.get("template", available_templates[0])
            state.iflow_name = pattern.get("iflow_name", "Generated_CPI_iFlow")
            state.iflow_id = pattern.get("iflow_id", "com_company_generated_iflow")
            state.iflow_spec = pattern.get("spec", {"description": "Generated iFlow"})
            return state

    # Fallback
    state.chosen_template = available_templates[0] if available_templates else ""
    state.iflow_name = "Generated_CPI_iFlow"
    state.iflow_id = "com_company_generated_iflow"
    state.iflow_spec = {"description": "Generated using rule-based engine"}
    return state

def designer_node(state: AgentState):
    log_step("designer")
    time.sleep(0.5)
    return state

def groovy_node(state: AgentState):
    log_step("groovy")
    time.sleep(0.7)

    groovy_mapping = rules.get("groovy_mapping", {})
    
    for script_key, template_name in groovy_mapping.items():
        try:
            template = groovy_env.get_template(template_name)
            context = {
                "user_prompt": state.user_prompt,
                "iflow_spec": state.iflow_spec,
                "retry_count": 3,
                "log_name": "CPI_Payload_Log"
            }
            state.groovy_scripts[script_key] = template.render(**context)
        except Exception as e:
            state.groovy_scripts[script_key] = f"// Error loading template {template_name}\nreturn message;"

    return state

def packager_node(state: AgentState):
    log_step("packager")
    time.sleep(1.0)

    if not state.chosen_template:
        raise ValueError("No template selected")

    template_path = TEMPLATE_DIR / state.chosen_template

    if not template_path.exists():
        raise FileNotFoundError(f"Base template not found: {template_path}")

    with zipfile.ZipFile(template_path, 'r') as z:
        zip_buffer = io.BytesIO()
        
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as new_zip:
            # Copy base files and update manifest
            for item in z.infolist():
                data = z.read(item.filename)
                
                if "MANIFEST.MF" in item.filename.upper():
                    manifest_content = f"""Manifest-Version: 1.0
Bundle-ManifestVersion: 2
Bundle-Name: {state.iflow_name}
Bundle-SymbolicName: {state.iflow_id}
Bundle-Version: 1.0.0
Bundle-Vendor: Your Company
SAP-IFlow-Name: {state.iflow_name}
SAP-IFlow-ID: {state.iflow_id}
SAP-IFlow-Description: {state.iflow_spec.get('description', 'Generated by Rule-Based CPI Agent')}
SAP-IFlow-Created-By: Rule-Based CPI Generator
SAP-IFlow-Created-On: {time.strftime("%Y-%m-%d")}
"""
                    new_zip.writestr(item.filename, manifest_content)
                else:
                    new_zip.writestr(item.filename, data)

            # Add generated Groovy scripts
            for script_name, code in state.groovy_scripts.items():
                new_zip.writestr(f"src/main/resources/script/{script_name}", code.encode('utf-8'))

            # Add manifest.yaml for documentation
            manifest_yaml = f"""apiVersion: v1
kind: IntegrationFlow
metadata:
  name: "{state.iflow_name}"
  id: "{state.iflow_id}"
  version: "1.0.0"
  createdBy: "Rule-Based CPI Generator"
spec:
  description: "{state.iflow_spec.get('description', 'Generated iFlow')}"
  groovyScripts:
    - main.groovy
    - exception_handler.groovy
    - retry_logic.groovy
"""
            new_zip.writestr("manifest.yaml", manifest_yaml)

    zip_buffer.seek(0)
    state.final_zip_bytes = zip_buffer.read()
    return state

# ====================== MAIN UI ======================
user_prompt = st.text_area(
    "Describe your SAP CPI iFlow in natural language:",
    placeholder="Create an iFlow that receives JSON sales orders from Salesforce via HTTPS, maps to IDoc with retry logic and proper logging",
    height=140
)

if st.button("🚀 Generate iFlow ZIP", type="primary", use_container_width=True):
    if not user_prompt.strip():
        st.error("Please enter a description of the iFlow")
    else:
        execution_log.markdown("**Execution Progress:**\n🔄 Starting rule-based engine...")

        with st.spinner("Generating iFlow using rule engine..."):
            try:
                state = AgentState(user_prompt=user_prompt)

                state = supervisor_node(state)
                state = designer_node(state)
                state = groovy_node(state)
                state = packager_node(state)

                st.success("✅ iFlow ZIP generated successfully!")

                st.subheader("📋 Generated iFlow Details")
                st.json({
                    "iFlow Name": state.iflow_name,
                    "iFlow ID": state.iflow_id,
                    "Template Used": state.chosen_template,
                    "Groovy Scripts": list(state.groovy_scripts.keys())
                })

                st.download_button(
                    label="📥 Download Ready-to-Import iFlow ZIP",
                    data=state.final_zip_bytes,
                    file_name=f"{state.iflow_id}.zip",
                    mime="application/zip",
                    use_container_width=True
                )

            except Exception as e:
                st.error(f"❌ Error during generation: {str(e)}")

st.caption("💡 Tip: Add more patterns in rules.yaml and Groovy templates in groovy_templates/ folder")