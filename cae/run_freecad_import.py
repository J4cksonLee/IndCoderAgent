"""
用系统上的 FreeCADCmd 调用 freecad_import_step.py（子进程包装，供纯 Python 环境使用）。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional, Tuple


def default_freecad_cmd() -> Optional[str]:
    for candidate in (
        os.environ.get("FREECAD_CMD"),
        shutil.which("FreeCADCmd"),
        "/Applications/FreeCAD.app/Contents/MacOS/FreeCADCmd",
        "/Applications/FreeCAD 1.0.app/Contents/MacOS/FreeCADCmd",
    ):
        if candidate and os.path.isfile(candidate):
            return candidate
        if candidate and shutil.which(candidate):
            return candidate
    return None


def run_import_step_to_fcstd(
    step_path: str,
    fcstd_path: str,
    freecad_cmd: Optional[str] = None,
    timeout: int = 120,
) -> Tuple[bool, str]:
    """
    无头运行 FreeCAD，将 STEP 导入并保存为 FCStd。
    """
    cmd_base = freecad_cmd or default_freecad_cmd()
    if not cmd_base:
        return False, "未找到 FreeCADCmd，请安装 FreeCAD 1.0 并设置环境变量 FREECAD_CMD"

    script = Path(__file__).resolve().parent / "freecad_import_step.py"
    if not script.is_file():
        return False, f"缺少脚本: {script}"

    env = os.environ.copy()
    env["NL2CAE_STEP"] = str(Path(step_path).resolve())
    env["NL2CAE_FCSTD"] = str(Path(fcstd_path).resolve())

    # 部分版本用环境变量更稳
    proc = subprocess.run(
        [cmd_base, "-c", str(script)],
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    if proc.returncode != 0:
        return False, out.strip() or f"FreeCADCmd 退出码 {proc.returncode}"
    if not Path(fcstd_path).is_file():
        return False, "FreeCAD 未生成 FCStd 文件\n" + out.strip()
    return True, out.strip()
