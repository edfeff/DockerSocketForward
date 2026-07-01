# 🐳 Docker Socket Forward

通过 SSH 隧道将 Windows 本地端口转发到远程 Linux 服务器的 Docker Socket，让你在 Windows 上像使用本地 Docker 一样操作远程 Docker 守护进程。

## 操作页面
![操作页面](./image.png)

## 工作原理

```
Windows 本机                     SSH 隧道                    Linux 服务器
┌──────────────┐     ┌──────────────────────────┐     ┌──────────────────┐
│ docker CLI    │ ──▶ │ 127.0.0.1:23750          │ ──▶ │ socat             │
│ DOCKER_HOST=  │     │ (paramiko socket 转发)    │     │ UNIX-CONNECT:     │
│ tcp://        │     │                          │     │ /var/run/         │
│ 127.0.0.1:   │     │                          │     │ docker.sock       │
│ 23750         │     └──────────────────────────┘     └──────────────────┘
└──────────────┘
```

1. 本机启动 TCP 监听端口（默认 `23750`）
2. 通过 paramiko 建立 SSH 连接到远程 Linux 服务器
3. 远程服务器上运行 `socat` 将 SSH 会话桥接到 `docker.sock`
4. `SSH session ↔ socat ↔ docker.sock` 双向数据转发

## 环境要求

### 本机（Windows）

- Python 3.11+
- pip 依赖：`paramiko>=5.0.0`

### 远程 Linux 服务器

- SSH 服务已开启
- **必须安装 `socat`**（程序会自动检测）

```bash
# Debian / Ubuntu
sudo apt install socat

# RHEL / CentOS
sudo yum install socat
```

## 快速开始

### 方式一：GUI（推荐）

```powershell
# 克隆项目
git clone <repo-url>
cd docker-sock-forward

# 安装依赖
pip install paramiko

# 启动 GUI
python main.py
```

界面说明：

| 区域 | 内容 |
|------|------|
| SSH 连接设置 | 服务器地址、用户名、密码（必填，无默认值） |
| 转发设置 | 本地端口（默认 23750）、Docker Socket 路径（默认 `/var/run/docker.sock`） |
| 状态指示 | 🟢 运行中 / 🟡 连接中 / 🔴 未连接 |
| 运行日志 | 深色终端风格，实时输出连接与转发日志 |

### 方式二：命令行

```python
from docker_bridge import DockerSSHBridge

bridge = DockerSSHBridge(
    remote_host="192.168.1.100",
    remote_user="root",
    remote_password="your_password",
    local_port=23750,
    docker_sock_path="/var/run/docker.sock",
)

if bridge.start():
    # 转发已启动，按 Ctrl+C 停止
    import time
    while bridge.running:
        time.sleep(0.5)
```

### 方式三：直接使用 EXE

下载 `DockerSocketForward.exe`，双击运行，无需安装 Python。

## 连接 Docker CLI

转发启动后，在 Windows 终端中设置环境变量即可使用 `docker` 命令：

```powershell
# PowerShell
$env:DOCKER_HOST = "tcp://127.0.0.1:23750"
docker ps
```

```bash
# Git Bash / WSL
export DOCKER_HOST=tcp://127.0.0.1:23750
docker ps
```

或者配合 Docker Desktop 的上下文功能持久化配置。

## 打包为 EXE

```powershell
# 安装 PyInstaller
pip install pyinstaller

# 一键打包
.\build.ps1

# 输出: dist\DockerSocketForward.exe
```

打包规格说明（`docker_forward.spec`）：

- **单文件模式** — 所有依赖合并为一个 EXE
- **GUI 模式** — 无命令行黑窗（`console=False`）
- **排除无关库** — matplotlib / numpy / pandas 等不参与打包，减小体积
- **显式隐式导入** — paramiko 密钥套件、tkinter 子模块

## 配置参考

| 参数 | 默认值 | 说明 |
|------|--------|------|
| 服务器地址 | 无 | 远程 Linux 服务器 IP 或域名 |
| 用户名 | 无 | SSH 登录用户名 |
| 密码 | 无 | SSH 登录密码 |
| 本地端口 | `23750` | Windows 本机监听端口 |
| Docker Socket | `/var/run/docker.sock` | 远程 Docker Socket 路径 |

## 注意事项

- **`socat` 必须存在** — 程序启动时会自动检测；若缺失则拒绝启动并提示安装命令
- **仅限本地绑定** — 监听地址固定为 `127.0.0.1`，不会暴露到网络
- **密码认证** — 当前使用密码认证（`look_for_keys=False`），不依赖密钥文件
- **端口冲突** — 启动前确保本地端口未被占用
- **断线不重连** — 当前版本不支持自动重连；连接断开后需手动重新启动

## 项目结构

```
docker-sock-forward/
├── docker_bridge.py       # 核心转发逻辑（SSH + socket + socat）
├── main.py                # tkinter GUI 界面
├── docker_forward.spec    # PyInstaller 打包规格
├── build.ps1              # 一键打包脚本
├── pyproject.toml         # 项目元信息与依赖
└── README.md
```
