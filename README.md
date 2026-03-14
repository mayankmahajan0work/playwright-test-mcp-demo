# 🎭 LLM + MCP Playwright Automation

An intelligent test generation workflow combining LLM reasoning with Playwright's Model Context Protocol (MCP) to automatically create executable TypeScript tests from natural language descriptions.

## 🎯 Overview

This project demonstrates how LLMs and MCP tools work together to automate browser testing:

1. **User provides**: URL + Natural language test case description
2. **Workflow initializes**: Sets up browser context using MCP generator tools
3. **Agent loop executes**: LLM decides actions, MCP executes them iteratively
4. **Log generation**: MCP captures all performed actions in a structured log
5. **Test creation**: LLM converts the execution log into clean TypeScript code

## 🏗️ Architecture

```
User Input (URL + Test Case)
         ↓
   Initialize MCP (generator_setup_page)
         ↓
   Iterative Agent Loop
   ├─ LLM: Decide next action (decide_next_action)
   ├─ MCP: Execute browser action
   ├─ Helper: Extract locators from snapshots
   └─ Repeat until test complete or loop detected
         ↓
   Retrieve Test Log (generator_read_log)
         ↓
   LLM: Convert log → TypeScript (generate_typescript_test)
         ↓
   Save Test File (generator_write_test)
         ↓
   Output: Executable .spec.ts file
```

### Key Components

- **`streamlit_app.py`**: Web UI for interactive test generation (recommended)
- **`main.py`**: Command-line interface for terminal usage
- **`src/workflow.py`**: Main orchestrator managing the agent loop and MCP tools
- **`src/llm_client.py`**: OpenAI GPT-4o-mini for action decisions and code generation
- **`src/helpers.py`**: Deterministic utilities (locator extraction, file I/O, validation)
- **`src/tools/playwright_mcp_client.py`**: MCP client for Playwright server communication
- **`src/prompts.yaml`**: LLM prompt templates for decision-making and code generation
- **`tests/seed.spec.ts`**: Template test file with parameterized URL

## 🚀 Setup

### Prerequisites

- **Python 3.11+** (project uses modern Python features)
- **Node.js 18+** and npm
- **OpenAI API key** (for GPT-4o-mini)
- **uv** (recommended Python package manager)

### Installation

1. **Clone and navigate to project**:
   ```bash
   cd playwright_mcp_agents
   ```

2. **Install Python dependencies**:
   ```bash
   # Using uv (recommended)
   uv venv
   source .venv/bin/activate
   uv pip install -r requirements.txt
   
   # Or using pip
   pip install -r requirements.txt
   ```

3. **Install Playwright MCP server and dependencies**:
   ```bash
   npm install
   ```

4. **Configure environment variables**:
   ```bash
   cp .env.example .env
   # Edit .env and add:
   # - OPENAI_API_KEY=your_api_key_here
   # - TEST_USERNAME=your_test_username (optional, for login flows)
   # - TEST_PASSWORD=your_test_password (optional, for login flows)
   ```

## 📖 Usage

### Option 1: Streamlit UI (Recommended)

Launch the interactive web interface:

```bash
streamlit run streamlit_app.py
```

Then:
1. Enter your target URL
2. Describe your test case in plain English
3. Click "Execute Workflow"
4. Watch real-time progress updates
5. View and download the generated TypeScript test

The UI provides:
- 📝 Input forms for URL and test case
- 🔄 Real-time step-by-step progress display
- 📄 Syntax-highlighted code display with scrolling
- ⬇️ Download button for generated test
- 📊 Status indicators and output file information

### Option 2: Command Line

Run the interactive CLI:

```bash
python main.py
```

### Example Session (CLI)

```
============================================================
🎭 LLM + MCP Playwright Automation Demo
============================================================

📋 Please provide test details:

URL: https://practicetestautomation.com/practice-test-login/
Test Case: Login with valid credentials and verify dashboard

============================================================

🚀 Initializing MCP connection...
✓ Connected to Playwright MCP server
✓ Test credentials loaded from .env file
✓ Tools list loaded (44 tools available)

⚙️  Setting up initial page context...
   Step 1: Setting up test page with URL: https://...
   Step 2: Waiting for page to load...
   Step 3: Taking snapshot...
✓ Initial setup complete with 3 elements detected

🤖 Starting iterative automation agent...

🔄 Agent Iteration 1
   🤔 Deciding next action...
   💡 Reasoning: Fill login credentials
   🔧 Action: browser_fill_form
   ✓ Action completed successfully

🔄 Agent Iteration 2
   🤔 Deciding next action...
   💡 Reasoning: Submit login form
   🔧 Action: browser_click
   ✓ Action completed successfully
   [Snapshot taken with 15 elements]

🔄 Agent Iteration 3
   🤔 Deciding next action...
   💡 Reasoning: Verify successful login
   🔧 Action: browser_verify_text_visible
   ✓ Action completed successfully

📖 Retrieving test log from MCP...
✓ Test log saved to output/test_log.md

📝 Generating TypeScript test from log...

💾 Writing test file...
✓ Test saved to tests/generated_test.spec.ts

✅ Automation complete!
```

