"""LLM client for reasoning and code generation using GPT-4o-mini."""

import json
import os
import yaml
from pathlib import Path
from typing import Dict, List, Optional
from openai import OpenAI
from dotenv import load_dotenv

from src.helpers import format_tools_for_prompt_lightweight, validate_tool_call

load_dotenv()


class LLMClient:
    """Client for interacting with OpenAI GPT-4o-mini for automation tasks."""
    
    def __init__(self, api_key: Optional[str] = None):
        """Initialize OpenAI client.
        
        Args:
            api_key: OpenAI API key (defaults to OPENAI_API_KEY env var)
        """
        self.client = OpenAI(api_key=api_key or os.getenv("OPENAI_API_KEY"))
        self.model = "gpt-4o-mini"
        
        # Cost tracking
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        # GPT-4o-mini pricing (per 1M tokens)
        self.input_price_per_1m = 0.150  # $0.150 per 1M input tokens
        self.output_price_per_1m = 0.600  # $0.600 per 1M output tokens
        
        # Load prompts from YAML file
        prompts_path = Path(__file__).parent / "prompts.yaml"
        with open(prompts_path, 'r', encoding='utf-8') as f:
            self.prompts = yaml.safe_load(f)
    
    def generate_typescript_test(
        self,
        url: str,
        test_case: str,
        execution_trace: str
    ) -> str:
        """Generate TypeScript Playwright test code from execution trace.
        
        Args:
            url: Target URL
            test_case: Original test case description
            execution_trace: Test log with steps and code snippets
            
        Returns:
            Complete TypeScript test file content
        """
        # Load and format prompt from YAML
        prompt = self.prompts['generate_typescript']['user'].format(
            url=url,
            test_case=test_case,
            execution_trace=execution_trace
        )

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": self.prompts['generate_typescript']['system']},
                {"role": "user", "content": prompt}
            ],
            temperature=0.2
        )
        
        # Track token usage
        if response.usage:
            self.total_input_tokens += response.usage.prompt_tokens
            self.total_output_tokens += response.usage.completion_tokens
        
        content = response.choices[0].message.content
        if not content:
            raise ValueError("Empty response from LLM")
        code = content.strip()
        
        # Remove markdown code blocks if present
        if code.startswith("```typescript") or code.startswith("```ts"):
            code = code.split("\n", 1)[1]
        if code.startswith("```"):
            code = code.split("\n", 1)[1]
        if code.endswith("```"):
            code = code.rsplit("\n", 1)[0]
        
        return code.strip()
    
    def decide_next_action(
        self,
        test_case: str,
        current_locators: List[Dict],
        actions_history: List[Dict],
        tools_list: List[Dict]
    ) -> Dict:
        """Decide the next action based on current page state and test objective.
        
        Args:
            test_case: Test case description
            current_locators: Available elements on current page
            actions_history: Actions taken so far
            tools_list: Available MCP tools
            
        Returns:
            Dictionary with 'reasoning', 'tool_name', 'arguments', 'is_complete'
        """
        # Format tools for LLM
        tools_description = format_tools_for_prompt_lightweight(tools_list)
        
        # Format current locators
        locators_str = json.dumps(current_locators, indent=2) if current_locators else "No elements detected"
        
        # Format actions history with more details
        if actions_history:
            history_lines = []
            for i, action in enumerate(actions_history, 1):
                tool = action.get('tool_name', 'unknown')
                desc = action.get('description', 'No description')
                success = "✓" if action.get('success') else "✗"
                
                # Add argument summary for context
                args = action.get('arguments', {})
                arg_summary = ""
                if tool == 'browser_fill_form' and 'fields' in args:
                    field_names = [f.get('name', '') for f in args['fields'] if isinstance(f, dict)]
                    arg_summary = f" (filled: {', '.join(field_names)})"
                elif tool == 'browser_click' and 'ref' in args:
                    arg_summary = f" (clicked: {args['ref']})"
                
                history_lines.append(f"{i}. {success} {tool}{arg_summary}: {desc}")
            history_str = "\n".join(history_lines)
        else:
            history_str = "No actions taken yet"
        
        # Load and format prompt from YAML
        prompt = self.prompts['decide_next_action']['user'].format(
            test_case=test_case,
            current_locators=locators_str,
            actions_history=history_str,
            tools_description=tools_description
        )

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": self.prompts['decide_next_action']['system']},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.3
        )
        
        # Track token usage
        if response.usage:
            self.total_input_tokens += response.usage.prompt_tokens
            self.total_output_tokens += response.usage.completion_tokens
        
        content = response.choices[0].message.content
        if not content:
            raise ValueError("Empty response from LLM")
        result = json.loads(content)
        return result
    
    def get_cost_summary(self) -> Dict:
        """Get summary of token usage and costs.
        
        Returns:
            Dictionary with token counts and cost breakdown
        """
        input_cost = (self.total_input_tokens / 1_000_000) * self.input_price_per_1m
        output_cost = (self.total_output_tokens / 1_000_000) * self.output_price_per_1m
        total_cost = input_cost + output_cost
        
        return {
            "input_tokens": self.total_input_tokens,
            "output_tokens": self.total_output_tokens,
            "total_tokens": self.total_input_tokens + self.total_output_tokens,
            "input_cost": input_cost,
            "output_cost": output_cost,
            "total_cost": total_cost,
            "model": self.model
        }
