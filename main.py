"""
Docker Socket Forward — Windows GUI
====================================
通过 SSH 隧道将本地端口转发到远程 Linux 服务器的 Docker Socket。
"""

import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from docker_bridge import DockerSSHBridge

# ── 默认值 ──────────────────────────────────────────────────────────
DEFAULT_LOCAL_PORT = 23750
DEFAULT_DOCKER_SOCK = "/var/run/docker.sock"

# ── 主题色 ──────────────────────────────────────────────────────────
COLOR_RUNNING = "#2ecc71"
COLOR_STOPPED = "#e74c3c"
COLOR_BG = "#f5f6fa"


class DockerForwardGUI:
    """主 GUI 窗口"""

    def __init__(self):
        self.bridge: DockerSSHBridge | None = None
        self._log_queue = queue.Queue()
        self._running = False  # GUI 侧运行状态（用于按钮切换）

        self.root = tk.Tk()
        self.root.title("Docker Socket Forward")
        self.root.geometry("580x560")
        self.root.minsize(520, 480)
        self.root.configure(bg=COLOR_BG)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._build_ui()
        self._poll_log_queue()  # 启动日志轮询

    # ═══════════════════════════════════════════════════════════════
    # UI 构建
    # ═══════════════════════════════════════════════════════════════
    def _build_ui(self):
        # 样式
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Title.TLabel", font=("Microsoft YaHei", 14, "bold"))
        style.configure("Section.TLabelframe", padding=10)
        style.configure("Section.TLabelframe.Label", font=("Microsoft YaHei", 10, "bold"))
        style.configure("Start.TButton", font=("Microsoft YaHei", 10, "bold"))
        style.configure("Stop.TButton", font=("Microsoft YaHei", 10, "bold"))

        # 主容器
        main_frame = tk.Frame(self.root, bg=COLOR_BG)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=16, pady=12)

        # 标题
        title = ttk.Label(
            main_frame,
            text="🐳 Docker Socket Forward",
            style="Title.TLabel",
            background=COLOR_BG,
        )
        title.pack(pady=(0, 12))

        # ── SSH 连接设置 ──────────────────────────────────────────
        ssh_frame = ttk.Labelframe(
            main_frame, text="SSH 连接设置", style="Section.TLabelframe"
        )
        ssh_frame.pack(fill=tk.X, pady=(0, 8))

        self._make_entry(ssh_frame, "服务器地址:", "_host", 0, placeholder="例: 192.168.1.100")
        self._make_entry(ssh_frame, "用户名:", "_user", 1, placeholder="例: root")
        self._make_entry(
            ssh_frame, "密码:", "_password", 2, show="•", placeholder="输入 SSH 密码"
        )

        # ── 转发设置 ──────────────────────────────────────────────
        fwd_frame = ttk.Labelframe(
            main_frame, text="转发设置", style="Section.TLabelframe"
        )
        fwd_frame.pack(fill=tk.X, pady=(0, 8))

        self._make_entry(
            fwd_frame,
            "本地端口:",
            "_local_port",
            0,
            default=str(DEFAULT_LOCAL_PORT),
        )
        self._make_entry(
            fwd_frame,
            "Docker Socket:",
            "_docker_sock",
            1,
            default=DEFAULT_DOCKER_SOCK,
        )

        # ── 状态 & 按钮 ───────────────────────────────────────────
        control_bar = tk.Frame(main_frame, bg=COLOR_BG)
        control_bar.pack(fill=tk.X, pady=(0, 8))

        # 状态指示灯
        status_frame = tk.Frame(control_bar, bg=COLOR_BG)
        status_frame.pack(side=tk.LEFT)

        self._status_dot = tk.Canvas(
            status_frame,
            width=14,
            height=14,
            bg=COLOR_BG,
            highlightthickness=0,
        )
        self._status_dot.pack(side=tk.LEFT, padx=(0, 6))
        self._dot_id = self._status_dot.create_oval(
            2, 2, 12, 12, fill=COLOR_STOPPED, outline=""
        )

        self._status_label = tk.Label(
            status_frame,
            text="未连接",
            font=("Microsoft YaHei", 10),
            bg=COLOR_BG,
            fg=COLOR_STOPPED,
        )
        self._status_label.pack(side=tk.LEFT)

        # 按钮
        btn_frame = tk.Frame(control_bar, bg=COLOR_BG)
        btn_frame.pack(side=tk.RIGHT)

        self._stop_btn = ttk.Button(
            btn_frame, text="⏹ 停止", style="Stop.TButton", command=self._stop_forward
        )
        self._stop_btn.pack(side=tk.RIGHT, padx=(6, 0))
        self._stop_btn.state(["disabled"])

        self._start_btn = ttk.Button(
            btn_frame, text="▶ 启动", style="Start.TButton", command=self._start_forward
        )
        self._start_btn.pack(side=tk.RIGHT)

        # ── 日志区域 ──────────────────────────────────────────────
        log_frame = ttk.Labelframe(
            main_frame, text="运行日志", style="Section.TLabelframe"
        )
        log_frame.pack(fill=tk.BOTH, expand=True)

        self._log_text = tk.Text(
            log_frame,
            height=10,
            wrap=tk.WORD,
            font=("Consolas", 9),
            bg="#2c3e50",
            fg="#ecf0f1",
            insertbackground="#ecf0f1",
            relief=tk.FLAT,
            borderwidth=0,
            state=tk.DISABLED,
        )
        self._log_text.pack(fill=tk.BOTH, expand=True)

        # 滚动条
        scrollbar = ttk.Scrollbar(self._log_text, command=self._log_text.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self._log_text.configure(yscrollcommand=scrollbar.set)

    # ── 辅助：创建带标签的输入行 ───────────────────────────────────
    def _make_entry(
        self,
        parent,
        label_text,
        attr_name,
        row,
        default="",
        show=None,
        placeholder="",
    ):
        """在 parent（Frame）中用 grid 放置 Label + Entry"""
        lbl = tk.Label(
            parent,
            text=label_text,
            font=("Microsoft YaHei", 10),
            bg=COLOR_BG,
            anchor="e",
            width=12,
        )
        lbl.grid(row=row, column=0, sticky="e", padx=(0, 8), pady=4)

        var = tk.StringVar(value=default)
        entry = ttk.Entry(parent, textvariable=var, font=("Microsoft YaHei", 10))
        if show:
            entry.configure(show=show)
        entry.grid(row=row, column=1, sticky="ew", pady=4)

        # 让输入框可拉伸
        parent.columnconfigure(1, weight=1)

        # 将变量挂到实例上方便读取
        setattr(self, attr_name, var)

        # placeholder 效果（仅当无默认值且获得焦点时）
        if placeholder and not default:

            def on_focus_in(e, e_ref=entry, ph=placeholder):
                if e_ref.get() == ph:
                    e_ref.delete(0, tk.END)
                    if show:
                        e_ref.configure(show=show)

            def on_focus_out(e, e_ref=entry, ph=placeholder):
                if not e_ref.get():
                    e_ref.delete(0, tk.END)
                    e_ref.insert(0, ph)
                    e_ref.configure(show="")

            entry.insert(0, placeholder)
            entry.configure(show="")
            entry.bind("<FocusIn>", on_focus_in)
            entry.bind("<FocusOut>", on_focus_out)

        return entry, var

    # ═══════════════════════════════════════════════════════════════
    # 启动 / 停止 逻辑
    # ═══════════════════════════════════════════════════════════════
    def _start_forward(self):
        """启动转发（工作线程中执行）"""
        host = self._host.get().strip()
        user = self._user.get().strip()
        password = self._password.get().strip()
        local_port_str = self._local_port.get().strip()
        docker_sock = self._docker_sock.get().strip()

        # 参数校验
        if not host or not user or not password:
            messagebox.showwarning("参数不完整", "请填写服务器地址、用户名和密码")
            return

        try:
            local_port = int(local_port_str)
            if not (1 <= local_port <= 65535):
                raise ValueError
        except ValueError:
            messagebox.showwarning("端口无效", "本地端口必须是 1-65535 之间的整数")
            return

        if not docker_sock:
            docker_sock = DEFAULT_DOCKER_SOCK

        # 切换按钮状态
        self._set_ui_state(starting=True)

        # 在后台线程中建立连接
        def _worker():
            bridge = DockerSSHBridge(
                remote_host=host,
                remote_user=user,
                remote_password=password,
                local_port=local_port,
                docker_sock_path=docker_sock,
                log_callback=self._enqueue_log,
            )
            success = bridge.start()
            if success:
                self.bridge = bridge
                self._running = True
                self.root.after(0, lambda: self._set_ui_state(running=True))
            else:
                self.bridge = None
                self._running = False
                self.root.after(0, lambda: self._set_ui_state(running=False))

        threading.Thread(target=_worker, daemon=True).start()

    def _stop_forward(self):
        """停止转发"""
        if self.bridge:
            # 在后台线程停止（避免阻塞 GUI）
            def _worker():
                self.bridge.stop()
                self.bridge = None

            threading.Thread(target=_worker, daemon=True).start()

        self._running = False
        self._set_ui_state(running=False)

    def _set_ui_state(self, starting=False, running=False):
        """统一管理按钮与状态指示"""
        if starting:
            self._start_btn.state(["disabled"])
            self._stop_btn.state(["disabled"])
            self._status_label.config(text="连接中…", fg="#f39c12")
            self._status_dot.itemconfig(self._dot_id, fill="#f39c12")
            return

        if running:
            self._start_btn.state(["disabled"])
            self._stop_btn.state(["!disabled"])
            self._status_label.config(text="运行中", fg=COLOR_RUNNING)
            self._status_dot.itemconfig(self._dot_id, fill=COLOR_RUNNING)
        else:
            self._start_btn.state(["!disabled"])
            self._stop_btn.state(["disabled"])
            self._status_label.config(text="未连接", fg=COLOR_STOPPED)
            self._status_dot.itemconfig(self._dot_id, fill=COLOR_STOPPED)

    # ═══════════════════════════════════════════════════════════════
    # 日志系统（线程安全）
    # ═══════════════════════════════════════════════════════════════
    def _enqueue_log(self, message):
        """工作线程调用 → 放入队列"""
        self._log_queue.put(message)

    def _poll_log_queue(self):
        """GUI 定时轮询队列，将日志写入 Text 控件"""
        while True:
            try:
                msg = self._log_queue.get_nowait()
                self._append_log(msg)
            except queue.Empty:
                break
        self.root.after(150, self._poll_log_queue)

    def _append_log(self, message):
        """在 Text 控件末尾追加一行日志"""
        self._log_text.configure(state=tk.NORMAL)
        self._log_text.insert(tk.END, message + "\n")
        self._log_text.see(tk.END)  # 自动滚动到底部
        self._log_text.configure(state=tk.DISABLED)

    # ═══════════════════════════════════════════════════════════════
    # 窗口关闭
    # ═══════════════════════════════════════════════════════════════
    def _on_close(self):
        """关闭窗口时自动停止桥接"""
        if self._running and self.bridge:
            self.bridge.stop()
        self.root.destroy()

    # ═══════════════════════════════════════════════════════════════
    # 入口
    # ═══════════════════════════════════════════════════════════════
    def run(self):
        self.root.mainloop()


# ── 程序入口 ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = DockerForwardGUI()
    app.run()
