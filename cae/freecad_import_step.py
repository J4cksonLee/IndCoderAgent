"""
在 FreeCAD 无头环境下加载 CadQuery 导出的 STEP，并保存 .FCStd。

运行方式（由 pipeline_full 自动调用，也可手动）：

  FreeCADCmd -c cae/freecad_import_step.py -- /path/to/model.step /path/to/out.FCStd

若你的 FreeCAD 版本不支持 `--` 传参，可设置环境变量：
  NL2CAE_STEP=/path/to/model.step NL2CAE_FCSTD=/path/to/out.FCStd FreeCADCmd -c cae/freecad_import_step.py

后续在此脚本中接续：FEM 分析对象、Gmsh 网格、导出 CalculiX .inp 等。
"""
import os
import sys


def _paths_from_argv_or_env():
    step = os.environ.get("NL2CAE_STEP")
    fcstd = os.environ.get("NL2CAE_FCSTD")
    # FreeCADCmd 常见: ... script.py -- step fcstd
    if "--" in sys.argv:
        i = sys.argv.index("--")
        rest = sys.argv[i + 1 :]
        if len(rest) >= 1:
            step = rest[0]
        if len(rest) >= 2:
            fcstd = rest[1]
    elif len(sys.argv) >= 3:
        step = sys.argv[1]
        fcstd = sys.argv[2]
    return step, fcstd


def main():
    step_path, fcstd_path = _paths_from_argv_or_env()
    if not step_path or not os.path.isfile(step_path):
        print(f"ERROR: STEP 不存在: {step_path!r}", file=sys.stderr)
        sys.exit(1)
    if not fcstd_path:
        print("ERROR: 未指定输出 FCStd 路径 (NL2CAE_FCSTD 或第二个参数)", file=sys.stderr)
        sys.exit(1)

    import FreeCAD as App
    import Part

    doc = App.newDocument("NL2CAE_Import")
    shape = Part.Shape()
    shape.read(step_path)
    feat = doc.addObject("Part::Feature", "ImportedSolid")
    feat.Shape = shape
    doc.recompute()

    # ── TODO: 在此处添加 FEM ─────────────────────────────────
    # import Fem
    # 创建分析、材料、边界条件；Gmsh 剖分；写出 CalculiX .inp 等。
    # 具体取决于你的 FreeCAD 1.0 FEM 工作流与版本 API。
    # ─────────────────────────────────────────────────────────

    os.makedirs(os.path.dirname(os.path.abspath(fcstd_path)) or ".", exist_ok=True)
    doc.saveAs(fcstd_path)
    App.closeDocument(doc.Name)
    print(f"OK: 已写入 {fcstd_path}")


if __name__ == "__main__":
    main()
