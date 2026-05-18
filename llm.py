"""litellm 助手 — 在 Claude Code 中统一调用多模型 LLM。

用法：
  from llm import call
  response = call("gpt-4o", "你好，请介绍一下这篇论文")
  print(response)

支持的模型（在 litellm_config.yaml 中定义）：
  - gpt-4o, claude-3.5-sonnet, claude-3.5-haiku
  - gemini-2.0-flash, deepseek-chat, groq-llama
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from litellm import completion


def call(model: str, prompt: str, system: str | None = None, **kwargs) -> str:
    """调用指定 LLM 模型，返回文本响应。

    Args:
        model: 模型名称, 如 "gpt-4o", "claude-3.5-sonnet"
        prompt: 用户消息
        system: 可选的系统提示词
    """
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    response = completion(model=model, messages=messages, **kwargs)
    return response.choices[0].message.content


def call_structured(model: str, prompt: str, response_model: type, **kwargs):
    """调用 LLM 并返回结构化输出 (Pydantic model)。"""
    from litellm import completion
    messages = [{"role": "user", "content": prompt}]
    response = completion(model=model, messages=messages, response_format=response_model, **kwargs)
    return response


async def acall(model: str, prompt: str, system: str | None = None, **kwargs) -> str:
    """异步调用 LLM。"""
    from litellm import acompletion
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    response = await acompletion(model=model, messages=messages, **kwargs)
    return response.choices[0].message.content
