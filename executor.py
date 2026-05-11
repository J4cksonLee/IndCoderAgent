"""
executor.py
───────────
CadQuery 执行器：运行生成的代码，导出 STEP 和 STL
- 在独立子进程中运行（防止崩溃影响主进程）
- 超时控制（默认 60 秒）
- 详细错误信息返回给 LLM 纠错
"""

import subprocess
import sys
import tempfile
import os
import textwrap


def execute_and_export(
    code: str,
    step_path: str,
    stl_path: str,
    timeout: int = 60,
) -> tuple[bool, str]:
    """
    在子进程中执行 CadQuery 代码并导出文件。
    返回 (成功与否, 错误信息)
    """
    # 把用户代码 + 导出逻辑包装成完整脚本
    full_script = textwrap.dedent(f"""
import sys
import cadquery as cq

# ── 用户生成的代码 ──────────────────────
{code}
# ────────────────────────────────────────

# 检查 result 变量是否存在
if 'result' not in dir():
    print("ERROR: 代码中没有定义 result 变量", file=sys.stderr)
    sys.exit(1)

# 导出 STEP
try:
    result.export("{step_path}")
except Exception as e:
    print(f"ERROR: 导出 STEP 失败: {{e}}", file=sys.stderr)
    sys.exit(1)

# 导出 STL（用于渲染）
try:
    cq.exporters.export(result, "{stl_path}")
except Exception as e:
    print(f"ERROR: 导出 STL 失败: {{e}}", file=sys.stderr)
    sys.exit(1)

print("SUCCESS")
""")

    # 写入临时文件并在子进程中运行
    with tempfile.NamedTemporaryFile(
        suffix=".py", mode="w", delete=False, encoding="utf-8"
    ) as f:
        f.write(full_script)
        tmp_path = f.name

    try:
        proc = subprocess.run(
            [sys.executable, tmp_path],
            capture_output=True,
            text=True,
            timeout=timeout,
        )

        if proc.returncode != 0:
            # 优先返回 stderr，其次 stdout
            error = proc.stderr.strip() or proc.stdout.strip()
            return False, error

        # 检查文件是否真的生成了
        if not os.path.exists(step_path) or not os.path.exists(stl_path):
            return False, "代码运行成功但未生成输出文件，请确认 result 变量是否为有效的 CadQuery 对象"

        return True, ""

    except subprocess.TimeoutExpired:
        return False, f"执行超时（>{timeout}s），可能是网格过复杂或代码陷入死循环"

    except Exception as e:
        return False, str(e)

    finally:
        os.unlink(tmp_path)
