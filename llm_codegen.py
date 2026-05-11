"""
llm_codegen.py
──────────────
LLM 调用模块：自然语言 → CadQuery Python 代码
支持 OpenAI API 和本地 Qwen2.5-Coder 模型
包含纠错循环：执行报错时把错误返回 LLM 要求修正
"""

import re
import os
from typing import Optional

# ─────────────────────── System Prompt ───────────────────────
SYSTEM_PROMPT = """你是一个专业的 CAD 建模助手，擅长用 CadQuery 库生成 3D 模型的 Python 代码。

规则：
1. 只输出 Python 代码，不要任何解释文字
2. 代码必须 import cadquery as cq
3. 最终结果必须赋值给名为 result 的变量
4. 使用 mm 为单位
5. 代码必须能够直接运行，不能有未定义变量

示例：
```python
import cadquery as cq
result = (
    cq.Workplane("XY")
    .box(100, 60, 40)
    .faces(">Z")
    .workplane()
    .circle(10)
    .cutThruAll()
)
```
"""

REPAIR_PROMPT_TEMPLATE = """你上次生成的 CadQuery 代码执行时报错了：

错误信息：
{error}

原始代码：
```python
{code}
```

请修正代码，只输出修正后的完整 Python 代码，不要任何解释。"""


def extract_code(text: str) -> str:
    """从 LLM 输出中提取 Python 代码块"""
    # 优先提取 ```python ... ``` 代码块
    pattern = r"```(?:python)?\s*([\s\S]*?)```"
    matches = re.findall(pattern, text)
    if matches:
        return matches[0].strip()
    # 没有代码块标记就直接返回（去掉首尾空白）
    return text.strip()


# ─────────────────────── OpenAI 后端 ─────────────────────────
def _call_openai(messages: list, config: dict) -> str:
    from openai import OpenAI

    api_key = config.get("openai_api_key") or os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        raise ValueError("缺少 API Key，请设置 DASHSCOPE_API_KEY 或 openai_api_key")

    base_url = config.get("openai_base_url")
    if base_url:
        client = OpenAI(api_key=api_key, base_url=base_url)
    else:
        client = OpenAI(api_key=api_key)

    response = client.chat.completions.create(
        model=config["openai_model"],
        messages=messages,
        temperature=0.2,
        max_tokens=2048,
    )
    return response.choices[0].message.content


# ─────────────────────── 本地 Qwen 后端 ──────────────────────
_local_model = None
_local_tokenizer = None

def _load_local_model(config: dict):
    global _local_model, _local_tokenizer
    if _local_model is not None:
        return
    from transformers import AutoModelForCausalLM, AutoTokenizer
    import torch

    model_path = config["local_model_path"]
    print(f"        加载本地模型：{model_path} ...")
    _local_tokenizer = AutoTokenizer.from_pretrained(
        model_path, trust_remote_code=True
    )
    _local_model = AutoModelForCausalLM.from_pretrained(
        model_path,
        torch_dtype=torch.float16,
        device_map="auto",          # A800 自动分配
        trust_remote_code=True,
    )
    print("        本地模型加载完毕")


def _call_local(messages: list, config: dict) -> str:
    _load_local_model(config)
    import torch

    # 把 messages 格式转成模型的 chat template
    text = _local_tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
    )
    inputs = _local_tokenizer(text, return_tensors="pt").to(_local_model.device)
    with torch.no_grad():
        outputs = _local_model.generate(
            **inputs,
            max_new_tokens=2048,
            temperature=0.2,
            do_sample=True,
            pad_token_id=_local_tokenizer.eos_token_id,
        )
    # 只取新生成的部分
    new_tokens = outputs[0][inputs["input_ids"].shape[1]:]
    return _local_tokenizer.decode(new_tokens, skip_special_tokens=True)


# ─────────────────────── 统一调用入口 ────────────────────────
def _call_llm(messages: list, config: dict) -> str:
    backend = config.get("llm_backend", "openai")
    if backend == "openai":
        return _call_openai(messages, config)
    elif backend == "local":
        return _call_local(messages, config)
    else:
        raise ValueError(f"未知 LLM 后端：{backend}")


# ─────────────────────── 主函数 ──────────────────────────────
def generate_cadquery_code(
    prompt: str,
    config: dict,
    max_retries: int = 3,
    previous_error: Optional[str] = None,
    previous_code: Optional[str] = None,
) -> tuple[str, int]:
    """
    生成 CadQuery 代码，带纠错循环。
    返回 (代码字符串, 尝试次数)
    """
    from executor import execute_and_export
    import tempfile, os

    # 初始消息
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user",   "content": prompt},
    ]

    for attempt in range(1, max_retries + 1):
        # 第二次起，把错误信息附上让 LLM 修正
        if attempt > 1 and previous_error and previous_code:
            repair_msg = REPAIR_PROMPT_TEMPLATE.format(
                error=previous_error,
                code=previous_code,
            )
            messages.append({"role": "user", "content": repair_msg})

        # 调用 LLM
        raw_output = _call_llm(messages, config)
        code = extract_code(raw_output)

        # 记录 LLM 回复（用于下次修正的上下文）
        messages.append({"role": "assistant", "content": raw_output})

        # 试执行，看代码是否能跑通
        with tempfile.TemporaryDirectory() as tmpdir:
            step_path = os.path.join(tmpdir, "test.step")
            stl_path  = os.path.join(tmpdir, "test.stl")
            success, error_msg = execute_and_export(
                code=code,
                step_path=step_path,
                stl_path=stl_path,
            )

        if success:
            return code, attempt

        previous_error = error_msg
        previous_code  = code
        print(f"        第 {attempt} 次执行失败，正在重试...")
        print(f"        错误：{error_msg[:200]}")

    raise RuntimeError(f"连续 {max_retries} 次生成失败，请检查 prompt 或模型")
