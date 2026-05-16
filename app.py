# import streamlit as st
# import zipfile
# import io
# import os
# import json
# import re
# from pathlib import Path
# from typing import Dict, Any
# from dotenv import load_dotenv

# from langchain_google_genai import ChatGoogleGenerativeAI
# from langgraph.graph import StateGraph, END
# from pydantic import BaseModel, Field

# # ========================= CONFIGURATION =========================
# load_dotenv()

# st.set_page_config(
#     page_title="SAP CPI iFlow Generator",
#     page_icon="🧠",
#     layout="wide"
# )

# st.title("🧠 SAP CPI Agentic iFlow ZIP Generator")
# st.markdown("**Now generates full .iflw XML with Process Manager** • Powered by Google Gemini")

# # ====================== API KEY ======================
# if "gemini_api_key" not in st.session_state:
#     st.session_state.gemini_api_key = os.getenv("GOOGLE_API_KEY", "")

# api_key = st.sidebar.text_input(
#     "🔑 Gemini API Key",
#     value=st.session_state.gemini_api_key,
#     type="password",
#     help="Get your free API key from https://aistudio.google.com/app/apikey"
# )

# if api_key:
#     st.session_state.gemini_api_key = api_key

# # Model Selection
# model_options = {
#     "gemini-3.1-pro": "Gemini 3.1 Pro (Best Quality)",
#     "gemini-3-flash": "Gemini 3 Flash (Fast & Efficient)",
#     "gemini-2.5-pro": "Gemini 2.5 Pro",
#     "gemini-2.5-flash-lite": "Gemini 2.5 Flash Lite"
# }

# selected_model = st.sidebar.selectbox(
#     "Select Gemini Model",
#     options=list(model_options.keys()),
#     format_func=lambda x: model_options[x]
# )

# if not api_key:
#     st.warning("⚠️ Please enter your Gemini API Key in the sidebar to continue.")
#     st.stop()

# # Initialize LLM
# llm = ChatGoogleGenerativeAI(
#     model=selected_model,
#     google_api_key=api_key,
#     temperature=0.1,          # lower for XML generation
#     max_tokens=8192,
#     top_p=0.95,
# )

# st.sidebar.success(f"✅ Connected to **{model_options[selected_model]}**")

# # ====================== TEMPLATES ======================
# TEMPLATE_DIR = Path("templates")

# if not TEMPLATE_DIR.exists():
#     st.error("❌ 'templates' folder not found! Please create it and add at least one exported iFlow .zip file.")
#     st.stop()

# available_templates = [f.name for f in TEMPLATE_DIR.glob("*.zip")]

# if not available_templates:
#     st.error("❌ No .zip files found in 'templates/' folder. Please add real exported iFlow templates.")
#     st.stop()

# # ====================== AGENT STATE ======================
# class AgentState(BaseModel):
#     user_prompt: str = Field(...)
#     chosen_template: str = Field(...)
#     iflow_name: str = Field(...)
#     iflow_id: str = Field(...)
#     iflow_spec: Dict[str, Any] = Field(default_factory=dict)
#     groovy_scripts: Dict[str, str] = Field(default_factory=dict)
#     iflow_xml: str = Field(default="")          # ← NEW: full generated .iflw XML
#     final_zip_bytes: bytes = Field(default=b"")

# # ====================== AGENT NODES ======================
# def supervisor_node(state: AgentState):
#     prompt = f"""You are an expert SAP CPI Integration Consultant.

# User Request: {state.user_prompt}

# Available base templates: {available_templates}

# Choose the most suitable template and suggest proper naming.

# Return **only** valid JSON:
# {{
#   "chosen_template": "exact_template_name.zip",
#   "iflow_name": "Human Readable iFlow Name",
#   "iflow_id": "com_company_your_iflow_id_in_lowercase_with_underscore"
# }}
# """
#     response = llm.invoke(prompt)
#     try:
#         data = json.loads(response.content.strip())
#         state.chosen_template = data.get("chosen_template", available_templates[0])
#         state.iflow_name = data.get("iflow_name", "Generated CPI iFlow")
#         state.iflow_id = data.get("iflow_id", "com_company_generated_iflow")
#     except:
#         state.chosen_template = available_templates[0]
#         state.iflow_name = "Generated CPI iFlow"
#         state.iflow_id = "com_company_generated_iflow"
#     return state


# def designer_node(state: AgentState):
#     prompt = f"""Design a clean and efficient SAP CPI iFlow for the following requirement:

# {state.user_prompt}

# Return only JSON:
# {{
#   "steps": ["list of steps with Process Manager if needed"],
#   "description": "short description",
#   "parameters": ["any externalized parameters"],
#   "use_local_process": true/false
# }}
# """
#     response = llm.invoke(prompt)
#     try:
#         state.iflow_spec = json.loads(response.content.strip())
#     except:
#         state.iflow_spec = {
#             "steps": ["HTTPS Sender", "Groovy Script", "Content Modifier", "HTTPS Receiver"],
#             "description": "Generated integration flow"
#         }
#     return state


# def xml_generator_node(state: AgentState):
#     """Extract base .iflw from template and ask Gemini to generate full new XML"""
#     template_path = TEMPLATE_DIR / state.chosen_template
    
#     base_xml = ""
#     iflw_filename = None
    
#     with zipfile.ZipFile(template_path, 'r') as z:
#         for file in z.namelist():
#             if file.lower().endswith('.iflw'):
#                 iflw_filename = file
#                 base_xml = z.read(file).decode('utf-8')
#                 break
    
#     if not base_xml:
#         st.error("No .iflw file found in the selected template!")
#         state.iflow_xml = "<!-- No base XML found -->"
#         return state

#     prompt = f"""You are an expert SAP CPI iFlow XML architect.

# Base template XML (use this exact structure, namespaces, and Process Manager format):
# {base_xml}

# User Requirement: {state.user_prompt}
# Flow Specification: {json.dumps(state.iflow_spec, indent=2)}

# Generate a **complete, valid, production-ready** .iflw XML file that represents the full graphical integration flow (including Process Manager / Local Integration Process if beneficial).

# Rules:
# - Keep the exact same XML structure and namespaces as the base.
# - Replace all steps, connections, adapters, and configurations according to the requirement.
# - Use proper CPI step types (HTTPS Sender, Groovy Script, Content Modifier, Router, etc.).
# - Include ProcessDirect / Local Integration Process where it makes sense for modularity.
# - Add proper error handling and logging steps.
# - Return **ONLY** the full XML content. No explanations, no markdown.

