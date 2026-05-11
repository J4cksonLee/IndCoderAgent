"""
完整编排：自然语言 → CadQuery 代码 → STEP/STL → 预览图 →（可选）FreeCAD 导入

  NL → Python(CadQuery) → CAD 几何 → Matplotlib 预览
  → 可选：FreeCADCmd 无头导入 STEP（.FCStd），便于你在同一脚本内接 FEM / Gmsh / ccx

依赖（几何与 LLM 段）：
  pip install cadquery openai trimesh matplotlib numpy

CAE 段：本机安装 FreeCAD 1.0，并将 FreeCADCmd 加入 PATH 或设置 FREECAD_CMD。

用法：
  python pipeline_full.py --prompt "一个 50mm 立方体"
  python pipeline_full.py --prompt "..." --no-freecad    # 只做 CadQuery + 渲染
  python pipeline_full.py --prompt "..." --freecad-only  # 已有 output/model.step，只跑导入

CadQuery vs FreeCAD：
  STEP 是通用桥梁；CadQuery 导出 STEP 后由 FreeCAD 读入即可做 FEM。
  若希望全程参数树与 FEM API 一致，可把 llm_codegen 改为生成 FreeCAD Python（工作量大）。
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Optional

from demo import CONFIG, run_pipeline
from cae.run_freecad_import import run_import_step_to_fcstd


def run_full(
    prompt: str,
    config: dict,
    *,
    use_freecad: bool,
    freecad_cmd: Optional[str],
) -> dict:
    out = run_pipeline(prompt, config)
    if not use_freecad:
        return out

    step_path = Path(out["step_path"])
    fcstd_path = step_path.with_name("model.FCStd")
    print(f"\n[ 4/4 ] FreeCAD 无头导入 STEP → {fcstd_path} ...")
    ok, msg = run_import_step_to_fcstd(
        str(step_path),
        str(fcstd_path),
        freecad_cmd=freecad_cmd,
    )
    if not ok:
        print(f"        ✗ FreeCAD 阶段失败：\n{msg}\n")
        print("        几何文件仍可用：", step_path)
        sys.exit(1)
    print(f"        → FCStd：{fcstd_path}\n")
    out["fcstd_path"] = str(fcstd_path)
    print("✓ 含 FreeCAD 导入的流程完成。请在 cae/freecad_import_step.py 中接续 FEM。")
    return out


def main():
    parser = argparse.ArgumentParser(description="NL → CadQuery → CAD → 可选 FreeCAD 导入")
    parser.add_argument("--prompt", type=str, default=None, help="自然语言描述")
    parser.add_argument("--model", type=str, choices=["openai", "local"], default="openai")
    parser.add_argument("--output", type=str, default="./output")
    parser.add_argument(
        "--no-freecad",
        action="store_true",
        help="跳过 FreeCAD（仅 CadQuery + STEP/STL + 渲染）",
    )
    parser.add_argument(
        "--freecad-only",
        action="store_true",
        help="不调用 LLM；将已有 output/model.step 导入 FreeCAD",
    )
    parser.add_argument(
        "--freecad-cmd",
        type=str,
        default=os.environ.get("FREECAD_CMD"),
        help="FreeCADCmd 可执行文件路径",
    )
    args = parser.parse_args()

    cfg = dict(CONFIG)
    cfg["llm_backend"] = args.model
    cfg["output_dir"] = args.output

    if args.freecad_only:
        step = Path(args.output) / "model.step"
        if not step.is_file():
            print(f"缺少 {step}，请先运行不带 --freecad-only 的完整流程。")
            sys.exit(1)
        fcstd = step.with_name("model.FCStd")
        ok, msg = run_import_step_to_fcstd(str(step), str(fcstd), freecad_cmd=args.freecad_cmd)
        if not ok:
            print(msg)
            sys.exit(1)
        print(f"OK: {fcstd}")
        return

    prompt = args.prompt or (
        "生成一个长100mm宽60mm高40mm、顶面中心有直径20mm贯通圆孔的长方体"
    )
    run_full(
        prompt,
        cfg,
        use_freecad=not args.no_freecad,
        freecad_cmd=args.freecad_cmd,
    )


if __name__ == "__main__":
    main()
