import os
import yaml


class BatteryAgentMemory:

    def __init__(self, memory_path: str = "./results/memory.jsonl"):
        self.memory_path = memory_path
        self.messages_memory = [{
            "role": "system",
            "content": self._load_system_prompt()
        }]

    def _load_system_prompt(self):
        prompt_path = os.path.join(os.path.dirname(__file__), "prompt.yaml")
        try:
            with open(prompt_path, 'r', encoding='utf-8') as f:
                templates = yaml.safe_load(f)
            return templates.get("SYSTEM_PROMPT", "You are a helpful assistant.")
        except Exception as e:
            return "You are a helpful assistant."

    def add_messages_memory(self, messages):
        self.messages_memory.extend(messages)
        from utils.exp import save_to_jsonl
        save_to_jsonl(self.messages_memory, self.memory_path, mode="w")

    def get_messages_memory(self):
        return self.messages_memory
