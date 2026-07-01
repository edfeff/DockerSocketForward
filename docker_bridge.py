import paramiko
import socket
import threading


class DockerSSHBridge:
    """SSH 隧道转发到远程 Docker Socket"""

    def __init__(
        self,
        remote_host,
        remote_user,
        remote_password,
        local_port=23750,
        docker_sock_path="/var/run/docker.sock",
        log_callback=None,
    ):
        self.remote_host = remote_host
        self.remote_user = remote_user
        self.remote_password = remote_password
        self.local_port = local_port
        self.docker_sock_path = docker_sock_path
        self.log_callback = log_callback  # 可选，用于 GUI 日志回调

        self.ssh = None
        self.server = None
        self.running = False
        self._lock = threading.Lock()
        self._listen_thread = None

    # ------------------------------------------------------------------
    # 内部工具
    # ------------------------------------------------------------------
    def _log(self, message):
        """统一日志输出：有回调则回调，否则 print"""
        if self.log_callback:
            self.log_callback(message)
        else:
            print(message)

    # ------------------------------------------------------------------
    # 启动 / 停止
    # ------------------------------------------------------------------
    def start(self):
        """启动 SSH 隧道（非阻塞 — GUI 友好）"""
        try:
            # 1. SSH 连接
            self.ssh = paramiko.SSHClient()
            self.ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            self._log(f"[+] 正在通过 SSH 连接到 {self.remote_host} ...")
            self.ssh.connect(
                self.remote_host,
                username=self.remote_user,
                password=self.remote_password,
                look_for_keys=False,
                allow_agent=False,
            )
            self._log("[+] SSH 连接成功")

            # 2. 检查远程 socat
            stdin, stdout, stderr = self.ssh.exec_command("command -v socat")
            if not stdout.read().strip():
                self._log(
                    "[-] 远程服务器缺少 socat，请先安装：apt install socat / yum install socat"
                )
                self.ssh.close()
                self.ssh = None
                return False

            # 3. 本地监听
            self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server.bind(("127.0.0.1", self.local_port))
            self.server.listen(5)

            self.running = True
            self._listen_thread = threading.Thread(
                target=self._listen_loop, daemon=True
            )
            self._listen_thread.start()

            self._log(
                f"[+] 桥接已启动: tcp://127.0.0.1:{self.local_port}"
                f" → {self.remote_host}:{self.docker_sock_path}"
            )
            return True

        except Exception as e:
            self._log(f"[-] 启动失败: {e}")
            self._cleanup()
            return False

    def stop(self):
        """停止 SSH 隧道"""
        with self._lock:
            if not self.running:
                return
            self.running = False
        self._cleanup()
        self._log("[+] 桥接已关闭")

    def _cleanup(self):
        """清理资源"""
        if self.server:
            try:
                self.server.close()
            except Exception:
                pass
            self.server = None
        if self.ssh:
            try:
                self.ssh.close()
            except Exception:
                pass
            self.ssh = None

    # ------------------------------------------------------------------
    # 内部 —— 监听 & 转发
    # ------------------------------------------------------------------
    def _listen_loop(self):
        while self.running:
            try:
                self.server.settimeout(1.0)
                client_sock, addr = self.server.accept()
                threading.Thread(
                    target=self._handle_client, args=(client_sock,), daemon=True
                ).start()
            except socket.timeout:
                continue
            except OSError:
                break

    def _handle_client(self, client_sock):
        channel = None
        try:
            transport = self.ssh.get_transport()
            if transport is None or not transport.is_active():
                self._log("[-] SSH 传输已断开")
                return

            channel = transport.open_session()
            channel.exec_command(f"socat - UNIX-CONNECT:{self.docker_sock_path}")

            def forward(src, dst):
                try:
                    while self.running:
                        data = src.recv(32768)
                        if not data:
                            break
                        dst.send(data)
                except Exception:
                    pass
                finally:
                    try:
                        src.close()
                    except Exception:
                        pass

            t1 = threading.Thread(
                target=forward, args=(client_sock, channel), daemon=True
            )
            t2 = threading.Thread(
                target=forward, args=(channel, client_sock), daemon=True
            )
            t1.start()
            t2.start()
            t1.join()
            t2.join()

        except Exception as e:
            self._log(f"[-] 桥接异常: {e}")
        finally:
            if channel:
                try:
                    channel.close()
                except Exception:
                    pass
            try:
                client_sock.close()
            except Exception:
                pass
