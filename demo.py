"""
CAD Demo Pipeline
-----------------
自然语言 → CadQuery 代码 → STEP/STL 文件 → 渲染图
依赖安装：
    pip install cadquery openai trimesh matplotlib numpy
    # 如需更稳定的中文字体显示，可额外安装系统中文字体
用法：
    python demo.py --prompt "生成一个长100mm宽60mm高40mm、顶面有直径20mm圆孔的长方体"
    python demo.py --prompt "..." --model local        # 使用本地 Qwen 模型
"""

import argparse
import os
import sys
from pathlib import Path

from llm_codegen import generate_cadquery_code
from executor import execute_and_export
from renderer import render_to_image


# ─────────────────────────── 配置区 ───────────────────────────
CONFIG = {
    # LLM 选择：'openai' 或 'local'
    "llm_backend": "openai",

    # DashScope(OpenAI 兼容) 配置
    "openai_api_key": os.getenv("DASHSCOPE_API_KEY", os.getenv("OPENAI_API_KEY", "")),
    "openai_base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "openai_model":   "qwen3-coder-plus",

    # 本地模型配置（llm_backend='local' 时生效）
    "local_model_path": "Qwen/Qwen2.5-Coder-7B-Instruct",

    # 纠错循环最大次数
    "max_retries": 3,

    # 输出目录
    "output_dir": "./output",

    # 渲染分辨率
    "render_width":  1024,
    "render_height": 768,
}
# ──────────────────────────────────────────────────────────────


def run_pipeline(prompt: str, config: dict) -> dict:
    """
    主流水线：
      prompt → CadQuery 代码 → STL/STEP → 渲染图
    返回包含所有中间结果的字典。
    """
    output_dir = Path(config["output_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n{'='*60}")
    print(f"  输入：{prompt}")
    print(f"{'='*60}\n")

    # ── 步骤 1：生成 CadQuery 代码（含纠错循环）──────────────
    print("[ 1/3 ] 生成 CadQuery 代码 ...")
    code, attempts = generate_cadquery_code(
        prompt=prompt,
        config=config,
        max_retries=config["max_retries"],
    )
    print(f"        → 第 {attempts} 次尝试成功")
    print(f"\n生成的代码：\n{'-'*40}")
    print(code)
    print(f"{'-'*40}\n")

    # 保存代码
    code_path = output_dir / "generated.py"
    code_path.write_text(code, encoding="utf-8")

    # ── 步骤 2：执行代码，导出 STEP + STL ────────────────────
    print("[ 2/3 ] 执行代码，导出 CAD 文件 ...")
    step_path = output_dir / "model.step"
    stl_path  = output_dir / "model.stl"

    success, error_msg = execute_and_export(
        code=code,
        step_path=str(step_path),
        stl_path=str(stl_path),
    )
    if not success:
        print(f"        ✗ 执行失败：{error_msg}")
        sys.exit(1)
    print(f"        → STEP：{step_path}")
    print(f"        → STL ：{stl_path}\n")

    # ── 步骤 3：渲染为图片 ────────────────────────────────────
    print("[ 3/3 ] 渲染模型图片 ...")
    img_path = output_dir / "render.png"
    render_to_image(
        stl_path=str(stl_path),
        output_path=str(img_path),
        width=config["render_width"],
        height=config["render_height"],
    )
    print(f"        → 渲染图：{img_path}\n")

    print("✓ 全部完成！")
    print(f"  代码：{code_path}")
    print(f"  STEP：{step_path}")
    print(f"  渲染：{img_path}\n")

    return {
        "code":      code,
        "code_path": str(code_path),
        "step_path": str(step_path),
        "stl_path":  str(stl_path),
        "img_path":  str(img_path),
        "attempts":  attempts,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CAD Demo Pipeline")
    parser.add_argument(
        "--prompt", type=str,
        default="生成一个长100mm宽60mm高40mm、顶面中心有直径20mm贯通圆孔的长方体",
        help="自然语言建模描述"
    )
    parser.add_argument(
        "--model", type=str, choices=["openai", "local"], default="openai",
        help="LLM 后端选择"
    )
    parser.add_argument(
        "--output", type=str, default="./output",
        help="输出目录"
    )
    args = parser.parse_args()

    CONFIG["llm_backend"] = args.model
    CONFIG["output_dir"]  = args.output

    run_pipeline(args.prompt, CONFIG)
