"""
LLM + MCP Playwright Automation Demo

This demo showcases automated test generation using:
- LLM (GPT-4o-mini) for reasoning and code generation
- Playwright MCP server for browser automation
- Helper functions for deterministic tasks

The workflow generates a TypeScript Playwright test from natural language test cases.
"""

import sys
from src.workflow import execute_automation_workflow


def main():
    """Interactive CLI for automation workflow."""
    print("=" * 60)
    print("🎭 LLM + MCP Playwright Automation Demo")
    print("=" * 60)
    print()
    print("This tool will:")
    print("  1. Take your URL and test case description")
    print("  2. Use LLM to plan automation steps")
    print("  3. Execute steps via Playwright MCP")
    print("  4. Generate TypeScript test code")
    print()
    print("=" * 60)
    print()
    
    try:
        # Get user input
        print("📋 Please provide test details:\n")
        
        url = input("URL: ").strip()
        if not url:
            print("❌ URL is required!")
            sys.exit(1)
        
        print()
        test_case = input("Test Case: ").strip()
        if not test_case:
            print("❌ Test case description is required!")
            sys.exit(1)
        
        print()
        print("=" * 60)
        print()
        
        # Execute workflow
        success = execute_automation_workflow(url, test_case)
        if not success:
            print("❌ Automation failed. Please check the error messages above.")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