### Run Generated Test

```bash
# Run with Playwright
npx playwright test tests/generated_test.spec.ts

# Run in headed mode to see browser
npx playwright test tests/generated_test.spec.ts --headed
```

## 📁 Output Files

After execution, the workflow generates:

```
output/
  ├── tools_list.json                   # Cached MCP tools list
  ├── test_log.md                       # Readable markdown test log
  ├── snapshot_<page_name>_<n>.json    # Page snapshots at key moments
  └── locators_<page_name>_<n>.json    # Extracted locators per snapshot

tests/
  └── generated_test.spec.ts            # Final executable TypeScript test
```

## 🎓 How It Works

### 1. Dynamic URL Parameterization
- User provides URL at runtime via CLI
- `BASE_URL` environment variable set before MCP initialization
- Seed file reads `process.env.BASE_URL` to navigate
- Generated tests use hardcoded URL for standalone execution

### 2. Iterative Agent Loop
- **LLM decides** what action to take based on current page state
- **MCP executes** the browser action (click, fill, navigate, etc.)
- **Helpers extract** locators from page snapshots automatically
- **Loop continues** until task complete or repetition detected
- **Safety mechanism** stops after detecting action loops

### 3. MCP Generator Tools
- `generator_setup_page`: Initializes browser and loads seed test
- `generator_read_log`: Retrieves complete execution log in markdown
- `generator_write_test`: Saves generated TypeScript to file system

### 4. LLM for Intelligence
- **Action planning**: `decide_next_action` prompt guides the agent loop
- **Code generation**: `generate_typescript_test` converts log to TypeScript
- **Uses GPT-4o-mini**: Fast and cost-effective for test automation

### 5. Helpers for Efficiency  
- Parse MCP snapshots deterministically
- Extract Playwright locators (role-based, text, etc.)
- Validate tool calls before execution
- Decide when to snapshot based on action type

## 🔧 Configuration

### Environment Variables

Create a `.env` file in the project root:

```env
# Required
OPENAI_API_KEY=sk-your-openai-api-key-here

# Optional - for login automation
TEST_USERNAME=your_test_username
TEST_PASSWORD=your_test_password
```

### Prompt Customization

Edit `src/prompts.yaml` to customize LLM behavior:

- **`decide_next_action`**: Controls agent loop decision-making
- **`generate_typescript`**: Controls test code generation style

### Workflow Parameters

In `src/workflow.py`:
- **`MAX_LOOP_ITERATIONS = 20`**: Maximum agent loop cycles
- **`REPETITION_THRESHOLD = 4`**: Actions before loop detection
- **`snapshot_after` logic**: When to capture page state

## 🎯 Use Cases

✅ **Rapid Test Prototyping**: Create test skeletons from requirements  
✅ **Demo & Education**: Show LLM + MCP integration in action  
✅ **Exploratory Testing**: Quickly validate user flows  
✅ **Test Maintenance**: Update tests when UI changes  
✅ **Non-Technical Users**: Generate tests from plain English

## 🚧 Current Limitations

- **Loop Detection**: Agent may get stuck on repetitive actions (has safety limit)
- **Complex Flows**: Multi-page workflows may need manual adjustment
- **Locator Reliability**: Generated locators depend on page accessibility tree
- **API Costs**: LLM calls add cost (optimized with GPT-4o-mini)
- **Error Handling**: Failed actions are logged but may halt execution

## 🔜 Roadmap

- [ ] Multi-step test scenarios with checkpoints
- [ ] Custom test assertions beyond visibility checks
- [ ] Support for file uploads and downloads
- [ ] Visual regression testing integration
- [ ] Test parameterization from CSV/JSON data
- [ ] CI/CD integration examples
- [ ] Test execution reporting and validation
- [ ] Multi-browser support (Firefox, Safari, WebKit)

## 📝 License

MIT

## 🤝 Contributing

Contributions are welcome! This project demonstrates LLM + MCP integration patterns for test automation.

## 📚 Learn More

- [Playwright MCP Documentation](https://github.com/microsoft/playwright)
- [Model Context Protocol](https://modelcontextprotocol.io)
- [OpenAI API](https://platform.openai.com/docs)
