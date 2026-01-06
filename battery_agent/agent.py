import logging
import os
import json
import ast
import re
from typing import List, Dict, Any, Optional, Tuple
from jinja2 import Template
import yaml
import openai

# Reuse existing helpers, but encapsulated
from utils.exp import save_to_jsonl, get_configs, extract_dict, gather_level_dicts

logger = logging.getLogger(__name__)

class BatteryDesignAgent:
    """
    Encapsulates interaction with the LLM for battery design optimization.
    Replaces loose functions in utils/llm.py.
    """
    
    def __init__(self, memory, search_keys: List[str], llm_configs: dict):
        self.memory = memory
        self.search_keys = search_keys
        self.llm_configs = llm_configs
        
        # Load prompt templates
        prompt_path = os.path.join(os.path.dirname(__file__), "prompt.yaml")
        with open(prompt_path, 'r', encoding='utf-8') as f:
            self.prompt_templates = yaml.safe_load(f)

    def propose_parameters(self, 
                           mode: str, 
                           messages: List[Dict], 
                           multi_vote_number: int = 1,
                           log_path: str = None) -> Tuple[str, List[Dict[str, float]]]:
        """
        Calls the LLM to get new parameter suggestions.
        Equivalent to `call_llm_for_params_to_update`.
        """
        if mode == "first_cycle":
            success, response = self._call_llm(messages)
            if success:
                if log_path:
                    save_to_jsonl({"llm_response_first_cycle": response}, log_path, mode="a")
                
                # Parse response
                param_groups = self._parse_parameter_groups(response)
                return response, param_groups
            else:
                return None, []
        
        # Add degradation mode logic if needed here (simplified for now)
        return None, []

    def generate_message(self,
                         current_params: Dict,
                         cycle_description: str,
                         round_index: int,
                         prompt_type: str = 'FIRST_CYCLE_PROMPT',
                         image_path: str = None,
                         protocols: str = None,
                         multi_modal: bool = False,
                         cycle_idxs: List[int] = None,
                         best_params: Dict = None,
                         best_loss: float = None,
                         best_round_sub: str = None) -> List[Dict]:
        """
        Generates the user message for the LLM based on templates.
        Equivalent to `generate_first_cycle_message`.
        """
        prompt_config = self.llm_configs.get('PROMPT', {})
        cycle_prompt = self.prompt_templates.get(prompt_type, {})
        
        if round_index == 1:
            template = Template(cycle_prompt.get('FIRST_ROUND_PROMPT', ''))
            
            knowledge = ""
            if prompt_config.get('KNOWLEDGE'):
                k_temp = Template(cycle_prompt.get(prompt_config['KNOWLEDGE'], ''))
                # Render knowledge separately if needed context
                knowledge = k_temp.render({}) # Simplified context for now
            
            # Prepare context
            context = {
                "protocols": protocols,
                "current_params": current_params,
                "cycle_description": cycle_description,
                "search_keys": self.search_keys
            }
            if prompt_type == 'DEGREDATION_PROMPT':
                context['cycle_idxs'] = cycle_idxs
                
            main_text = template.render(context)
            
            # Note: Original logic appended knowledge text to main PROMPT variable or Rendered String.
            # Here we follow the logic: rendered_string = first_round_prompt + "\n" + text_knowledge
            # Re-render knowledge with full context if template expects it
            if prompt_config.get('KNOWLEDGE'):
                 k_temp = Template(cycle_prompt.get(prompt_config['KNOWLEDGE'], ''))
                 knowledge = k_temp.render(context)

            final_text = main_text + "\n" + knowledge
            
        else:
            template = Template(cycle_prompt.get('OTHER_ROUND_PROMPT', ''))
            context = {
                "cycle_description": cycle_description,
                "search_keys": self.search_keys,
                "best_params": best_params or {},
                "best_loss": best_loss if best_loss != float('inf') else None,
                "best_round_sub": best_round_sub or "None"
            }
            final_text = template.render(context)

        # Construct message payload
        if not multi_modal:
            return [{"role": "user", "content": final_text}]
        else:
            content = [{"type": "text", "text": final_text}]
            if image_path:
                content.append({
                    "type": "image_url", 
                    "image_url": {"url": self._create_data_uri(image_path)}
                })
            return [{"role": "user", "content": content}]

    def _call_llm(self, messages, response_format="json_object"):
        client = openai.OpenAI(
            base_url=self.llm_configs.get("BASE_URL") or os.getenv("OPENAI_BASE_URL"),
            api_key=self.llm_configs.get("API_KEY") or os.getenv("OPENAI_API_KEY")
        )
        try:
            response = client.chat.completions.create(
                model=self.llm_configs.get("LLM_MODEL_NAME"),
                messages=messages,
                temperature=self.llm_configs.get("TEMPERATURE", 1.0),
                response_format={"type": response_format}
            )
            return True, response.choices[0].message.content
        except Exception as e:
            logger.error(f"Error calling LLM: {e}")
            return False, None

    def _parse_parameter_groups(self, response_text: str) -> List[Dict]:
        """Extracts parameter groups from JSON response."""
        extracted = extract_dict(response_text)
        groups = gather_level_dicts(extracted, self.search_keys)
        # Filter keys
        return [{k: v for k, v in item.items() if k in self.search_keys} for item in groups]

    def _create_data_uri(self, image_path):
        import base64
        with open(image_path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode('utf-8')
        return f"data:image/png;base64,{encoded}"