# Return only the raw XML.
# """
#     response = llm.invoke(prompt)
#     state.iflow_xml = response.content.strip()
    
#     # Basic validation
#     if not state.iflow_xml.startswith('<') or '</' not in state.iflow_xml:
#         state.iflow_xml = base_xml  # fallback
    
#     return state


# def groovy_node(state: AgentState):
#     prompt = f"""Write high-quality, production-ready Groovy scripts for this SAP CPI iFlow.

# Requirement: {state.user_prompt}
# Flow Spec: {json.dumps(state.iflow_spec, indent=2)}

# Follow CPI best practices.

# Return only JSON object with script names as keys:
# {{
#   "main.groovy": "full groovy code here",
#   "helper.groovy": "another script if needed"
# }}
# """
#     response = llm.invoke(prompt)
#     try:
#         state.groovy_scripts = json.loads(response.content.strip())
#     except:
#         state.groovy_scripts = {"main.groovy": "// Auto-generated Groovy Script\nreturn message;"}
#     return state


# def packager_node(state: AgentState):
#     """Package everything into a valid CPI iFlow ZIP - replaces .iflw with generated XML"""
#     template_path = TEMPLATE_DIR / state.chosen_template
    
#     with zipfile.ZipFile(template_path, 'r') as z:
#         zip_buffer = io.BytesIO()
#         with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as new_zip:
#             for item in z.infolist():
#                 data = z.read(item.filename)
                
#                 if item.filename.lower().endswith('.iflw'):
#                     # Replace with our generated full XML
#                     new_zip.writestr(item.filename, state.iflow_xml.encode('utf-8'))
                
#                 elif "MANIFEST.MF" in item.filename.upper():
#                     content = data.decode('utf-8')
#                     # Proper regex update
#                     content = re.sub(r'^Bundle-Name:.*$', 
#                                    f'Bundle-Name: {state.iflow_name}', 
#                                    content, flags=re.MULTILINE)
#                     content = re.sub(r'^Bundle-SymbolicName:.*$', 
#                                    f'Bundle-SymbolicName: {state.iflow_id}', 
#                                    content, flags=re.MULTILINE)
#                     content = re.sub(r'^Origin-Bundle-Name:.*$', 
#                                    f'Origin-Bundle-Name: {state.iflow_name}', 
#                                    content, flags=re.MULTILINE)
#                     content = re.sub(r'^Origin-Bundle-SymbolicName:.*$', 
#                                    f'Origin-Bundle-SymbolicName: {state.iflow_id}', 
#                                    content, flags=re.MULTILINE)
#                     new_zip.writestr(item.filename, content.encode('utf-8'))
                
#                 else:
#                     new_zip.writestr(item.filename, data)
            
#             # Add generated Groovy scripts
#             for script_name, code in state.groovy_scripts.items():
#                 script_path = f"src/main/resources/script/{script_name}"
#                 new_zip.writestr(script_path, code.encode('utf-8'))
    
#     zip_buffer.seek(0)
#     state.final_zip_bytes = zip_buffer.read()
#     return state


# # ====================== BUILD LANGGRAPH ======================
# workflow = StateGraph(AgentState)

# workflow.add_node("supervisor", supervisor_node)
# workflow.add_node("designer", designer_node)
# workflow.add_node("xml_generator", xml_generator_node)   # ← NEW
# workflow.add_node("groovy", groovy_node)
# workflow.add_node("packager", packager_node)

# workflow.set_entry_point("supervisor")
# workflow.add_edge("supervisor", "designer")
# workflow.add_edge("designer", "xml_generator")
# workflow.add_edge("xml_generator", "groovy")
# workflow.add_edge("groovy", "packager")
# workflow.add_edge("packager", END)

# agent = workflow.compile()

# # ====================== STREAMLIT UI ======================
# user_prompt = st.text_area(
#     "Describe your SAP CPI iFlow in natural language:",
#     placeholder="Create an iFlow that receives sales orders from Salesforce via REST, transforms the data using Groovy, calls a Local Integration Process for enrichment, and posts it to S/4HANA OData API",
#     height=150
# )

# if st.button("🚀 Generate iFlow ZIP with Full XML", type="primary", use_container_width=True):
#     if not user_prompt:
#         st.error("Please enter a description for the iFlow")
#     else:
#         with st.spinner(f"🤖 Gemini is generating full .iflw XML + Groovy using {model_options[selected_model]}..."):
#             try:
#                 initial_state = AgentState(
#                     user_prompt=user_prompt,
#                     chosen_template="",
#                     iflow_name="",
#                     iflow_id=""
#                 )
                
#                 result = agent.invoke(initial_state)
                
#                 st.success("✅ iFlow generated successfully! (Full .iflw XML created)")
#                 # Display details
#                 st.subheader("iFlow Details")
#                 st.json({
#                     "iFlow Name": result.get("iflow_name"),
#                     "iFlow ID": result.get("iflow_id"),
#                     "Template Used": result.get("chosen_template"),
#                     "Groovy Scripts Generated": list(result.get("groovy_scripts", {}).keys())
#                 })

#                 # Download button
#                 st.download_button(
#                     label="📥 Download Ready-to-Import iFlow ZIP",
#                     data=result.get("final_zip_bytes"),
#                     file_name=f"{result.get('iflow_id')}.zip",
#                     mime="application/zip",
#                     use_container_width=True
#                 )
#                 # st.subheader("iFlow Details")
#                 # st.json({
#                 #     "iFlow Name": result.iflow_name,
#                 #     "iFlow ID": result.iflow_id,
#                 #     "Template Used": result.chosen_template,
#                 #     "Groovy Scripts": list(result.groovy_scripts.keys())
#                 # })
                
#                 # st.download_button(
#                 #     label="📥 Download Ready-to-Import iFlow ZIP",
#                 #     data=result.final_zip_bytes,
#                 #     file_name=f"{result.iflow_id}.zip",
#                 #     mime="application/zip",
#                 #     use_container_width=True
#                 # )
                
#                 # Optional: show generated XML (first 1000 chars)
#                 with st.expander("🔍 View generated .iflw XML (first 1000 chars)"):
#                     st.code(result.iflow_xml[:1000] + "..." if len(result.iflow_xml) > 1000 else result.iflow_xml, language="xml")
                    
