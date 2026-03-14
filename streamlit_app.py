"""Streamlit UI for LLM + MCP Playwright Automation."""

import streamlit as st
from pathlib import Path
import time
from src.workflow import AutomationWorkflow

# Page config
st.set_page_config(
    page_title="AI Test Agent",
    page_icon="🤖",
    layout="wide"
)

# Title and description
st.title("🤖 AI-Powered Test Generation Agent")
st.markdown("""
**Watch an AI agent autonomously explore and test web applications!** 
Enter a URL and describe your test case, then observe as the intelligent agent navigates, 
interacts, and generates production-ready Playwright test code.
""")
st.caption("Powered by GPT-4o-mini + Playwright MCP Tools")

# Session state initialization
if 'running' not in st.session_state:
    st.session_state['running'] = False
if 'status_messages' not in st.session_state:
    st.session_state['status_messages'] = []

# Create two columns for inputs
col1, col2 = st.columns([1, 1])

with col1:
    url = st.text_input(
        "Target URL",
        placeholder="https://example.com",
        help="The website URL you want to test",
        disabled=st.session_state['running']
    )

with col2:
    pass  # Empty column for spacing

# Test case input
test_case = st.text_area(
    "Test Case Description",
    placeholder="Example: Login with valid credentials and verify dashboard appears",
    height=150,
    help="Describe what you want the test to do in plain English",
    disabled=st.session_state['running']
)

# Create placeholders for status updates
status_container = st.container()

