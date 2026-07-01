# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 规格文件 —— Docker Socket Forward GUI"""

import sys
from pathlib import Path

# 项目根目录
ROOT = Path(SPECPATH)

# ── 需要强制包含的隐式导入 ──────────────────────────────────────────
# PyInstaller 有时检测不到这些
hidden_imports = [
    # paramiko 及其依赖
    "paramiko",
    "paramiko.ecdsakey",
    "paramiko.ed25519key",
    "paramiko.rsakey",
    "cryptography",
    "bcrypt",
    "nacl",
    # tkinter 全家
    "tkinter",
    "tkinter.ttk",
    "tkinter.messagebox",
    "tkinter.filedialog",
    # 标准库（通常自动检测，加在这里保底）
    "queue",
    "threading",
    "socket",
    "json",
    "logging",
]

# ── 需要排除的模块（减小体积）───────────────────────────────────────
excluded_modules = [
    "matplotlib",
    "numpy",
    "pandas",
    "scipy",
    "PIL",
    "cv2",
    "tensorflow",
    "torch",
    "pytest",
    "setuptools",
    "distutils",
]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[],
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excluded_modules,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="DockerSocketForward",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,   # ← GUI 模式，不显示命令行窗口
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,       # ← 如需图标，将 .ico 文件路径填在这里
)

# ── 清理：构建后删除临时 build 目录（保留 dist）───────────────────
# 这个逻辑由 build 脚本处理
