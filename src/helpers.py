"""Helper functions for deterministic tasks like locator extraction and file management."""

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional


OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)


def save_json(data: Any, filename: str, subdir: str = "") -> Path:
    """Save data as JSON to output directory.
    
    Args:
        data: Data to save (must be JSON serializable)
        filename: Name of the file (e.g., 'plan.json')
        subdir: Optional subdirectory within output/
        
    Returns:
        Path to saved file
    """
    if subdir:
        filepath = OUTPUT_DIR / subdir / filename
        filepath.parent.mkdir(parents=True, exist_ok=True)
    else:
        filepath = OUTPUT_DIR / filename
    
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    return filepath


def extract_locators_from_snapshot(snapshot_data: Dict) -> List[Dict[str, str]]:
    """Extract interactive elements and their locators from a page snapshot.
    
    This is a deterministic helper that parses the accessibility tree or DOM
    to find interactive elements (buttons, inputs, links, etc.) and generates
    Playwright locators for them.
    
    Args:
        snapshot_data: Snapshot data from MCP (structure depends on MCP response)
        
    Returns:
        List of locator objects with 'type', 'text', 'locator', 'role', 'ref' fields
    """
    locators = []
    
    # Parse snapshot structure from MCP - it comes as YAML-like text
    if "content" in snapshot_data and isinstance(snapshot_data["content"], list):
        for content_item in snapshot_data["content"]:
            if isinstance(content_item, dict) and content_item.get("type") == "text":
                text_content = content_item.get("text", "")
                
                # Parse the YAML-like snapshot format
                # Format: - role "text" [ref=eXX] [other attrs]
                lines = text_content.split("\n")
                
                for line in lines:
                    # Match patterns like: textbox "Username" [ref=e37]
                    # or: button "Submit" [ref=e40] [cursor=pointer]
                    # Use a more robust regex that handles special characters
                    match = re.search(r'-\s+(\w+)\s+"([^"]+)".*?\[ref=([^\]]+)\]', line)
                    if not match:
                        # Try single quotes
                        match = re.search(r"-\s+(\w+)\s+'([^']+)'.*?\[ref=([^\]]+)\]", line)
                    
                    if match:
                        role = match.group(1)
                        text = match.group(2)
                        ref = match.group(3)
                        
                        # Only extract interactive elements
                        interactive_roles = {
                            "button", "link", "textbox", "checkbox", "radio",
                            "combobox", "menuitem", "tab", "searchbox"
                        }
                        
                        if role in interactive_roles:
                            locator_obj = {
                                "role": role,
                                "text": text,
                                "ref": ref,
                                "locator": f"page.get_by_role('{role}', {{ name: '{text}' }})"
                            }
                            locators.append(locator_obj)
    
    # Debug: print how many locators were found
    if locators:
        print(f"      [DEBUG] Extracted {len(locators)} interactive elements from snapshot")
    
    return locators


# Tool schema helpers (for LLM interaction)

def validate_tool_call(tool_name: str, arguments: Dict, tools_list: List[Dict]) -> tuple[bool, str]:
    """Validate that a tool call matches the tool's schema.
    
    Args:
        tool_name: Name of the tool to call
        arguments: Arguments to pass to the tool
        tools_list: List of available tools with schemas
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    # Find the tool
    tool = next((t for t in tools_list if t.get("name") == tool_name), None)
    if not tool:
        return False, f"Tool '{tool_name}' not found in available tools"
    
    # Get schema
    schema = tool.get("inputSchema", {})
    properties = schema.get("properties", {})
    required = schema.get("required", [])
    
    # Check required parameters
    for req_param in required:
        if req_param not in arguments:
            return False, f"Missing required parameter '{req_param}' for tool '{tool_name}'"
    
    # Check parameter types (basic validation)
    for param_name, param_value in arguments.items():
        if param_name not in properties:
            # Check if additional properties are allowed
            if not schema.get("additionalProperties", True):
                return False, f"Unknown parameter '{param_name}' for tool '{tool_name}'"
    
    return True, ""


def format_tools_for_prompt_lightweight(tools_list: List[Dict]) -> str:
    """Format tools list with essential parameter info for LLM.
    
    Includes tool names, descriptions, required parameters, and enum options.
    
    Args:
        tools_list: List of tool objects from MCP
        
    Returns:
        Formatted string with tool names, descriptions, and required parameters
    """
    lines = ["Available Tools:"]
    
    # Only include the most commonly used tools to reduce tokens
    relevant_tools = [
        "generator_setup_page", "browser_navigate", "browser_wait_for", 
        "browser_snapshot", "browser_fill_form", "browser_click", 
        "browser_close", "browser_verify_text_visible"
    ]
    
    for tool in tools_list:
        name = tool.get("name", "unknown")
        
        # Skip tools not in our relevant list to save tokens
        if name not in relevant_tools:
            continue
            
        description = tool.get("description", "No description")
        # Only take first sentence to keep it brief
        description = description.split(".")[0] if "." in description else description
        
        # Extract required parameters from schema
        input_schema = tool.get("inputSchema", {})
        required_params = input_schema.get("required", [])
        properties = input_schema.get("properties", {})
        
        # Format tool with parameters
        tool_line = f"  • {name}: {description}"
        
        if required_params:
            param_details = []
            for param in required_params:
                param_info = properties.get(param, {})
                param_type = param_info.get("type", "string")
                param_desc = param_info.get("description", "")
                
                # Check for enum values
                if "enum" in param_info:
                    enum_values = param_info["enum"]
                    enum_str = ' | '.join([f'"{v}"' for v in enum_values])
                    param_details.append(f"{param}: {enum_str}")
                else:
                    param_details.append(f"{param}")
            
            tool_line += f"\n    Required: {', '.join(param_details)}"
        else:
            tool_line += "\n    Required: (none)"
        
        # Special handling for browser_fill_form to show field structure
        if name == "browser_fill_form":
            fields_prop = properties.get("fields", {})
            if "items" in fields_prop:
                field_props = fields_prop["items"].get("properties", {})
                field_type_info = field_props.get("type", {})
                if "enum" in field_type_info:
                    tool_line += f"\n    Field types: {', '.join(field_type_info['enum'])}"
        
        lines.append(tool_line)
    
    return "\n".join(lines)


def should_snapshot_after_action(tool_name: str) -> bool:
    """Determine if a snapshot is needed after executing a tool.
    
    Uses simple heuristics based on tool behavior:
    - Snapshot after navigation (changes URL)
    - Let LLM decide when to snapshot after other actions (click, wait, etc.)
    
    Args:
        tool_name: Name of the tool that was executed
        
    Returns:
        True if snapshot needed, False otherwise
    """
    # Only auto-snapshot after navigation (URL change)
    # For clicks, form fills, etc., let the LLM decide when to take snapshot
    snapshot_required = {
        "browser_navigate",
        "browser_go_back",
        "browser_go_forward",
        "browser_reload"
    }
    
    # NOT auto-snapshot after:
    # - browser_click (needs wait first, then manual snapshot)
    # - browser_fill_form (no page change)
    # - browser_wait_for (no page change)
    
    return tool_name in snapshot_required