# Execute button
if st.button("🤖 Launch AI Agent", type="primary", use_container_width=True, disabled=st.session_state['running']):
    if not url:
        st.error("⚠️ Please enter a URL")
    elif not test_case:
        st.error("⚠️ Please enter a test case description")
    else:
        # Clear previous outputs
        if 'output_code' in st.session_state:
            del st.session_state['output_code']
        
        # Track current phase for grouping using a dictionary to avoid nonlocal issues
        state = {
            'current_expander': None,
            'current_phase': None,
            'iteration_messages': []
        }
        
        # Create status container for progressive display
        with st.status("🔄 Executing workflow...", expanded=True) as status_box:
            
            def status_callback(message: str, msg_status: str):
                """Callback to progressively display messages with organized grouping."""
                
                # Detect phase changes
                if "🚀 Initializing" in message or "📋 Loading tools" in message or "⚙️ Setting up" in message:
                    # Initialization phase
                    if state['current_phase'] != "init":
                        state['current_phase'] = "init"
                        state['current_expander'] = st.expander("🔧 **Initialization Phase**", expanded=False)
                    if state['current_expander']:
                        with state['current_expander']:
                            st.write(f"⏳ {message}")
                        
                elif "🤖 Starting iterative" in message:
                    state['current_phase'] = "agent"
                    st.divider()
                    st.markdown("### 🤖 Agent Execution Phase")
                    st.caption("AI agent autonomously exploring and testing the application...")
                    
                elif "Agent Iteration" in message:
                    # New iteration - show previous iteration summary if exists
                    if state['iteration_messages']:
                        # Create expander for previous iteration
                        iter_num = state['iteration_messages'][0].split("Iteration")[1].strip()
                        reasoning = next((m for m in state['iteration_messages'] if "Reasoning:" in m), "")
                        action = next((m for m in state['iteration_messages'] if "Action:" in m), "")
                        
                        # Extract clean reasoning and action
                        reasoning_text = reasoning.split("Reasoning:")[-1].strip() if reasoning else ""
                        action_text = action.split("Action:")[-1].strip() if action else ""
                        
                        # Create a concise summary for the expander title
                        summary = f"{action_text}" if action_text else "Exploring"
                        
                        with st.expander(f"🔄 **Iteration {iter_num}**: {summary}", expanded=False):
                            for msg in state['iteration_messages'][1:]:  # Skip the iteration header
                                if "Reasoning:" in msg:
                                    reasoning_clean = msg.split("Reasoning:")[-1].strip()
                                    st.info(f"💭 **Agent Reasoning**: {reasoning_clean}")
                                elif "Action:" in msg:
                                    action_clean = msg.split("Action:")[-1].strip()
                                    st.write(f"🎬 **Action Taken**: `{action_clean}`")
                                elif "✓" in msg:
                                    st.success(msg)
                                elif "↻" in msg:
                                    st.caption(msg)
                                else:
                                    st.write(msg)
                        
                        state['iteration_messages'] = []
                    
                    # Start tracking new iteration (don't show the header separately)
                    state['iteration_messages'].append(message)
                    
                elif "📖 Retrieving test log" in message or "📝 Generating TypeScript" in message or "💾 Writing test" in message:
                    # Final generation phase
                    if state['current_phase'] != "generate":
                        # Close last iteration if exists
                        if state['iteration_messages']:
                            iter_num = state['iteration_messages'][0].split("Iteration")[1].strip()
                            reasoning = next((m for m in state['iteration_messages'] if "Reasoning:" in m), "")
                            action = next((m for m in state['iteration_messages'] if "Action:" in m), "")
                            
                            reasoning_text = reasoning.split("Reasoning:")[-1].strip() if reasoning else ""
                            action_text = action.split("Action:")[-1].strip() if action else ""
                            summary = f"{action_text}" if action_text else "Exploring"
                            
                            with st.expander(f"🔄 **Iteration {iter_num}**: {summary}", expanded=False):
                                for msg in state['iteration_messages'][1:]:
                                    if "Reasoning:" in msg:
                                        reasoning_clean = msg.split("Reasoning:")[-1].strip()
                                        st.info(f"💭 **Agent Reasoning**: {reasoning_clean}")
                                    elif "Action:" in msg:
                                        action_clean = msg.split("Action:")[-1].strip()
                                        st.write(f"🎬 **Action Taken**: `{action_clean}`")
                                    elif "✓" in msg:
                                        st.success(msg)
                                    elif "↻" in msg:
                                        st.caption(msg)
                                    else:
                                        st.write(msg)
                            
                            state['iteration_messages'] = []
                        
                        st.divider()
                        st.markdown("### 📝 Code Generation Phase")
                        st.caption("Converting agent's exploration into executable test code...")
                        state['current_phase'] = "generate"
                        state['current_expander'] = st.expander("📄 **Generation Details**", expanded=False)
                    
                    if state['current_expander']:
                        with state['current_expander']:
                            if "✓" in message:
                                st.success(message)
                            else:
                                st.write(f"⏳ {message}")
                            
                elif "✅ Test automation complete" in message:
                    # Agent phase complete marker
                    pass  # Will be shown when generation starts
                    
                elif state['current_phase'] == "agent":
                    # Collect iteration details (only if not matched above)
                    state['iteration_messages'].append(message)
                    
                elif state['current_phase'] == "init":
                    # We're in init phase - put all messages in the init expander
                    if state['current_expander']:
                        with state['current_expander']:
                            if '✓' in message or msg_status == "success":
                                st.success(message)
                            elif '❌' in message or 'Error' in message or msg_status == "error":
                                st.error(message)
                            else:
                                st.write(message)
                
                elif state['current_phase'] == "generate":
                    # We're in generate phase - put all messages in the generate expander
                    if state['current_expander']:
                        with state['current_expander']:
                            if '✓' in message or msg_status == "success":
                                st.success(message)
                            elif '❌' in message or 'Error' in message or msg_status == "error":
                                st.error(message)
                            else:
                                st.write(message)
                    
                else:
                    # Default display
                    if '✓' in message or msg_status == "success":
                        st.success(message)
                    elif '❌' in message or 'Error' in message or msg_status == "error":
                        st.error(message)
                    else:
                        st.write(message)
            
            try:
                # Create workflow with callback
                workflow = AutomationWorkflow(status_callback=status_callback)
                
                # Run workflow
                success = workflow.run(url, test_case)
                
                if success:
                    status_box.update(label="✅ Agent workflow completed successfully!", state="complete", expanded=True)
                    
                    st.divider()
                    st.balloons()
                    st.success("### 🎉 AI Agent Successfully Generated Test Code!")
                    
                    # Read the generated test file
                    test_file = Path("tests/generated_test.spec.ts")
                    if test_file.exists():
                        st.session_state['output_code'] = test_file.read_text()
                    else:
                        st.error("Test file was not generated")
                else:
                    status_box.update(label="❌ Workflow failed", state="error", expanded=True)
                    
            except Exception as e:
                status_box.update(label=f"❌ Error occurred", state="error", expanded=True)
                st.error(f"Error: {str(e)}")
                import traceback
                with st.expander("Error Details"):
                    st.code(traceback.format_exc())

