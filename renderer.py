"""
renderer.py
-----------
STL -> PNG 渲染模块（四视角拼图）。
当前默认使用 trimesh + matplotlib 的纯 CPU 离屏渲染，
避免 OpenGL/EGL 环境导致的黑图问题。
"""

import os
from pathlib import Path

import numpy as np


def render_to_image(
    stl_path: str,
    output_path: str,
    width: int = 1024,
    height: int = 768,
) -> None:
    """
    渲染 STL 文件到 PNG 图片（四视角拼图）。
    """
    _render_matplotlib(stl_path, output_path, width, height)
    print(f"        渲染完成，输出：{output_path}")


def _render_matplotlib(
    stl_path: str,
    output_path: str,
    width: int,
    height: int,
) -> None:
    output_parent = Path(output_path).resolve().parent
    mpl_config_dir = output_parent / ".mplconfig"
    mpl_config_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(mpl_config_dir))

    import matplotlib
    matplotlib.use("Agg")

    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    import trimesh

    mesh = trimesh.load(stl_path, force="mesh")
    if mesh.is_empty:
        raise ValueError(f"STL 为空：{stl_path}")

    mesh.apply_translation(-mesh.centroid)
    max_extent = float(mesh.extents.max())
    if max_extent <= 0:
        raise ValueError(f"STL 尺寸非法：{stl_path}")
    mesh.apply_scale(1.0 / max_extent)

    views = [
        ("Isometric", 30, -45),
        ("Front", 0, -90),
        ("Side", 0, 0),
        ("Top", 90, -90),
    ]

    dpi = 100
    fig = plt.figure(figsize=(width / dpi, height / dpi), dpi=dpi, facecolor="white")
    triangles = mesh.triangles
    radius = 0.65

    for idx, (name, elev, azim) in enumerate(views, start=1):
        ax = fig.add_subplot(2, 2, idx, projection="3d")
        poly = Poly3DCollection(
            triangles,
            facecolor=(0.46, 0.63, 0.86, 0.95),
            edgecolor=(0.2, 0.2, 0.2, 0.15),
            linewidths=0.2,
            antialiased=True,
        )
        ax.add_collection3d(poly)
        ax.set_xlim(-radius, radius)
        ax.set_ylim(-radius, radius)
        ax.set_zlim(-radius, radius)
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(elev=elev, azim=azim)
        ax.set_axis_off()
        ax.set_title(name, fontsize=11, pad=8)
        ax.set_facecolor("white")

    fig.subplots_adjust(wspace=0.02, hspace=0.08)
    fig.savefig(output_path, dpi=dpi, facecolor="white")
    plt.close(fig)