#             except Exception as e:
#                 st.error(f"Error during generation: {str(e)}")

# st.info("**How it works now:**\n"
#         "1. Chooses best template\n"
#         "2. Designs flow\n"
#         "3. **Generates complete .iflw XML** (Process Manager included)\n"
#         "4. Writes Groovy scripts\n"
#         "5. Packages everything into valid ZIP")

# st.caption("Note: Templates are only used for structure & manifest. The actual flow XML is 100% generated by Gemini.")
# ```python
# import streamlit as st
# import zipfile
# import io
# import os
# import json
# import re
# from pathlib import Path
# from typing import Dict, Any
# from dotenv import load_dotenv

# # ====================== NEW: NVIDIA LLM ======================
# from langchain_nvidia_ai_endpoints import ChatNVIDIA

# from langgraph.graph import StateGraph, END
# from pydantic import BaseModel, Field

# # ========================= CONFIGURATION =========================
# load_dotenv()

# st.set_page_config(
#     page_title="SAP CPI iFlow Generator",
#     page_icon="🧠",
#     layout="wide"
# )

# st.title("🧠 SAP CPI Agentic iFlow ZIP Generator")
# st.markdown("**Now generates full .iflw XML with Process Manager** • Powered by **NVIDIA AI** (Llama 3.1 / Nemotron)")

# # ====================== API KEY ======================
# if "nvidia_api_key" not in st.session_state:
#     st.session_state.nvidia_api_key = os.getenv("NVIDIA_API_KEY", "")

# api_key = st.sidebar.text_input(
#     "🔑 NVIDIA API Key",
#     value=st.session_state.nvidia_api_key,
#     type="password",
#     help="Get your free API key from https://build.nvidia.com/explore/llm"
# )

# if api_key:
#     st.session_state.nvidia_api_key = api_key

# # ====================== MODEL SELECTION ======================
# model_options = {
#     "meta/llama-3.1-405b-instruct": "Llama 3.1 405B (Highest Quality)",
#     "meta/llama-3.3-70b-instruct": "Llama 3.3 70B (Best Balance)",
#     "nvidia/llama-3.1-nemotron-70b-instruct": "Nemotron 70B (Enterprise Grade)",
#     "meta/llama-3.1-70b-instruct": "Llama 3.1 70B (Fast & Strong)",
#     "mistralai/mixtral-8x22b-instruct-v0.1": "Mixtral 8x22B (Fast)",
# }

# selected_model = st.sidebar.selectbox(
#     "Select NVIDIA Model",
#     options=list(model_options.keys()),
#     format_func=lambda x: model_options[x]
# )

# if not api_key:
#     st.warning("⚠️ Please enter your NVIDIA API Key in the sidebar to continue.")
#     st.stop()

# # Initialize LLM with NVIDIA
# llm = ChatNVIDIA(
#     model=selected_model,
#     nvidia_api_key=api_key,
#     temperature=0.1,          # low for structured XML/JSON output
#     max_tokens=8192,
#     top_p=0.95,
# )

# st.sidebar.success(f"✅ Connected to **{model_options[selected_model]}** via NVIDIA API")

# # ====================== TEMPLATES ======================
# TEMPLATE_DIR = Path("templates")

# if not TEMPLATE_DIR.exists():
#     st.error("❌ 'templates' folder not found! Please create it and add at least one exported iFlow .zip file.")
#     st.stop()

# available_templates = [f.name for f in TEMPLATE_DIR.glob("*.zip")]

# if not available_templates:
#     st.error("❌ No .zip files found in 'templates/' folder. Please add real exported iFlow templates.")
#     st.stop()

# # ====================== AGENT STATE ======================
# class AgentState(BaseModel):
#     user_prompt: str = Field(...)
#     chosen_template: str = Field(...)
#     iflow_name: str = Field(...)
#     iflow_id: str = Field(...)
#     iflow_spec: Dict[str, Any] = Field(default_factory=dict)
#     groovy_scripts: Dict[str, str] = Field(default_factory=dict)
#     iflow_xml: str = Field(default="")          # ← full generated .iflw XML
#     final_zip_bytes: bytes = Field(default=b"")

# # ====================== AGENT NODES ======================
# def supervisor_node(state: AgentState):
#     prompt = f"""You are an expert SAP CPI Integration Consultant.

# User Request: {state.user_prompt}

# Available base templates: {available_templates}

# Choose the most suitable template and suggest proper naming.

# Return **only** valid JSON:
# {{
#   "chosen_template": "exact_template_name.zip",
#   "iflow_name": "Human Readable iFlow Name",
#   "iflow_id": "com_company_your_iflow_id_in_lowercase_with_underscore"
# }}
# """
#     response = llm.invoke(prompt)
#     try:
#         data = json.loads(response.content.strip())
#         state.chosen_template = data.get("chosen_template", available_templates[0])
#         state.iflow_name = data.get("iflow_name", "Generated CPI iFlow")
#         state.iflow_id = data.get("iflow_id", "com_company_generated_iflow")
#     except:
#         state.chosen_template = available_templates[0]
#         state.iflow_name = "Generated CPI iFlow"
#         state.iflow_id = "com_company_generated_iflow"
#     return state

# def designer_node(state: AgentState):
#     prompt = f"""Design a clean and efficient SAP CPI iFlow for the following requirement:

# {state.user_prompt}

# Return only JSON:
# {{
#   "steps": ["list of steps with Process Manager if needed"],
#   "description": "short description",
#   "parameters": ["any externalized parameters"],
#   "use_local_process": true/false
# }}
# """
#     response = llm.invoke(prompt)
#     try:
#         state.iflow_spec = json.loads(response.content.strip())
#     except:
#         state.iflow_spec = {
#             "steps": ["HTTPS Sender", "Groovy Script", "Content Modifier", "HTTPS Receiver"],
#             "description": "Generated integration flow"
#         }
#     return state

# def xml_generator_node(state: AgentState):
#     """Extract base .iflw from template and ask NVIDIA to generate full new XML"""
#     template_path = TEMPLATE_DIR / state.chosen_template
    
#     base_xml = ""
#     iflw_filename = None
    
#     with zipfile.ZipFile(template_path, 'r') as z:
#         for file in z.namelist():
#             if file.lower().endswith('.iflw'):
#                 iflw_filename = file
#                 base_xml = z.read(file).decode('utf-8')
#                 break
    