# Display generated code if available
if 'output_code' in st.session_state:
    st.divider()
    st.markdown("### 🎯 Generated Playwright Test")
    st.caption("AI-generated test code ready to run")
    
    # Display code with syntax highlighting and scrolling
    with st.expander("📄 **View Full Test Code**", expanded=True):
        st.code(st.session_state['output_code'], language="typescript", line_numbers=True)
    
    # Action buttons in columns
    col1, col2 = st.columns(2)
    with col1:
        st.download_button(
            label="⬇️ Download Test Script",
            data=st.session_state['output_code'],
            file_name="generated_test.spec.ts",
            mime="text/typescript",
            use_container_width=True
        )
    with col2:
        if st.button("🚀 Run Test (CLI)", use_container_width=True):
            st.code("npx playwright test tests/generated_test.spec.ts", language="bash")
    
    # # Display output files info
    # st.divider()
    # st.markdown("### 📁 Generated Artifacts")
    
    # col1, col2 = st.columns(2)
    
    # with col1:
    #     st.info("**📦 Output Files Created:**")
    #     st.markdown("""
    #     - ✅ `tests/generated_test.spec.ts` - Executable test
    #     - 📋 `output/test_log.md` - Agent execution log
    #     - 📸 `output/snapshot_*.json` - Page snapshots
    #     - 🎯 `output/locators_*.json` - UI element locators
    #     """)
    
    # with col2:
    #     st.success("**🚀 Ready to Execute:**")
    #     st.markdown("""
    #     1. ✏️ Review the generated test code
    #     2. ▶️ Run with Playwright CLI
    #     3. 🔧 Customize for your needs
    #     4. 🔁 Iterate and refine
    #     """)

# # Sidebar with info
# with st.sidebar:
#     st.header("🤖 AI Test Generator")
#     st.markdown("""
#     This tool uses:
#     - **GPT-4o-mini** for intelligent test planning
#     - **Playwright MCP** for browser automation
#     - **Agent Loop** for iterative execution
    
#     The workflow will:
#     1. Initialize browser context
#     2. Execute actions iteratively
#     3. Capture execution log
#     4. Generate TypeScript code
#     """)
    
#     st.divider()
    
#     st.header("⚙️ Status")
    
#     # Check for required files
#     env_file = Path(".env")
#     if env_file.exists():
#         st.success("✓ .env file found")
#     else:
#         st.error("✗ .env file missing")
#         st.caption("Create .env with OPENAI_API_KEY")
    
#     # Check for output directory
#     output_dir = Path("output")
#     if output_dir.exists():
#         st.success(f"✓ Output directory ready")
#         # Count files
#         file_count = len(list(output_dir.glob("*")))
#         st.caption(f"{file_count} output files")
#     else:
#         st.info("Output directory will be created")
    
#     st.divider()
    
#     st.header("📖 Examples")
    
#     with st.expander("Login Flow"):
#         st.code("""URL: https://practicetestautomation.com/practice-test-login/
# Test Case: Login with valid credentials and verify successful login""")
    
#     with st.expander("Form Submission"):
#         st.code("""URL: https://example.com/contact
# Test Case: Fill contact form and submit""")
    
#     with st.expander("Navigation"):
#         st.code("""URL: https://example.com
# Test Case: Navigate to pricing page and verify plans are displayed""")
