"""
ai_router.py

Modular AI Engine Router using the Strategy Pattern.
Profiles local hardware via PyTorch to dynamically choose between a local Ollama server
or the Hugging Face Serverless Inference API.
"""

from __future__ import annotations

import logging
import os
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

import requests

try:
    import torch
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("AIRouter")


def get_hardware_profile() -> Dict[str, Any]:
    """
    Profiles local system hardware to detect GPU availability and total VRAM.

    Returns:
        Dict[str, Any]: A dictionary containing:
            - has_gpu (bool): Whether a CUDA GPU is available.
            - vram_gb (float): Total GPU VRAM in Gigabytes (0.0 if no CUDA GPU).
            - recommended_engine (str): "ollama" if VRAM >= 8.0 GB, else "huggingface".
    """
    has_gpu = False
    vram_gb = 0.0

    if TORCH_AVAILABLE and torch.cuda.is_available():
        try:
            device_props = torch.cuda.get_device_properties(0)
            total_bytes = device_props.total_memory
            vram_gb = round(total_bytes / (1024 ** 3), 2)
            has_gpu = True
            logger.info("CUDA GPU detected: %s with %.2f GB VRAM.", device_props.name, vram_gb)
        except Exception as err:
            logger.warning("Error querying GPU properties via PyTorch: %s", err)
    else:
        if not TORCH_AVAILABLE:
            logger.info("PyTorch is not installed or CPU-only. Defaulting to CPU / Hugging Face.")
        else:
            logger.info("No CUDA GPU detected.")

    recommended_engine = "ollama" if vram_gb >= 8.0 else "huggingface"

    return {
        "has_gpu": has_gpu,
        "vram_gb": vram_gb,
        "recommended_engine": recommended_engine,
    }


class LLMEngine(ABC):
    """
    Abstract Base Class defining the Strategy Interface for LLM inference engines.
    """

    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """
        Generates text output given a system prompt and user prompt.

        Args:
            system_prompt (str): High-level system instructions/persona.
            user_prompt (str): The user's prompt or question.

        Returns:
            str: Generated response text.
        """
        pass


class OllamaEngine(LLMEngine):
    """
    Local LLM Engine Strategy calling a local Ollama server.
    """

    def __init__(self, model_name: str = "gemma:latest", base_url: str = "http://localhost:11434") -> None:
        self.model_name = model_name
        self.base_url = base_url.rstrip("/")

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        endpoint = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model_name,
            "system": system_prompt,
            "prompt": user_prompt,
            "stream": False,
        }

        try:
            response = requests.post(endpoint, json=payload, timeout=120)
            response.raise_for_status()
            data = response.json()
            return data.get("response", "").strip()
        except requests.exceptions.ConnectionError:
            error_msg = f"Failed to connect to local Ollama server at {self.base_url}. Ensure Ollama is running."
            logger.error(error_msg)
            return f"Error: {error_msg}"
        except requests.exceptions.Timeout:
            error_msg = "Ollama request timed out after 120 seconds."
            logger.error(error_msg)
            return f"Error: {error_msg}"
        except requests.exceptions.HTTPError as http_err:
            error_msg = f"Ollama HTTP error: {http_err} - {response.text}"
            logger.error(error_msg)
            return f"Error: {error_msg}"
        except Exception as err:
            error_msg = f"Unexpected error during Ollama generation: {err}"
            logger.error(error_msg)
            return f"Error: {error_msg}"


class HuggingFaceEngine(LLMEngine):
    """
    Cloud LLM Engine Strategy calling Hugging Face's Serverless Inference API.
    """

    def __init__(
        self,
        api_token: Optional[str] = None,
        model_name: str = "mistralai/Mistral-7B-Instruct-v0.2",
    ) -> None:
        self.api_token = api_token
        self.model_name = model_name
        self.api_url = f"https://api-inference.huggingface.co/models/{self.model_name}"

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        headers = {"Content-Type": "application/json"}
        if self.api_token:
            headers["Authorization"] = f"Bearer {self.api_token}"

        formatted_prompt = f"<s>[INST] <<SYS>>\n{system_prompt}\n<</SYS>>\n\n{user_prompt} [/INST]"

        payload = {
            "inputs": formatted_prompt,
            "parameters": {
                "max_new_tokens": 512,
                "temperature": 0.7,
                "return_full_text": False,
            },
        }

        try:
            response = requests.post(self.api_url, headers=headers, json=payload, timeout=30)

            if response.status_code == 429:
                error_msg = "Hugging Face API rate limit reached. Please try again later or provide an API token."
                logger.error(error_msg)
                return f"Error: {error_msg}"

            if response.status_code == 503:
                data = response.json()
                est_time = data.get("estimated_time", 20.0)
                error_msg = f"Hugging Face model '{self.model_name}' is currently loading. Estimated wait time: {est_time:.1f}s."
                logger.warning(error_msg)
                return f"Error: {error_msg}"

            response.raise_for_status()
            data = response.json()

            if isinstance(data, list) and len(data) > 0 and "generated_text" in data[0]:
                return data[0]["generated_text"].strip()
            elif isinstance(data, dict) and "generated_text" in data:
                return data["generated_text"].strip()
            else:
                return str(data)

        except requests.exceptions.RequestException as req_err:
            error_msg = f"Hugging Face API network error: {req_err}"
            logger.error(error_msg)
            return f"Error: {error_msg}"
        except Exception as err:
            error_msg = f"Unexpected error during Hugging Face generation: {err}"
            logger.error(error_msg)
            return f"Error: {error_msg}"


class AIRouter:
    """
    Context Router managing LLM Engine Strategy selection and prompt execution.
    """

    def __init__(
        self,
        engine_type: str = "auto",
        hf_token: Optional[str] = None,
        model_name: Optional[str] = None,
    ) -> None:
        """
        Initializes the AI Router.

        Args:
            engine_type (str): Engine selection ("auto", "ollama", or "huggingface").
            hf_token (Optional[str]): Optional Hugging Face API token.
            model_name (Optional[str]): Optional custom model name.
        """
        self.profile = get_hardware_profile()

        if engine_type == "auto":
            selected_engine = self.profile["recommended_engine"]
            logger.info("Auto-selected engine based on hardware profile: %s", selected_engine)
        else:
            selected_engine = engine_type.lower()
            logger.info("Manually selected engine: %s", selected_engine)

        if selected_engine == "ollama":
            kwargs = {}
            if model_name:
                kwargs["model_name"] = model_name
            self.engine: LLMEngine = OllamaEngine(**kwargs)
        elif selected_engine == "huggingface":
            kwargs = {"api_token": hf_token or os.getenv("HF_TOKEN")}
            if model_name:
                kwargs["model_name"] = model_name
            self.engine = HuggingFaceEngine(**kwargs)
        else:
            raise ValueError(f"Unknown engine_type: '{engine_type}'. Supported: 'auto', 'ollama', 'huggingface'.")

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        """
        Routes the prompt to the active LLM engine strategy.

        Args:
            system_prompt (str): High-level persona or instruction.
            user_prompt (str): User input or prompt.

        Returns:
            str: Generated text response.
        """
        return self.engine.generate(system_prompt, user_prompt)


if __name__ == "__main__":
    print("--- Hardware Profile ---")
    profile = get_hardware_profile()
    print(profile)

    print("\n--- Initializing AI Router (auto mode) ---")
    router = AIRouter(engine_type="auto")
    print(f"Active Engine: {type(router.engine).__name__}")