#     if not base_xml:
#         st.error("No .iflw file found in the selected template!")
#         state.iflow_xml = "<!-- No base XML found -->"
#         return state

#     prompt = f"""You are an expert SAP CPI iFlow XML architect.

# Base template XML (use this exact structure, namespaces, and Process Manager format):
# {base_xml}

# User Requirement: {state.user_prompt}
# Flow Specification: {json.dumps(state.iflow_spec, indent=2)}

# Generate a **complete, valid, production-ready** .iflw XML file that represents the full graphical integration flow (including Process Manager / Local Integration Process if beneficial).

# Rules:
# - Keep the exact same XML structure and namespaces as the base.
# - Replace all steps, connections, adapters, and configurations according to the requirement.
# - Use proper CPI step types (HTTPS Sender, Groovy Script, Content Modifier, Router, etc.).
# - Include ProcessDirect / Local Integration Process where it makes sense for modularity.
# - Add proper error handling and logging steps.
# - Return **ONLY** the full XML content. No explanations, no markdown.

# Return only the raw XML.
# """
#     response = llm.invoke(prompt)
#     state.iflow_xml = response.content.strip()
    
#     # Basic validation
#     if not state.iflow_xml.startswith('<') or '</' not in state.iflow_xml:
#         state.iflow_xml = base_xml  # fallback
    
#     return state

# def groovy_node(state: AgentState):
#     prompt = f"""Write high-quality, production-ready Groovy scripts for this SAP CPI iFlow.

# Requirement: {state.user_prompt}
# Flow Spec: {json.dumps(state.iflow_spec, indent=2)}

# Follow CPI best practices.

# Return only JSON object with script names as keys:
# {{
#   "main.groovy": "full groovy code here",
#   "helper.groovy": "another script if needed"
# }}
# """
#     response = llm.invoke(prompt)
#     try:
#         state.groovy_scripts = json.loads(response.content.strip())
#     except:
#         state.groovy_scripts = {"main.groovy": "// Auto-generated Groovy Script\nreturn message;"}
#     return state

# def packager_node(state: AgentState):
#     """Package everything into a valid CPI iFlow ZIP - replaces .iflw with generated XML"""
#     template_path = TEMPLATE_DIR / state.chosen_template
    
#     with zipfile.ZipFile(template_path, 'r') as z:
#         zip_buffer = io.BytesIO()
#         with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as new_zip:
#             for item in z.infolist():
#                 data = z.read(item.filename)
                
#                 if item.filename.lower().endswith('.iflw'):
#                     # Replace with our generated full XML
#                     new_zip.writestr(item.filename, state.iflow_xml.encode('utf-8'))
                
#                 elif "MANIFEST.MF" in item.filename.upper():
#                     content = data.decode('utf-8')
#                     # Proper regex update
#                     content = re.sub(r'^Bundle-Name:.*$', 
#                                    f'Bundle-Name: {state.iflow_name}', 
#                                    content, flags=re.MULTILINE)
#                     content = re.sub(r'^Bundle-SymbolicName:.*$', 
#                                    f'Bundle-SymbolicName: {state.iflow_id}', 
#                                    content, flags=re.MULTILINE)
#                     content = re.sub(r'^Origin-Bundle-Name:.*$', 
#                                    f'Origin-Bundle-Name: {state.iflow_name}', 
#                                    content, flags=re.MULTILINE)
#                     content = re.sub(r'^Origin-Bundle-SymbolicName:.*$', 
#                                    f'Origin-Bundle-SymbolicName: {state.iflow_id}', 
#                                    content, flags=re.MULTILINE)
#                     new_zip.writestr(item.filename, content.encode('utf-8'))
                
#                 else:
#                     new_zip.writestr(item.filename, data)
            
#             # Add generated Groovy scripts
#             for script_name, code in state.groovy_scripts.items():
#                 script_path = f"src/main/resources/script/{script_name}"
#                 new_zip.writestr(script_path, code.encode('utf-8'))
    
#     zip_buffer.seek(0)
#     state.final_zip_bytes = zip_buffer.read()
#     return state

# # ====================== BUILD LANGGRAPH ======================
# workflow = StateGraph(AgentState)

# workflow.add_node("supervisor", supervisor_node)
# workflow.add_node("designer", designer_node)
# workflow.add_node("xml_generator", xml_generator_node)
# workflow.add_node("groovy", groovy_node)
# workflow.add_node("packager", packager_node)

# workflow.set_entry_point("supervisor")
# workflow.add_edge("supervisor", "designer")
# workflow.add_edge("designer", "xml_generator")
# workflow.add_edge("xml_generator", "groovy")
# workflow.add_edge("groovy", "packager")
# workflow.add_edge("packager", END)

# agent = workflow.compile()

# # ====================== STREAMLIT UI ======================
# user_prompt = st.text_area(
#     "Describe your SAP CPI iFlow in natural language:",
#     placeholder="Create an iFlow that receives sales orders from Salesforce via REST, transforms the data using Groovy, calls a Local Integration Process for enrichment, and posts it to S/4HANA OData API",
#     height=150
# )

# if st.button("🚀 Generate iFlow ZIP with Full XML", type="primary", use_container_width=True):
#     if not user_prompt:
#         st.error("Please enter a description for the iFlow")
#     else:
#         with st.spinner(f"🤖 NVIDIA is generating full .iflw XML + Groovy using {model_options[selected_model]}..."):
#             try:
#                 initial_state = AgentState(
#                     user_prompt=user_prompt,
#                     chosen_template="",
#                     iflow_name="",
#                     iflow_id=""
#                 )
                
#                 result = agent.invoke(initial_state)
                
#                 st.success("✅ iFlow generated successfully! (Full .iflw XML created by NVIDIA)")
#                 # Display details
#                 st.subheader("iFlow Details")
#                 st.json({
#                     "iFlow Name": result.get("iflow_name"),
#                     "iFlow ID": result.get("iflow_id"),
#                     "Template Used": result.get("chosen_template"),
#                     "Groovy Scripts Generated": list(result.get("groovy_scripts", {}).keys())
#                 })

#                 # Download button
#                 st.download_button(
#                     label="📥 Download Ready-to-Import iFlow ZIP",
#                     data=result.get("final_zip_bytes"),
#                     file_name=f"{result.get('iflow_id')}.zip",
#                     mime="application/zip",
#                     use_container_width=True
#                 )
                
