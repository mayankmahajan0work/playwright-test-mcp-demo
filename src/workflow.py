"""Main workflow orchestrator for LLM + MCP automation."""

import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional

from dotenv import load_dotenv
from src.tools.playwright_mcp_client import MCPSession
from src.llm_client import LLMClient
from src.helpers import (
    save_json,
    extract_locators_from_snapshot,
    validate_tool_call,
    should_snapshot_after_action,
    OUTPUT_DIR
)


class AutomationWorkflow:
    """Orchestrates the complete automation workflow from URL + test case to TypeScript code."""
    
    def __init__(self, status_callback=None):
        """Initialize workflow components.
        
        Args:
            status_callback: Optional callback function(message, status) for UI updates
                           status can be: 'running', 'success', 'error', 'info'
        """
        load_dotenv()  # Load environment variables from .env
        self.mcp_session: Optional[MCPSession] = None
        self.llm_client = LLMClient()
        self.tools_list: List[Dict] = []
        self.execution_steps: List[Dict] = []
        self.all_locators: Dict[int, List[Dict]] = {}  # step_number -> locators
        self.snapshot_counter = 0  # Track snapshots for unique naming
        self.status_callback = status_callback
        
        # Load test credentials from environment (optional)
        self.test_username = os.getenv("TEST_USERNAME")
        self.test_password = os.getenv("TEST_PASSWORD")
    
    def _log(self, message: str, status: str = "info"):
        """Log message to console and callback if available.
        
        Args:
            message: Message to log
            status: Status type ('running', 'success', 'error', 'info')
        """
        print(message)
        if self.status_callback:
            self.status_callback(message, status)
    
    def run(self, url: str, test_case: str) -> bool:
        """Execute the complete automation workflow using generator_read_log and generator_write_test."""
        try:
            # Set BASE_URL environment variable before MCP initialization
            os.environ['BASE_URL'] = url
            
            # Step 1: Initialize MCP and get tools
            self._log("🚀 Initializing MCP connection...", "running")
            self._initialize_mcp()
            #self._log("✓ Connected to Playwright MCP server", "success")

            # Show credentials status
            # if self.test_username and self.test_password:
            #     self._log("✓ Test credentials loaded from .env file", "success")
            # elif self.test_username or self.test_password:
            #     self._log("⚠️  Partial credentials loaded (both username and password recommended)", "info")

            # Step 2: Get or load tools list
            self._log("📋 Loading tools list...", "running")
            self._load_or_fetch_tools()
            self._log(f"✓ Tools list loaded ({len(self.tools_list)} tools available)", "success")

            # Step 3: Setup initial context (generator_setup_page, navigate, wait, snapshot)
            self._log("\n⚙️  Setting up initial page context...", "running")
            current_locators = self._setup_initial_context(url, test_case)

            if current_locators is None:
                raise RuntimeError("Failed to setup initial page context")

            if current_locators:
                self._log(f"✓ Initial setup complete with {len(current_locators)} elements detected", "success")
            else:
                self._log("✓ Initial setup complete (no interactive elements detected yet)", "success")

            # Step 4: Run iterative agent loop
            self._log("\n🤖 Starting iterative automation agent...", "running")
            self._run_agent_loop(test_case, current_locators)

            # Step 5: Retrieve the performed test log using generator_read_log
            self._log("\n📖 Retrieving test log from MCP...", "running")
            test_log_result = self.mcp_session.call_tool("generator_read_log")
            if not test_log_result:
                raise RuntimeError("Failed to retrieve test log from MCP")
            
            # Extract log content from MCP result
            log_content = ""
            if isinstance(test_log_result, dict) and "content" in test_log_result:
                for item in test_log_result["content"]:
                    if isinstance(item, dict) and item.get("type") == "text":
                        log_content += item.get("text", "")
            else:
                log_content = str(test_log_result)
            
            # Save the clean log content to output folder
            log_path = OUTPUT_DIR / "test_log.md"
            log_path.write_text(log_content, encoding='utf-8')
            self._log(f"✓ Test log saved to {log_path}", "success")
            
            # Step 6: Generate TypeScript test code from log
            self._log("\n📝 Generating TypeScript test from log...", "running")
            typescript_code = self.llm_client.generate_typescript_test(
                url, test_case, log_content
            )
            
            # Step 7: Write test file using MCP tool
            self._log("\n💾 Writing test file...", "running")
            self.mcp_session.call_tool(
                "generator_write_test",
                {"fileName": "tests/generated_test.spec.ts", "code": typescript_code}
            )
            self._log("✓ Test saved to tests/generated_test.spec.ts", "success")

            # Display cost summary
            self._display_cost_summary()

            print("\n✅ Automation complete!")
            print("\n" + "=" * 60)
            print("📂 Generated files:")
            print("   - output/snapshots/snapshot_<page_name>.json (page snapshots)")
            print("   - output/locators/locators_<page_name>.json (extracted locators)")
            print("   - tests/generated_test.spec.ts (final test)")
            print("=" * 60)
            return True

        except Exception as e:
            print(f"\n❌ Error: {e}", file=sys.stderr)
            import traceback
            traceback.print_exc()
            return False

        finally:
            if self.mcp_session:
                self.mcp_session.close()
    
    def _setup_initial_context(self, url: str, test_case: str) -> List[Dict]:
        """Setup initial page context with generator_setup_page, navigate, wait, and snapshot.
        
        Args:
            url: Target URL
            test_case: Test case description
            
        Returns:
            List of locators extracted from initial snapshot
        """
        step_counter = 1
        
        # Step 1: generator_setup_page
        self._log(f"   Step {step_counter}: Setting up test page with URL: {url}...", "running")
        success, result, error = self._execute_single_tool(
            "generator_setup_page",
            {
                "plan": test_case,
                "project": "chromium",
                "seedFile": "tests/seed.spec.ts"
            },
            step_counter
        )
        
        if not success:
            raise RuntimeError(f"Failed to setup page: {error}")
        
        step_counter += 1
        
        # Step 2: browser_wait_for (let page settle)
        self._log(f"   Step {step_counter}: Waiting for page to load...", "running")
        success, result, error = self._execute_single_tool(
            "browser_wait_for",
            {
                "intent": "Wait for page to settle",
                "time": 3
            },
            step_counter
        )
        
        step_counter += 1
        
        # Step 3: browser_snapshot
        self._log(f"   Step {step_counter}: Taking snapshot...", "running")
        success, result, error = self._execute_single_tool(
            "browser_snapshot",
            {},
            step_counter
        )
        
        if not success or not result:
            raise RuntimeError(f"Failed to take snapshot: {error}")
        
        # Save snapshot and extract locators
        self.snapshot_counter += 1
        page_name = self._extract_page_name_from_snapshot(result)
        snapshot_path = save_json(result, f"snapshot_{page_name}_{self.snapshot_counter}.json")
        locators = extract_locators_from_snapshot(result)
        
        # Initialize to empty list if None
        if locators is None:
            locators = []
        
        if locators:
            locators_path = save_json(locators, f"locators_{page_name}_{self.snapshot_counter}.json")
            self.all_locators[step_counter] = locators
        
        return locators
    
    def _run_agent_loop(self, test_case: str, initial_locators: List[Dict]):
        """Run iterative agent loop: decide action → execute → maybe snapshot.
        
        Args:
            test_case: Test case description
            initial_locators: Locators from initial snapshot
        """
        current_locators = initial_locators
        max_iterations = 20  # Safety limit
        iteration = 0
        
        while iteration < max_iterations:
            iteration += 1
            self._log(f"\n🔄 Agent Iteration {iteration}", "info")
            
            # LLM decides next action based on current state
            self._log("   🤔 Deciding next action...", "running")
            decision = self.llm_client.decide_next_action(
                test_case=test_case,
                current_locators=current_locators,
                actions_history=self.execution_steps,
                tools_list=self.tools_list
            )
            
            reasoning = decision.get("reasoning", "No reasoning provided")
            tool_name = decision.get("tool_name", "")
            arguments = decision.get("arguments", {})
            is_complete = decision.get("is_complete", False)
            
            self._log(f"   💡 Reasoning: {reasoning}", "info")
            self._log(f"   🔧 Action: {tool_name}", "running")
            
            # Detect infinite loop - if same tool repeated 3+ times, stop
            recent_tools = [step.get('tool_name') for step in self.execution_steps[-3:]]
            if len(recent_tools) >= 3 and all(t == tool_name for t in recent_tools):
                self._log(f"\n⚠️  Loop detected: {tool_name} repeated {len(recent_tools)+1} times", "info")
                self._log(f"   The agent is stuck. Stopping to prevent infinite loop.", "info")
                self._log(f"   Hint: The LLM may not understand the current state or available actions.", "info")
                break
            
            # Update refs if needed
            if current_locators:
                if tool_name == "browser_fill_form" and "fields" in arguments:
                    arguments = self._update_form_refs(arguments, current_locators)
                elif tool_name == "browser_click" and "ref" in arguments:
                    arguments = self._update_click_ref(arguments, current_locators)
            
            # Substitute credentials
            if tool_name == "browser_fill_form" and "fields" in arguments:
                arguments = self._substitute_credentials(arguments)
            
            # Validate tool call
            is_valid, validation_error = validate_tool_call(
                tool_name, 
                arguments, 
                self.tools_list
            )
            
            if not is_valid:
                self._log(f"   ⚠️  Tool validation failed: {validation_error}", "info")
                self._log(f"   Skipping iteration and continuing...", "info")
                continue
            
            # Execute the action
            step_number = len(self.execution_steps) + 1
            success, result, error = self._execute_single_tool(
                tool_name,
                arguments,
                step_number
            )
            
            if success:
                self._log(f"   ✓ Action completed successfully", "success")
            else:
                self._log(f"   ✗ Action failed: {error}", "error")
            
            # Record execution
            execution_record = {
                "step_number": step_number,
                "description": reasoning,
                "tool_name": tool_name,
                "arguments": arguments,
                "success": success,
                "result": result,
                "error": error
            }
            self.execution_steps.append(execution_record)
            
            # Check if test is complete
            if is_complete or tool_name == "browser_close":
                self._log("\n✅ Test automation complete!", "success")
                break
            
            # Handle snapshot results
            if tool_name == "browser_snapshot":
                # Agent explicitly called browser_snapshot - save the result
                if success and result:
                    self.snapshot_counter += 1
                    page_name = self._extract_page_name_from_snapshot(result)
                    snapshot_path = save_json(result, f"snapshot_{page_name}_{self.snapshot_counter}.json")
                    new_locators = extract_locators_from_snapshot(result)
                    
                    if new_locators:
                        locators_path = save_json(new_locators, f"locators_{page_name}_{self.snapshot_counter}.json")
                        self.all_locators[step_number] = new_locators
                        current_locators = new_locators
                        self._log(f"   ✓ Snapshot saved with {len(new_locators)} elements", "success")
                else:
                    self._log(f"   ⚠️  Snapshot failed, reusing previous locators", "info")
            elif should_snapshot_after_action(tool_name):
                # Auto-snapshot after navigation actions
                self._log("   📸 Taking new snapshot (page state changed)...", "running")
                success, snapshot_result, error = self._execute_single_tool(
                    "browser_snapshot",
                    {},
                    step_number + 1
                )
                
                if success and snapshot_result:
                    # Save snapshot and extract new locators
                    self.snapshot_counter += 1
                    page_name = self._extract_page_name_from_snapshot(snapshot_result)
                    snapshot_path = save_json(snapshot_result, f"snapshot_{page_name}_{self.snapshot_counter}.json")
                    new_locators = extract_locators_from_snapshot(snapshot_result)
                    
                    if new_locators:
                        locators_path = save_json(new_locators, f"locators_{page_name}_{self.snapshot_counter}.json")
                        self.all_locators[step_number + 1] = new_locators
                        current_locators = new_locators
                        self._log(f"   ✓ New snapshot with {len(new_locators)} elements", "success")
                else:
                    self._log(f"   ⚠️  Snapshot failed, reusing previous locators", "info")
            else:
                self._log("   ↻ Reusing current locators (no page change)", "info")
        
        if iteration >= max_iterations:
            self._log(f"\n⚠️  Reached maximum iterations ({max_iterations}), stopping", "info")
    
    def _execute_single_tool(
        self,
        tool_name: str,
        arguments: Dict,
        step_number: int
    ) -> tuple[bool, Optional[Dict], Optional[str]]:
        """Execute a single MCP tool call.
        
        Args:
            tool_name: Name of the tool
            arguments: Tool arguments
            step_number: Current step number
            
        Returns:
            Tuple of (success, result, error)
        """
        if not self.mcp_session:
            return False, None, "MCP session not initialized"
        
        try:
            result = self.mcp_session.call_tool(tool_name, arguments)
            
            # Check if result contains an error flag
            if isinstance(result, dict) and result.get("isError"):
                error_msg = "Unknown error"
                if "content" in result and isinstance(result["content"], list):
                    for item in result["content"]:
                        if isinstance(item, dict) and item.get("type") == "text":
                            error_msg = item.get("text", error_msg)
                            break
                return False, result, error_msg
            
            return True, result, None
        except Exception as e:
            error_msg = str(e)
            return False, None, error_msg
    
    def _initialize_mcp(self):
        """Initialize MCP session."""
        self.mcp_session = MCPSession()
    
    def _load_or_fetch_tools(self):
        """Fetch tools from MCP."""
        if not self.mcp_session:
            raise RuntimeError("MCP session not initialized")
        self.tools_list = self.mcp_session.list_tools()
        save_json(self.tools_list, "tools_list.json")
        print("✓ Tools list loaded")
    
    def _extract_page_name_from_snapshot(self, snapshot_data: Dict) -> str:
        """Extract a meaningful page name from snapshot data.
        
        Args:
            snapshot_data: Snapshot result from MCP
            
        Returns:
            Page name slug (e.g., 'login_page_1', 'logged_in_successfully_2')
        """
        import re
        
        # Try to find the main heading in the snapshot YAML
        if "content" in snapshot_data and isinstance(snapshot_data["content"], list):
            for content_item in snapshot_data["content"]:
                if isinstance(content_item, dict) and content_item.get("type") == "text":
                    text_content = content_item.get("text", "")
                    
                    # Look for heading patterns like: heading "Title" [level=1]
                    heading_match = re.search(r'heading "([^"]+)"', text_content)
                    if heading_match:
                        heading_text = heading_match.group(1)
                        # Convert to slug: "Logged In Successfully" -> "logged_in_successfully"
                        slug = heading_text.lower()
                        slug = re.sub(r'[^a-z0-9]+', '_', slug)
                        slug = slug.strip('_')
                        return slug
        
        # Fallback: use generic name without counter (counter added in filename)
        return "page"
    
    def _update_form_refs(self, arguments: Dict, locators: List[Dict]) -> Dict:
        """Update browser_fill_form field refs with actual refs from snapshot.
        
        Args:
            arguments: Original arguments with placeholder refs
            locators: Extracted locators from snapshot
            
        Returns:
            Updated arguments with actual refs
        """
        updated_args = arguments.copy()
        fields = updated_args.get("fields", [])
        
        for field in fields:
            # Skip if field is not a dictionary (malformed input)
            if not isinstance(field, dict):
                print(f"   ⚠️  Skipping malformed field (expected object, got {type(field).__name__})")
                continue
                
            field_name = field.get("name", "").lower()
            field_type = field.get("type", "textbox")
            
            # Find matching locator
            for locator in locators:
                loc_text = locator.get("text", "").lower()
                loc_role = locator.get("role", "")
                loc_ref = locator.get("ref", "")
                
                # Match by field name and type
                if field_type == "textbox" and loc_role == "textbox":
                    if field_name in loc_text or loc_text in field_name:
                        field["ref"] = loc_ref
                        #print(f"   🔗 Mapped {field_name} field to {loc_ref}")
                        break
        
        return updated_args
    
    def _update_click_ref(self, arguments: Dict, locators: List[Dict]) -> Dict:
        """Update browser_click ref with actual ref from snapshot.
        
        Args:
            arguments: Original arguments with placeholder ref
            locators: Extracted locators from snapshot
            
        Returns:
            Updated arguments with actual ref
        """
        updated_args = arguments.copy()
        current_ref = updated_args.get("ref", "")
        
        # If ref is a placeholder like "button", find actual button ref
        if current_ref.lower() in ["button", "submit", "login"]:
            for locator in locators:
                loc_text = locator.get("text", "").lower()
                loc_role = locator.get("role", "")
                loc_ref = locator.get("ref", "")
                
                # Find button with submit/login text
                if loc_role == "button" and ("submit" in loc_text or "login" in loc_text or "log in" in loc_text):
                    updated_args["ref"] = loc_ref
                    #print(f"   🔗 Mapped {current_ref} to {loc_ref} ({loc_text})")
                    break
        
        return updated_args
    
    def _substitute_credentials(self, arguments: Dict) -> Dict:
        """Replace credential placeholders with actual values from .env file.
        
        Args:
            arguments: Tool arguments that may contain credential placeholders
            
        Returns:
            Updated arguments with actual credential values
        """
        updated_args = arguments.copy()
        
        if "fields" in updated_args and isinstance(updated_args["fields"], list):
            updated_fields = []
            for field in updated_args["fields"]:
                field_copy = field.copy()
                
                # Replace credential placeholders with values from environment
                if field_copy.get("value") == "CREDENTIAL_USERNAME":
                    field_copy["value"] = os.getenv("TEST_USERNAME", "")
                elif field_copy.get("value") == "CREDENTIAL_PASSWORD":
                    field_copy["value"] = os.getenv("TEST_PASSWORD", "")
                
                updated_fields.append(field_copy)
            
            updated_args["fields"] = updated_fields
        
        return updated_args
    
    def _display_cost_summary(self):
        """Display LLM token usage and cost summary."""
        cost_summary = self.llm_client.get_cost_summary()
        
        print("\n" + "=" * 60)
        print("💰 LLM Cost Summary")
        print("=" * 60)
        print(f"Model: {cost_summary['model']}")
        print(f"Input tokens:  {cost_summary['input_tokens']:,}")
        print(f"Output tokens: {cost_summary['output_tokens']:,}")
        print(f"Total tokens:  {cost_summary['total_tokens']:,}")
        print(f"\nInput cost:  ${cost_summary['input_cost']:.6f}")
        print(f"Output cost: ${cost_summary['output_cost']:.6f}")
        print(f"Total cost:  ${cost_summary['total_cost']:.6f}")
        print("=" * 60)


def execute_automation_workflow(url: str, test_case: str) -> bool:
    """Convenience function to run the automation workflow.
    
    Args:
        url: Target URL to automate
        test_case: User's test case description
        
    Returns:
        True if successful, False otherwise
    """
    workflow = AutomationWorkflow()
    return workflow.run(url, test_case)