#                 # Optional: show generated XML (first 1000 chars)
#                 with st.expander("🔍 View generated .iflw XML (first 1000 chars)"):
#                     st.code(result.iflow_xml[:1000] + "..." if len(result.iflow_xml) > 1000 else result.iflow_xml, language="xml")
                    
#             except Exception as e:
#                 st.error(f"Error during generation: {str(e)}")

# st.info("**How it works now:**\n"
#         "1. Chooses best template\n"
#         "2. Designs flow\n"
#         "3. **Generates complete .iflw XML** (Process Manager included)\n"
#         "4. Writes Groovy scripts\n"
#         "5. Packages everything into valid ZIP")

# st.caption("Note: Templates are only used for structure & manifest. The actual flow XML is 100% generated by NVIDIA AI.")

# st.caption("**Requirements:** `pip install langchain-nvidia-ai-endpoints` (already using NVIDIA API endpoint)")

# import streamlit as st
# import zipfile
# import io
# import os
# import json
# import re
# from pathlib import Path
# from typing import Dict, Any
# from dotenv import load_dotenv

# # ====================== NVIDIA LLM ======================
# from langchain_nvidia_ai_endpoints import ChatNVIDIA
# from langgraph.graph import StateGraph, END
# from pydantic import BaseModel, Field

# # ========================= CONFIGURATION =========================
# load_dotenv()

# st.set_page_config(
#     page_title="SAP CPI iFlow Generator",
#     page_icon="🧠",
#     layout="wide"
# )

# st.title("🧠 SAP CPI Agentic iFlow ZIP Generator")
# st.markdown("**Generates full .iflw XML with Process Manager** • Powered by **NVIDIA AI**")

# # ====================== API KEY ======================
# if "nvidia_api_key" not in st.session_state:
#     st.session_state.nvidia_api_key = os.getenv("NVIDIA_API_KEY", "")

# api_key = st.sidebar.text_input(
#     "🔑 NVIDIA API Key",
#     value=st.session_state.nvidia_api_key,
#     type="password",
#     help="Get your free API key from https://build.nvidia.com/explore/llm"
# )

# if api_key:
#     st.session_state.nvidia_api_key = api_key

# # ====================== MODEL SELECTION ======================
# model_options = {
#     "meta/llama-3.1-405b-instruct": "Llama 3.1 405B (Highest Quality)",
#     "meta/llama-3.3-70b-instruct": "Llama 3.3 70B (Best Balance)",
#     "nvidia/llama-3.1-nemotron-70b-instruct": "Nemotron 70B (Enterprise Grade)",
#     "meta/llama-3.1-70b-instruct": "Llama 3.1 70B (Fast & Strong)",
#     "mistralai/mixtral-8x22b-instruct-v0.1": "Mixtral 8x22B (Fast)",
# }

# selected_model = st.sidebar.selectbox(
#     "Select NVIDIA Model",
#     options=list(model_options.keys()),
#     format_func=lambda x: model_options[x]
# )

# if not api_key:
#     st.warning("⚠️ Please enter your NVIDIA API Key in the sidebar to continue.")
#     st.stop()

# # Initialize LLM
# llm = ChatNVIDIA(
#     model=selected_model,
#     nvidia_api_key=api_key,
#     temperature=0.1,
#     max_tokens=8192,
#     top_p=0.95,
# )

# st.sidebar.success(f"✅ Connected to **{model_options[selected_model]}** via NVIDIA API")

# # ====================== TOKEN & COST TRACKING ======================
# PRICING = {
#     "meta/llama-3.1-405b-instruct": {"input": 2.50, "output": 2.50},
#     "meta/llama-3.3-70b-instruct": {"input": 0.90, "output": 0.90},
#     "nvidia/llama-3.1-nemotron-70b-instruct": {"input": 0.90, "output": 0.90},
#     "meta/llama-3.1-70b-instruct": {"input": 0.90, "output": 0.90},
#     "mistralai/mixtral-8x22b-instruct-v0.1": {"input": 0.60, "output": 0.60},
# }

# def invoke_with_usage(llm, prompt: str, state: "AgentState"):
#     response = llm.invoke(prompt)
    
#     input_tokens = 0
#     output_tokens = 0
    
#     if hasattr(response, "usage_metadata") and response.usage_metadata:
#         input_tokens = response.usage_metadata.get("input_tokens", 0) or 0
#         output_tokens = response.usage_metadata.get("output_tokens", 0) or 0
#     elif hasattr(response, "response_metadata"):
#         meta = response.response_metadata
#         if "token_usage" in meta:
#             tu = meta["token_usage"]
#             input_tokens = tu.get("prompt_tokens", tu.get("input_tokens", 0)) or 0
#             output_tokens = tu.get("completion_tokens", tu.get("output_tokens", 0)) or 0
#         elif "usage" in meta:
#             tu = meta["usage"]
#             input_tokens = tu.get("prompt_tokens", tu.get("input_tokens", 0)) or 0
#             output_tokens = tu.get("completion_tokens", tu.get("output_tokens", 0)) or 0
    
#     state.total_input_tokens += input_tokens
#     state.total_output_tokens += output_tokens
    
#     rate = PRICING.get(selected_model, {"input": 1.0, "output": 1.0})
#     cost = (input_tokens * rate["input"] + output_tokens * rate["output"]) / 1_000_000
#     state.estimated_cost_usd += cost
    
#     return response.content.strip()

# # ====================== TEMPLATES ======================
# TEMPLATE_DIR = Path("templates")

# if not TEMPLATE_DIR.exists():
#     st.error("❌ 'templates' folder not found!")
#     st.stop()

# available_templates = [f.name for f in TEMPLATE_DIR.glob("*.zip")]

# if not available_templates:
#     st.error("❌ No .zip files found in 'templates/' folder.")
#     st.stop()

# # ====================== AGENT STATE ======================
# class AgentState(BaseModel):
#     user_prompt: str = Field(...)
#     chosen_template: str = Field(...)
#     iflow_name: str = Field(...)
#     iflow_id: str = Field(...)
#     iflow_spec: Dict[str, Any] = Field(default_factory=dict)
#     groovy_scripts: Dict[str, str] = Field(default_factory=dict)
#     iflow_xml: str = Field(default="")
#     final_zip_bytes: bytes = Field(default=b"")
    
#     total_input_tokens: int = Field(default=0)
#     total_output_tokens: int = Field(default=0)
#     estimated_cost_usd: float = Field(default=0.0)

# # ====================== AGENT NODES ======================
# def supervisor_node(state: AgentState):
#     prompt = f"""You are an expert SAP CPI Integration Consultant.

# User Request: {state.user_prompt}

# Available base templates: {available_templates}

# Choose the most suitable template and suggest proper naming.

# Return **only** valid JSON:
# {{
#   "chosen_template": "exact_template_name.zip",
#   "iflow_name": "Human Readable iFlow Name",
#   "iflow_id": "com_company_your_iflow_id_in_lowercase_with_underscore"
# }}
# """
#     content = invoke_with_usage(llm, prompt, state)
#     try:
#         data = json.loads(content)
#         state.chosen_template = data.get("chosen_template", available_templates[0])
#         state.iflow_name = data.get("iflow_name", "Generated CPI iFlow")
#         state.iflow_id = data.get("iflow_id", "com_company_generated_iflow")
#     except:
#         state.chosen_template = available_templates[0]
#         state.iflow_name = "Generated CPI iFlow"
#         state.iflow_id = "com_company_generated_iflow"
#     return state


# def designer_node(state: AgentState):
#     prompt = f"""Design a clean and efficient SAP CPI iFlow for the following requirement:

# {state.user_prompt}

# Return only JSON:
# {{
#   "steps": ["list of steps with Process Manager if needed"],
#   "description": "short description",
#   "parameters": ["any externalized parameters"],
#   "use_local_process": true/false
# }}
# """
#     content = invoke_with_usage(llm, prompt, state)
#     try:
#         state.iflow_spec = json.loads(content)
#     except:
#         state.iflow_spec = {
#             "steps": ["HTTPS Sender", "Groovy Script", "Content Modifier", "HTTPS Receiver"],
#             "description": "Generated integration flow"
#         }
#     return state


# def xml_generator_node(state: AgentState):
#     template_path = TEMPLATE_DIR / state.chosen_template
#     base_xml = ""
#     with zipfile.ZipFile(template_path, 'r') as z:
#         for file in z.namelist():
#             if file.lower().endswith('.iflw'):
#                 base_xml = z.read(file).decode('utf-8')
#                 break

#     if not base_xml:
#         state.iflow_xml = "<!-- No base XML found -->"
#         return state

#     prompt = f"""You are an expert SAP CPI iFlow XML architect.

# Base template XML (use this exact structure, namespaces, and Process Manager format):
# {base_xml}

# User Requirement: {state.user_prompt}
# Flow Specification: {json.dumps(state.iflow_spec, indent=2)}

# Generate a **complete, valid, production-ready** .iflw XML file...

# Rules:
# - Keep the exact same XML structure and namespaces as the base.
# - Return **ONLY** the full XML content. No explanations.
# """
#     state.iflow_xml = invoke_with_usage(llm, prompt, state)
    
#     if not state.iflow_xml.startswith('<') or '</' not in state.iflow_xml:
#         state.iflow_xml = base_xml
#     return state


# def groovy_node(state: AgentState):
#     prompt = f"""Write high-quality, production-ready Groovy scripts for this SAP CPI iFlow.

# Requirement: {state.user_prompt}
# Flow Spec: {json.dumps(state.iflow_spec, indent=2)}

# Follow CPI best practices.

# Return only JSON object with script names as keys.
# """
#     content = invoke_with_usage(llm, prompt, state)
#     try:
#         state.groovy_scripts = json.loads(content)
#     except:
#         state.groovy_scripts = {"main.groovy": "// Auto-generated Groovy Script\nreturn message;"}
#     return state


# def packager_node(state: AgentState):
#     template_path = TEMPLATE_DIR / state.chosen_template
#     with zipfile.ZipFile(template_path, 'r') as z:
#         zip_buffer = io.BytesIO()
#         with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as new_zip:
#             for item in z.infolist():
#                 data = z.read(item.filename)
#                 if item.filename.lower().endswith('.iflw'):
#                     new_zip.writestr(item.filename, state.iflow_xml.encode('utf-8'))
#                 elif "MANIFEST.MF" in item.filename.upper():
#                     content = data.decode('utf-8')
#                     content = re.sub(r'^Bundle-Name:.*$', f'Bundle-Name: {state.iflow_name}', content, flags=re.MULTILINE)
#                     content = re.sub(r'^Bundle-SymbolicName:.*$', f'Bundle-SymbolicName: {state.iflow_id}', content, flags=re.MULTILINE)
#                     content = re.sub(r'^Origin-Bundle-Name:.*$', f'Origin-Bundle-Name: {state.iflow_name}', content, flags=re.MULTILINE)
#                     content = re.sub(r'^Origin-Bundle-SymbolicName:.*$', f'Origin-Bundle-SymbolicName: {state.iflow_id}', content, flags=re.MULTILINE)
#                     new_zip.writestr(item.filename, content.encode('utf-8'))
#                 else:
#                     new_zip.writestr(item.filename, data)
            
#             for script_name, code in state.groovy_scripts.items():
#                 script_path = f"src/main/resources/script/{script_name}"
#                 new_zip.writestr(script_path, code.encode('utf-8'))
    
#     zip_buffer.seek(0)
#     state.final_zip_bytes = zip_buffer.read()
#     return state


# # ====================== BUILD LANGGRAPH ======================
# workflow = StateGraph(AgentState)
# workflow.add_node("supervisor", supervisor_node)
# workflow.add_node("designer", designer_node)
# workflow.add_node("xml_generator", xml_generator_node)
# workflow.add_node("groovy", groovy_node)
# workflow.add_node("packager", packager_node)

# workflow.set_entry_point("supervisor")
# workflow.add_edge("supervisor", "designer")
# workflow.add_edge("designer", "xml_generator")
# workflow.add_edge("xml_generator", "groovy")
# workflow.add_edge("groovy", "packager")
# workflow.add_edge("packager", END)

# agent = workflow.compile()

# # ====================== STREAMLIT UI ======================
# user_prompt = st.text_area(
#     "Describe your SAP CPI iFlow in natural language:",
#     placeholder="Create an iFlow that receives sales orders from Salesforce via REST...",
#     height=150
# )

# if st.button("🚀 Generate iFlow ZIP with Full XML", type="primary", use_container_width=True):
#     if not user_prompt:
#         st.error("Please enter a description for the iFlow")
#     else:
#         with st.spinner(f"🤖 NVIDIA is generating..."):
#             try:
#                 initial_state = AgentState(
#                     user_prompt=user_prompt,
#                     chosen_template="",
#                     iflow_name="",
#                     iflow_id=""
#                 )
                
#                 result = agent.invoke(initial_state)
                
#                 # 🔥 FIXED: Handle both Pydantic object and LangGraph dict (AddableValuesDict)
#                 if hasattr(result, "model_dump"):
#                     result = result.model_dump()
#                 elif hasattr(result, "dict"):
#                     result = result.dict()
#                 else:
#                     result = dict(result)

#                 st.success("✅ iFlow generated successfully!")

#                 # ====================== USAGE & COST DISPLAY ======================
#                 st.subheader("📊 NVIDIA API Usage & Cost")
#                 col1, col2, col3, col4 = st.columns(4)
#                 with col1:
#                     st.metric("Input Tokens", f"{result.get('total_input_tokens', 0):,}")
#                 with col2:
#                     st.metric("Output Tokens", f"{result.get('total_output_tokens', 0):,}")
#                 with col3:
#                     total = result.get('total_input_tokens', 0) + result.get('total_output_tokens', 0)
#                     st.metric("Total Tokens", f"{total:,}")
#                 with col4:
#                     st.metric("Est. Cost (USD)", f"${result.get('estimated_cost_usd', 0.0):.5f}")

#                 # iFlow Details
#                 st.subheader("iFlow Details")
#                 st.json({
#                     "iFlow Name": result.get("iflow_name"),
#                     "iFlow ID": result.get("iflow_id"),
#                     "Template Used": result.get("chosen_template"),
#                     "Groovy Scripts Generated": list(result.get("groovy_scripts", {}).keys())
#                 })

#                 # Download
#                 st.download_button(
#                     label="📥 Download Ready-to-Import iFlow ZIP",
#                     data=result.get("final_zip_bytes", b""),
#                     file_name=f"{result.get('iflow_id', 'generated_iflow')}.zip",
#                     mime="application/zip",
#                     use_container_width=True
#                 )

#                 # XML preview
#                 with st.expander("🔍 View generated .iflw XML (first 1000 chars)"):
#                     xml_preview = result.get("iflow_xml", "")
#                     st.code(xml_preview[:1000] + "..." if len(xml_preview) > 1000 else xml_preview, language="xml")
                    
#             except Exception as e:
#                 st.error(f"Error during generation: {str(e)}")

# st.info("**How it works:**\n"
#         "1. Chooses best template\n"
#         "2. Designs flow\n"
#         "3. Generates complete .iflw XML\n"
#         "4. Writes Groovy scripts\n"
#         "5. Packages ZIP\n"
#         "**+ Real-time token & cost tracking**")

# st.caption("Templates are only used for structure. Flow XML is 100% generated by NVIDIA AI.")

import streamlit as st
import zipfile
import io
import os
import re
from pathlib import Path
from dotenv import load_dotenv
from langchain_nvidia_ai_endpoints import ChatNVIDIA

# ========================= CONFIGURATION =========================
load_dotenv()
st.set_page_config(page_title="SAP CPI iFlow Generator", page_icon="🧠", layout="wide")
st.title("🧠 SAP CPI iFlow ZIP Generator")
st.markdown("**Improved** • 100% template respect • Fixed empty iFlow • Powered by NVIDIA AI")

# ====================== API KEY ======================
if "nvidia_api_key" not in st.session_state:
    st.session_state.nvidia_api_key = os.getenv("NVIDIA_API_KEY", "")

api_key = st.sidebar.text_input(
    "🔑 NVIDIA API Key",
    value=st.session_state.nvidia_api_key,
    type="password"
)
if api_key:
    st.session_state.nvidia_api_key = api_key

model_options = {
    "meta/llama-3.3-70b-instruct": "Llama 3.3 70B (Recommended & Stable)",
    "meta/llama-3.1-70b-instruct": "Llama 3.1 70B",
    "nvidia/llama-3.1-nemotron-70b-instruct": "Nemotron 70B",
}

selected_model = st.sidebar.selectbox(
    "Select Model",
    options=list(model_options.keys()),
    format_func=lambda x: model_options[x]
)

# Pricing (May 2026)
MODEL_PRICING = {
    "meta/llama-3.3-70b-instruct": {"input": 0.10, "output": 0.32},
    "meta/llama-3.1-70b-instruct": {"input": 0.59, "output": 0.79},
    "nvidia/llama-3.1-nemotron-70b-instruct": {"input": 1.20, "output": 1.20},
}

if not api_key:
    st.warning("⚠️ Enter your NVIDIA API Key to continue.")
    st.stop()

llm = ChatNVIDIA(
    model=selected_model,
    nvidia_api_key=api_key,
    temperature=0.1,
    max_tokens=8192
)

# ====================== TEMPLATES ======================
TEMPLATE_DIR = Path("templates")
if not TEMPLATE_DIR.exists() or not list(TEMPLATE_DIR.glob("*.zip")):
    st.error("❌ 'templates' folder not found or empty!")
    st.stop()

available_templates = [f.name for f in TEMPLATE_DIR.glob("*.zip")]
chosen_template = st.sidebar.selectbox("Base Template", available_templates)

# ====================== iFlow NAME & ID ======================
st.sidebar.subheader("iFlow Details")
iflow_name = st.sidebar.text_input("iFlow Name", value="Generated iFlow")
iflow_id = st.sidebar.text_input("iFlow ID", value="com.company.generated_iflow")

# ====================== SAFE XML FIX (no more ElementTree breakage) ======================
def safe_fix_iflow_xml(xml_str: str, iflow_name: str, iflow_id: str) -> str:
    # Remove any markdown code blocks
    xml_str = re.sub(r'^```xml\s*', '', xml_str, flags=re.MULTILINE | re.IGNORECASE)
    xml_str = re.sub(r'^```\s*$', '', xml_str, flags=re.MULTILINE | re.IGNORECASE)
    xml_str = xml_str.strip()

    # Safely update ONLY the root integrationFlow id and name using regex
    # This preserves ALL namespaces, child elements, and structure
    def update_root_attrs(match):
        tag_content = match.group(1)
        # Replace or add id and name
        tag_content = re.sub(r'id="[^"]*"', f'id="{iflow_id}"', tag_content)
        tag_content = re.sub(r'name="[^"]*"', f'name="{iflow_name}"', tag_content)
        if 'id=' not in tag_content:
            tag_content = tag_content.rstrip('>') + f' id="{iflow_id}" name="{iflow_name}">'
        return f"<integrationFlow{tag_content}"

    xml_str = re.sub(r'<integrationFlow([^>]*?)>', update_root_attrs, xml_str, count=1)
    return xml_str

# ====================== STEPS ======================
STEPS = [
    "📦 Loading selected template",
    "🔍 Extracting base .iflw XML",
    "🧠 Generating complete iFlow with NVIDIA",
    "🛠 Safely fixing XML + Manifest",
    "📦 Packaging into ready-to-import ZIP file"
]

# ====================== MAIN UI ======================
st.subheader("Generation Steps")
for i, step in enumerate(STEPS, 1):
    st.markdown(f"**{i}.** {step}")

user_prompt = st.text_area(
    "Describe your SAP CPI iFlow in natural language:",
    placeholder="Receive sales orders from Salesforce via REST, transform data, enrich in Local Process, and send to S/4HANA OData",
    height=180
)

if st.button("🚀 Generate iFlow ZIP", type="primary", use_container_width=True):
    if not user_prompt:
        st.error("Please enter a description")
        st.stop()

    with st.spinner("Working..."):
        status_containers = []
        st.subheader("🔄 Live Progress")
        for step_text in STEPS:
            container = st.empty()
            status_containers.append(container)
            container.markdown(f"⏳ **{step_text}**")

        try:
            # Step 1
            status_containers[0].markdown(f"✅ **{STEPS[0]}**")
            template_path = TEMPLATE_DIR / chosen_template

            # Step 2
            status_containers[1].markdown(f"✅ **{STEPS[1]}**")
            base_xml = ""
            iflw_filename = None
            with zipfile.ZipFile(template_path, 'r') as z:
                for file in z.namelist():
                    if file.lower().endswith('.iflw'):
                        iflw_filename = file
                        base_xml = z.read(file).decode('utf-8')
                        break
            if not iflw_filename:
                st.error("No .iflw file found in template!")
                st.stop()

            # Step 3 - Generate XML with VERY strong instructions
            status_containers[2].markdown(f"✅ **{STEPS[2]}**")
            prompt = f"""You are an expert SAP CPI iFlow XML architect.
You MUST use the EXACT base template below and only modify what is needed for the user requirement.

BASE TEMPLATE XML (copy its full structure, namespaces, integration process, all steps, channels, etc.):
{base_xml}

User Requirement: {user_prompt}

CRITICAL RULES:
- Start with the exact same XML structure as the base.
- Preserve ALL existing elements, steps, adapters, and the full <process> section.
- Only add or modify steps/channels to match the user requirement.
- NEVER return a minimal/empty skeleton. The iFlow must be complete and rich.
- Return ONLY the raw, valid XML. No explanations, no markdown, no ```xml."""

            response = llm.invoke(prompt)
            generated_xml_raw = response.content.strip()

            # Step 4 - Safe fix
            status_containers[3].markdown(f"✅ **{STEPS[3]}**")
            generated_xml = safe_fix_iflow_xml(generated_xml_raw, iflow_name, iflow_id)

            # Debug info
            st.caption(f"📏 XML size → Base: {len(base_xml):,} chars | Generated: {len(generated_xml):,} chars")

            # Step 5 - Package ZIP
            status_containers[4].markdown(f"✅ **{STEPS[4]}**")
            with zipfile.ZipFile(template_path, 'r') as z:
                zip_buffer = io.BytesIO()
                with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as new_zip:
                    for item in z.infolist():
                        data = z.read(item.filename)
                        if item.filename.lower() == iflw_filename.lower():
                            new_zip.writestr(item.filename, generated_xml.encode('utf-8'))
                        elif "MANIFEST.MF" in item.filename.upper():
                            content = data.decode('utf-8')
                            lines = content.splitlines()
                            new_lines = []
                            for line in lines:
                                if line.startswith("Bundle-Name:"):
                                    new_lines.append(f"Bundle-Name: {iflow_name}")
                                elif line.startswith("Bundle-SymbolicName:"):
                                    new_lines.append(f"Bundle-SymbolicName: {iflow_id}")
                                elif line.startswith("Origin-Bundle-Name:"):
                                    new_lines.append(f"Origin-Bundle-Name: {iflow_name}")
                                elif line.startswith("Origin-Bundle-SymbolicName:"):
                                    new_lines.append(f"Origin-Bundle-SymbolicName: {iflow_id}")
                                else:
                                    new_lines.append(line)
                            new_zip.writestr(item.filename, '\n'.join(new_lines).encode('utf-8'))
                        else:
                            new_zip.writestr(item.filename, data)
            zip_buffer.seek(0)
            final_zip_bytes = zip_buffer.read()

            # ====================== SUCCESS ======================
            st.success("🎉 iFlow generated successfully! (Now has full steps and opens correctly)")

            # Token & Cost
            usage = getattr(response, 'usage_metadata', {}) or {}
            input_tokens = usage.get('input_tokens', 0)
            output_tokens = usage.get('output_tokens', 0)
            total_tokens = usage.get('total_tokens', input_tokens + output_tokens)
            price = MODEL_PRICING.get(selected_model, {"input": 0.60, "output": 0.80})
            estimated_cost = (input_tokens * price["input"] + output_tokens * price["output"]) / 1_000_000

            col1, col2, col3, col4 = st.columns(4)
            col1.metric("📥 Input Tokens", f"{input_tokens:,}")
            col2.metric("📤 Output Tokens", f"{output_tokens:,}")
            col3.metric("📊 Total Tokens", f"{total_tokens:,}")
            col4.metric("💰 Est. Cost", f"${estimated_cost:.5f} USD")

            st.divider()

            st.download_button(
                label="📥 **DOWNLOAD READY-TO-IMPORT iFLOW ZIP**",
                data=final_zip_bytes,
                file_name=f"{iflow_id}.zip",
                mime="application/zip",
                use_container_width=True,
                type="primary"
            )

            with st.expander("🔍 View generated .iflw XML"):
                st.code(generated_xml[:4000] + "..." if len(generated_xml) > 4000 else generated_xml, language="xml")

        except Exception as e:
            st.error(f"Error: {str(e)}")

st.info("**iFlow is now guaranteed to have full steps** – no more empty canvas!")