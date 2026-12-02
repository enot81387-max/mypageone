#!/usr/bin/env python3
"""
🎮 VoxelCraft Launcher
Защищённый лаунчер с паролем, проверкой файла, мультиплеером и LAN-режимом.

Зависимости: только стандартная библиотека Python 3.7+
Запуск: python launcher.py
"""

import os
import sys
import time
import json
import socket
import secrets
import hmac
import traceback
import threading
import webbrowser
import http.server
import socketserver
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from urllib.parse import urlparse, parse_qs
from http.cookies import SimpleCookie
from html import escape as html_escape


# ============================================================
# ВАЛИДАЦИЯ ФАЙЛА ИГРЫ
# ============================================================
REQUIRED_MARKERS = ["VOXELCRAFT", "buildChunkMesh", "THREE.Fog"]


def validate_game_file(path):
    """Проверяет, что файл — действительно VoxelCraft."""
    if not os.path.isfile(path):
        return False, "Файл не найден"
    if not path.lower().endswith((".html", ".htm")):
        return False, "Файл не является HTML"
    try:
        size = os.path.getsize(path)
        if size < 5000:
            return False, "Файл слишком мал для VoxelCraft (минимум 5 КБ)"
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            head = f.read(800_000)
    except Exception as e:
        return False, f"Ошибка чтения: {e}"

    missing = [m for m in REQUIRED_MARKERS if m not in head]
    if missing:
        return False, (
            "Этот файл — не VoxelCraft.\n\n"
            "Не найдены маркеры: " + ", ".join(missing)
        )
    return True, ""


# ============================================================
# СТРАНИЦА ВХОДА (HTML)
# ============================================================
def build_login_page(error_html=""):
    css = (
        "*{margin:0;padding:0;box-sizing:border-box}"
        "html,body{height:100%}"
        "body{font-family:system-ui,-apple-system,sans-serif;"
        "background:radial-gradient(circle at 50% 40%,#1a3a5a,#050a12);"
        "display:flex;align-items:center;justify-content:center;color:#e8eef5}"
        ".card{background:rgba(22,32,44,.85);padding:40px 44px;border-radius:16px;"
        "border:1px solid rgba(79,163,255,.3);min-width:340px;"
        "box-shadow:0 20px 60px rgba(0,0,0,.6)}"
        "h1{font-size:32px;letter-spacing:3px;text-align:center;color:#4fa3ff;margin-bottom:8px}"
        ".sub{text-align:center;color:#7a8fa6;font-size:13px;margin-bottom:24px}"
        ".error{background:rgba(255,107,107,.15);border:1px solid rgba(255,107,107,.5);"
        "color:#ff9c9c;padding:10px;border-radius:8px;margin-bottom:16px;"
        "text-align:center;font-size:13px}"
        "input{width:100%;padding:13px;background:#1e2c3c;border:1px solid #2a3c50;"
        "border-radius:8px;color:#e8eef5;font-size:15px;margin-bottom:14px;"
        "outline:none;transition:border-color .15s}"
        "input:focus{border-color:#4fa3ff}"
        "button{width:100%;padding:13px;background:#4fa3ff;border:none;"
        "border-radius:8px;color:#fff;font-size:15px;font-weight:600;"
        "cursor:pointer;transition:background .15s}"
        "button:hover{background:#6bb6ff}"
    )
    return (
        '<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">'
        '<title>VoxelCraft — Вход</title>'
        '<style>' + css + '</style></head><body>'
        '<form method="POST" action="/__login" class="card" autocomplete="off">'
        '<h1>VOXELCRAFT</h1>'
        '<p class="sub">🔒 Введите пароль для доступа к игре</p>'
        + error_html +
        '<input type="password" name="password" placeholder="Пароль" required autofocus>'
        '<button type="submit">ВОЙТИ</button>'
        '</form></body></html>'
    )


# ============================================================
# HTTP-ОБРАБОТЧИК
# ============================================================
def make_handler(server):
    def _log(msg):
        try:
            server.on_log(msg)
        except Exception:
            pass
        try:
            sys.stderr.write(msg + "\n")
            sys.stderr.flush()
        except Exception:
            pass

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"

        def log_message(self, fmt, *args):
            pass  # тихий лог

        # ---------- отправка ----------
        def _send(self, code, body, ctype="text/html; charset=utf-8"):
            if isinstance(body, str):
                body = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            if body:
                self.wfile.write(body)
                self.wfile.flush()

        # ---------- проверка cookie ----------
        def _auth(self):
            try:
                h = self.headers.get("Cookie", "")
                if not h:
                    return False
                c = SimpleCookie(h)
                tok = c.get("vcsession")
                if not tok:
                    return False
                s = (server.session_token or "").encode("utf-8")
                v = tok.value.encode("utf-8") if isinstance(tok.value, str) else tok.value
                return hmac.compare_digest(v, s)
            except Exception as e:
                _log(f"[auth] {e}")
                return False

        def _login(self, err=""):
            e = f'<div class="error">{html_escape(err)}</div>' if err else ""
            self._send(200, build_login_page(e))

        def _game(self):
            with open(server.game_path, "rb") as f:
                self._send(200, f.read())

        def _api_json(self, obj, code=200):
            self._send(code, json.dumps(obj), "application/json")

        # ---------- GET ----------
        def do_GET(self):
            try:
                p = urlparse(self.path).path
                if p == "/__ping":
                    self._send(200, "pong", "text/plain; charset=utf-8")
                    return
                if not self._auth():
                    self._login()
                    return
                name = os.path.basename(server.game_path)
                if p in ("/", "/index.html", "/" + name):
                    self._game()
                else:
                    self._send(404, "Not Found", "text/plain; charset=utf-8")
            except Exception as e:
                _log(f"[GET] {e}")
                traceback.print_exc()
                try:
                    self._send(500, f"err: {e}", "text/plain; charset=utf-8")
                except Exception:
                    pass

        # ---------- POST ----------
        def do_POST(self):
            try:
                p = urlparse(self.path).path
                try:
                    n = int(self.headers.get("Content-Length", 0))
                except ValueError:
                    n = 0
                raw = self.rfile.read(n).decode("utf-8", "replace") if n else ""

                # ----- API: позиция игрока -----
                if p == "/api/update":
                    if not self._auth():
                        self._send(401, "Unauthorized", "text/plain")
                        return
                    try:
                        data = json.loads(raw) if raw else {}
                    except Exception:
                        self._api_json({"error": "bad json"}, 400)
                        return
                    try:
                        pid = data.get("pid") or None
                        new_pid, players = server.mp_update(
                            pid,
                            str(data.get("name", "Player"))[:16],
                            float(data.get("x", 0)),
                            float(data.get("y", 0)),
                            float(data.get("z", 0)),
                            float(data.get("ry", 0)),
                        )
                        self._api_json({"pid": new_pid, "players": players})
                    except Exception as e:
                        _log(f"[api/update] {e}")
                        self._api_json({"error": str(e)}, 400)
                    return

                # ----- API: выход -----
                if p == "/api/leave":
                    try:
                        data = json.loads(raw) if raw else {}
                    except Exception:
                        data = {}
                    server.mp_leave(data.get("pid"))
                    self._api_json({"ok": True})
                    return

                # ----- API: установка блока -----
                if p == "/api/block":
                    if not self._auth():
                        self._send(401, "Unauthorized", "text/plain")
                        return
                    try:
                        data = json.loads(raw) if raw else {}
                    except Exception:
                        data = {}
                    server.mp_block_set(data)
                    self._api_json({"ok": True})
                    return

                # ----- API: получить блоки -----
                if p == "/api/blocks":
                    if not self._auth():
                        self._send(401, "Unauthorized", "text/plain")
                        return
                    try:
                        data = json.loads(raw) if raw else {}
                    except Exception:
                        data = {}
                    since = int(data.get("since", 0))
                    blocks, latest = server.mp_block_get(since)
                    self._api_json({"blocks": blocks, "latest": latest})
                    return

                # ----- API: чат -----
                if p == "/api/chat":
                    if not self._auth():
                        self._send(401, "Unauthorized", "text/plain")
                        return
                    try:
                        data = json.loads(raw) if raw else {}
                    except Exception:
                        data = {}
                    if data.get("send"):
                        server.mp_chat_send(
                            data.get("pid"),
                            data.get("name", "?"),
                            data.get("text", ""),
                        )
                    since = int(data.get("since", 0))
                    msgs, latest = server.mp_chat_get(since)
                    self._api_json({"messages": msgs, "latest": latest})
                    return

                # ----- Вход -----
                if p != "/__login":
                    self._send(404, "Not Found", "text/plain")
                    return
                if not server.check_attempt():
                    wait = int(server.lock_remaining()) + 1
                    self._login(f"Слишком много попыток. Подождите {wait} сек.")
                    return
                pw = parse_qs(raw).get("password", [""])[0]
                ok, msg = server.verify_password(pw)
                if not ok:
                    self._login(msg)
                    return
                # Успех — ставим cookie
                c = SimpleCookie()
                c["vcsession"] = server.session_token
                c["vcsession"]["path"] = "/"
                c["vcsession"]["httponly"] = True
                try:
                    c["vcsession"]["samesite"] = "Strict"
                except Exception:
                    pass
                self.send_response(302)
                self.send_header("Location", "/")
                self.send_header("Set-Cookie", c.output(header="", sep="").strip())
                self.send_header("Content-Length", "0")
                self.send_header("Connection", "close")
                self.end_headers()
            except Exception as e:
                _log(f"[POST] {e}")
                traceback.print_exc()
                try:
                    self._send(500, f"err: {e}", "text/plain; charset=utf-8")
                except Exception:
                    pass

    return Handler


# ============================================================
# ИГРОВОЙ СЕРВЕР
# ============================================================
class GameServer:
    def __init__(self, on_log=None):
        self.httpd = None
        self.thread = None
        self.port = None
        self.game_path = ""
        self.password = ""
        self.session_token = ""
        self.on_log = on_log or (lambda m: None)
        self._running = False
        self._lock = threading.Lock()
        self._fail_count = 0
        self._lock_until = 0.0
        self.mp_players = {}
        self.mp_lock = threading.Lock()
        self.mp_blocks = []
        self.mp_block_lock = threading.Lock()
        self.mp_chat = []
        self.mp_chat_lock = threading.Lock()
        self.bind_host = "127.0.0.1"

    # ---------- пароль ----------
    def lock_remaining(self):
        return max(0.0, self._lock_until - time.time())

    def check_attempt(self):
        return self.lock_remaining() <= 0

    def verify_password(self, pw):
        if hmac.compare_digest(pw.encode(), self.password.encode()):
            self._fail_count = 0
            return True, ""
        self._fail_count += 1
        if self._fail_count >= 3:
            self._lock_until = time.time() + 5
            self._fail_count = 0
            return False, "Слишком много попыток. Подождите 5 секунд."
        return False, "Неверный пароль"

    # ---------- мультиплеер ----------
    def mp_update(self, pid, name, x, y, z, ry):
        now = time.time()
        with self.mp_lock:
            if pid is None or pid not in self.mp_players:
                pid = pid or secrets.token_hex(8)
            self.mp_players[pid] = {
                "id": pid, "name": name,
                "x": x, "y": y, "z": z, "ry": ry,
                "last": now,
            }
            dead = [k for k, v in self.mp_players.items() if now - v["last"] > 10]
            for k in dead:
                del self.mp_players[k]
            return pid, list(self.mp_players.values())

    def mp_leave(self, pid):
        if not pid:
            return
        with self.mp_lock:
            self.mp_players.pop(pid, None)

    def mp_block_set(self, data):
        with self.mp_block_lock:
            self.mp_blocks.append({
                "x": int(data.get("x", 0)),
                "y": int(data.get("y", 0)),
                "z": int(data.get("z", 0)),
                "b": int(data.get("b", 0)),
                "t": time.time(),
            })
            if len(self.mp_blocks) > 5000:
                self.mp_blocks = self.mp_blocks[-5000:]

    def mp_block_get(self, since):
        with self.mp_block_lock:
            if not self.mp_blocks:
                return [], since
            latest = int(self.mp_blocks[-1]["t"] * 1000)
            return [b for b in self.mp_blocks if int(b["t"] * 1000) > since], latest

    def mp_chat_send(self, pid, name, text):
        if not text or len(text) > 200:
            return
        with self.mp_chat_lock:
            self.mp_chat.append({
                "pid": pid,
                "name": str(name)[:16],
                "text": str(text)[:200],
                "t": time.time(),
            })
            if len(self.mp_chat) > 200:
                self.mp_chat = self.mp_chat[-200:]

    def mp_chat_get(self, since):
        with self.mp_chat_lock:
            if not self.mp_chat:
                return [], since
            latest = int(self.mp_chat[-1]["t"] * 1000)
            return [m for m in self.mp_chat if int(m["t"] * 1000) > since], latest

    # ---------- порт ----------
    @staticmethod
    def _find_free_port(start=8000, end=9000, host="127.0.0.1"):
        for p in range(start, end):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                try:
                    s.bind((host, p))
                    return p
                except OSError:
                    continue
        raise RuntimeError(f"Нет свободного порта в {start}–{end}")

    # ---------- старт / стоп ----------
    def start(self, game_path, password, lan=False):
        with self._lock:
            if self._running:
                raise RuntimeError("Сервер уже запущен")

            self.game_path = game_path
            self.password = password
            self.session_token = secrets.token_hex(32)
            self._fail_count = 0
            self._lock_until = 0.0
            self.bind_host = "0.0.0.0" if lan else "127.0.0.1"

            with self.mp_lock:
                self.mp_players.clear()
            with self.mp_block_lock:
                self.mp_blocks.clear()
            with self.mp_chat_lock:
                self.mp_chat.clear()

            self.port = self._find_free_port(host=self.bind_host)

            class _S(socketserver.ThreadingTCPServer):
                allow_reuse_address = True
                daemon_threads = True

            self.httpd = _S((self.bind_host, self.port), make_handler(self))
            self.thread = threading.Thread(target=self._serve, daemon=True)
            self.thread.start()
            self._running = True

        self.on_log(f"🌐 Сервер: http://{self.bind_host}:{self.port}/")
        return self.port

    def _serve(self):
        try:
            self.httpd.serve_forever()
        except Exception as e:
            self.on_log(f"❌ Критическая ошибка сервера: {e}")
            traceback.print_exc()

    def stop(self):
        with self._lock:
            if not self._running:
                return
            try:
                self.httpd.shutdown()
                self.httpd.server_close()
            except Exception:
                pass
            self._running = False
            self.httpd = None
            self.thread = None
            self.session_token = ""
            with self.mp_lock:
                self.mp_players.clear()
        self.on_log("🛑 Сервер остановлен")

    @property
    def running(self):
        return self._running

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}/" if self.port else None


# ============================================================
# GUI ЛАУНЧЕРА
# ============================================================
class LauncherApp:
    BG = "#0f1620"
    BG_CARD = "#16202c"
    BG_INPUT = "#1e2c3c"
    FG_TEXT = "#e8eef5"
    FG_MUTED = "#7a8fa6"
    ACCENT = "#4fa3ff"
    ACCENT_H = "#6bb6ff"
    SUCCESS = "#5fd67a"
    DANGER = "#ff6b6b"
    LOG_BG = "#0a121b"

    def __init__(self, root):
        self.root = root
        self.server = GameServer(on_log=self.log)
        self.selected_file = None
        self._pwd_visible = False
        self._setup_window()
        self._build_ui()
        self._setup_bindings()
        self._update_buttons()

    # ---------- окно ----------
    def _setup_window(self):
        self.root.title("🎮 VoxelCraft Launcher")
        self.root.configure(bg=self.BG)
        self.root.minsize(680, 680)
        w, h = 740, 720
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _setup_bindings(self):
        self.root.bind("<Control-c>", self._on_ctrl_c)
        self.root.bind("<Control-C>", self._on_ctrl_c)

    def _on_ctrl_c(self, event=None):
        try:
            f = self.root.focus_get()
        except Exception:
            f = None
        if f is self.pwd_entry:
            return
        self._copy_password()

    # ---------- UI ----------
    def _build_ui(self):
        # --- Шапка ---
        header = tk.Frame(self.root, bg=self.BG)
        header.pack(fill="x", padx=24, pady=(20, 4))
        tk.Label(
            header, text="🎮 VOXELCRAFT", bg=self.BG, fg=self.ACCENT,
            font=("Segoe UI", 22, "bold"),
        ).pack(anchor="w")
        tk.Label(
            header, text="Защищённый лаунчер · одиночная игра и мультиплеер",
            bg=self.BG, fg=self.FG_MUTED, font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(2, 0))

        # --- Файл ---
        fc = tk.Frame(self.root, bg=self.BG_CARD)
        fc.pack(fill="x", padx=24, pady=(14, 8))
        fi = tk.Frame(fc, bg=self.BG_CARD)
        fi.pack(fill="x", padx=18, pady=14)
        tk.Label(
            fi, text="HTML-ФАЙЛ ИГРЫ", bg=self.BG_CARD, fg=self.FG_MUTED,
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")
        row = tk.Frame(fi, bg=self.BG_CARD)
        row.pack(fill="x", pady=(6, 0))
        self.file_var = tk.StringVar(value="Файл не выбран")
        tk.Entry(
            row, textvariable=self.file_var, bg=self.BG_INPUT, fg=self.FG_TEXT,
            readonlybackground=self.BG_INPUT, relief="flat",
            font=("Segoe UI", 10), state="readonly",
        ).pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self.btn_browse = tk.Button(
            row, text="📂 Выбрать…", bg=self.ACCENT, fg="#fff",
            activebackground=self.ACCENT_H, activeforeground="#fff",
            relief="flat", font=("Segoe UI", 10, "bold"),
            cursor="hand2", padx=16, pady=6, command=self._choose_file,
        )
        self.btn_browse.pack(side="left")

        # --- Пароль ---
        pc = tk.Frame(self.root, bg=self.BG_CARD)
        pc.pack(fill="x", padx=24, pady=(0, 8))
        pi = tk.Frame(pc, bg=self.BG_CARD)
        pi.pack(fill="x", padx=18, pady=14)
        tk.Label(
            pi, text="ПАРОЛЬ ДОСТУПА", bg=self.BG_CARD, fg=self.FG_MUTED,
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")
        prow = tk.Frame(pi, bg=self.BG_CARD)
        prow.pack(fill="x", pady=(6, 0))
        self.pwd_var = tk.StringVar(value=self._gen_pwd())
        self.pwd_entry = tk.Entry(
            prow, textvariable=self.pwd_var, bg=self.BG_INPUT, fg=self.FG_TEXT,
            insertbackground=self.FG_TEXT, relief="flat",
            font=("Consolas", 11), show="●",
        )
        self.pwd_entry.pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 6))

        self.btn_toggle = tk.Button(
            prow, text="👁", bg=self.BG_INPUT, fg=self.FG_TEXT,
            activebackground="#2a3c50", activeforeground=self.ACCENT,
            relief="flat", font=("Segoe UI", 11), cursor="hand2",
            padx=10, pady=5, command=self._toggle_pwd,
        )
        self.btn_toggle.pack(side="left", padx=(0, 6))

        self.btn_regen = tk.Button(
            prow, text="🎲", bg=self.BG_INPUT, fg=self.FG_TEXT,
            activebackground="#2a3c50", activeforeground=self.ACCENT,
            relief="flat", font=("Segoe UI", 11), cursor="hand2",
            padx=10, pady=5, command=self._regen_pwd,
        )
        self.btn_regen.pack(side="left", padx=(0, 6))

        self.btn_copy = tk.Button(
            prow, text="📋", bg=self.BG_INPUT, fg=self.FG_TEXT,
            activebackground="#2a3c50", activeforeground=self.ACCENT,
            relief="flat", font=("Segoe UI", 11), cursor="hand2",
            padx=10, pady=5, command=self._copy_password,
        )
        self.btn_copy.pack(side="left")

        tk.Label(
            pi, text="Ctrl+C — скопировать пароль", bg=self.BG_CARD,
            fg=self.FG_MUTED, font=("Segoe UI", 8),
        ).pack(anchor="w", pady=(6, 0))

        # --- LAN-режим ---
        lan_row = tk.Frame(self.root, bg=self.BG)
        lan_row.pack(fill="x", padx=28, pady=(0, 4))
        self.lan_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            lan_row, text="🌐 LAN-режим (играть по сети с друзьями)",
            variable=self.lan_var, bg=self.BG, fg=self.FG_TEXT,
            selectcolor=self.BG_INPUT, activebackground=self.BG,
            activeforeground=self.ACCENT, font=("Segoe UI", 10),
        ).pack(anchor="w")

        # --- Статус ---
        self.status_var = tk.StringVar(value="●  Ожидание")
        self.status_label = tk.Label(
            self.root, textvariable=self.status_var, bg=self.BG,
            fg=self.FG_MUTED, font=("Segoe UI", 10, "bold"),
        )
        self.status_label.pack(anchor="w", padx=28, pady=(4, 6))

        # --- Кнопки управления ---
        br = tk.Frame(self.root, bg=self.BG)
        br.pack(fill="x", padx=24, pady=(0, 12))

        self.btn_start = tk.Button(
            br, text="▶  ЗАПУСТИТЬ", bg=self.SUCCESS, fg="#0a121b",
            activebackground="#77e690", activeforeground="#0a121b",
            relief="flat", font=("Segoe UI", 11, "bold"),
            cursor="hand2", padx=20, pady=10, command=self._start_game,
        )
        self.btn_start.pack(side="left", padx=(0, 8))

        self.btn_stop = tk.Button(
            br, text="■  ОСТАНОВИТЬ", bg=self.DANGER, fg="#fff",
            activebackground="#ff8787", activeforeground="#fff",
            relief="flat", font=("Segoe UI", 11, "bold"),
            cursor="hand2", padx=20, pady=10, command=self._stop_server,
        )
        self.btn_stop.pack(side="left", padx=(0, 8))

        self.btn_browser = tk.Button(
            br, text="🌐  Открыть", bg=self.BG_INPUT, fg=self.FG_TEXT,
            activebackground="#2a3c50", activeforeground=self.FG_TEXT,
            relief="flat", font=("Segoe UI", 10),
            cursor="hand2", padx=18, pady=10, command=self._open_browser,
        )
        self.btn_browser.pack(side="left")

        # --- Лог ---
        lf = tk.Frame(self.root, bg=self.BG_CARD)
        lf.pack(fill="both", expand=True, padx=24, pady=(0, 18))
        lh = tk.Frame(lf, bg=self.BG_CARD)
        lh.pack(fill="x", padx=14, pady=(10, 4))
        tk.Label(
            lh, text="ЖУРНАЛ", bg=self.BG_CARD, fg=self.FG_MUTED,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")
        tk.Button(
            lh, text="Очистить", bg=self.BG_CARD, fg=self.FG_MUTED,
            activebackground=self.BG_CARD, activeforeground=self.ACCENT,
            relief="flat", font=("Segoe UI", 9), cursor="hand2",
            command=self._clear_log,
        ).pack(side="right")

        lc = tk.Frame(lf, bg=self.BG_CARD)
        lc.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.log_text = tk.Text(
            lc, bg=self.LOG_BG, fg=self.FG_TEXT, insertbackground=self.FG_TEXT,
            relief="flat", font=("Consolas", 9), wrap="word",
            padx=10, pady=8, state="disabled",
            borderwidth=0, highlightthickness=0,
        )
        self.log_text.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(lc, orient="vertical", command=self.log_text.yview)
        sb.pack(side="right", fill="y")
        self.log_text.configure(yscrollcommand=sb.set)

        self.log("Готово. Выбери файл VoxelCraft, задай пароль и жми «ЗАПУСТИТЬ».")

    # ---------- пароль ----------
    @staticmethod
    def _gen_pwd():
        return secrets.token_urlsafe(9)

    def _toggle_pwd(self):
        self._pwd_visible = not self._pwd_visible
        self.pwd_entry.configure(show="" if self._pwd_visible else "●")
        self.btn_toggle.configure(text="🙈" if self._pwd_visible else "👁")

    def _regen_pwd(self):
        self.pwd_var.set(self._gen_pwd())
        self.log("🎲 Пароль обновлён.")

    def _copy_password(self):
        pw = self.pwd_var.get().strip()
        if not pw:
            self.log("⚠ Поле пустое.")
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(pw)
            self.root.update()
            self.log("📋 Пароль скопирован в буфер обмена.")
            self.btn_copy.configure(text="✓", fg=self.SUCCESS)
            self.root.after(
                1000,
                lambda: self.btn_copy.configure(text="📋", fg=self.FG_TEXT),
            )
        except tk.TclError as e:
            self.log(f"❌ Не удалось скопировать: {e}")

    # ---------- файл ----------
    def _choose_file(self):
        path = filedialog.askopenfilename(
            title="Выберите HTML-файл VoxelCraft",
            filetypes=[("HTML файлы", "*.html *.htm"), ("Все файлы", "*.*")],
        )
        if not path:
            return
        ok, err = validate_game_file(path)
        if not ok:
            messagebox.showerror("Файл отклонён", err)
            self.log(f"⛔ Отклонён: {os.path.basename(path)}")
            self.log(f"   Причина: {err}")
            return
        self.selected_file = path
        self.file_var.set(path)
        self.log(f"✅ Файл принят: {os.path.basename(path)}")
        self._update_buttons()

    # ---------- старт / стоп ----------
    def _start_game(self):
        if not self.selected_file:
            messagebox.showwarning("Нет файла", "Сначала выбери HTML-файл игры.")
            return
        ok, err = validate_game_file(self.selected_file)
        if not ok:
            messagebox.showerror("Файл больше не валиден", err)
            self.selected_file = None
            self.file_var.set("Файл не выбран")
            self._update_buttons()
            return
        pw = self.pwd_var.get().strip()
        if len(pw) < 4:
            messagebox.showwarning("Слабый пароль", "Пароль должен быть не короче 4 символов.")
            return
        if self.server.running:
            return
        try:
            port = self.server.start(self.selected_file, pw, lan=self.lan_var.get())
        except Exception as e:
            self.log(f"❌ {e}")
            messagebox.showerror("Ошибка сервера", str(e))
            return

        host = "0.0.0.0" if self.lan_var.get() else "127.0.0.1"
        url = f"http://{host}:{port}/"
        self.status_var.set(f"●  Защищено · {url}")
        self.status_label.configure(fg=self.SUCCESS)
        self.log(f"🔒 Пароль задан (длина {len(pw)})")
        if self.lan_var.get():
            self.log(f"🌐 LAN-режим — друзья подключаются по IP этого ПК (порт {port})")
        self.root.after(400, lambda: webbrowser.open(f"http://127.0.0.1:{port}/"))
        self._update_buttons()

    def _stop_server(self):
        if not self.server.running:
            return
        self.server.stop()
        self.status_var.set("●  Ожидание")
        self.status_label.configure(fg=self.FG_MUTED)
        self._update_buttons()

    def _open_browser(self):
        if not self.server.running:
            messagebox.showinfo("Сервер не запущен", "Сначала нажми «ЗАПУСТИТЬ».")
            return
        self.log(f"🌐 Открываю {self.server.url}")
        webbrowser.open(self.server.url)

    # ---------- утилиты ----------
    def _clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def log(self, msg):
        def _append():
            self.log_text.configure(state="normal")
            self.log_text.insert("end", f"[{time.strftime('%H:%M:%S')}] {msg}\n")
            self.log_text.see("end")
            self.log_text.configure(state="disabled")
        self.root.after(0, _append)

    def _update_buttons(self):
        has_file = bool(self.selected_file)
        running = self.server.running

        if has_file and not running:
            self.btn_start.configure(state="normal", bg=self.SUCCESS, cursor="hand2")
        else:
            self.btn_start.configure(state="disabled", bg="#2a3a2d", cursor="arrow")

        if running:
            self.btn_stop.configure(state="normal", bg=self.DANGER, cursor="hand2")
            self.btn_browser.configure(state="normal", cursor="hand2")
        else:
            self.btn_stop.configure(state="disabled", bg="#3a2525", cursor="arrow")
            self.btn_browser.configure(state="disabled", cursor="arrow")

        st = "disabled" if running else "normal"
        for b in (self.btn_browse, self.pwd_entry, self.btn_regen, self.btn_toggle):
            try:
                b.configure(state=st)
            except Exception:
                pass
        try:
            self.btn_copy.configure(state="normal", cursor="hand2")
        except Exception:
            pass

    def _on_close(self):
        if self.server.running:
            if not messagebox.askyesno("Выход", "Сервер работает. Остановить и выйти?"):
                return
            self.server.stop()
        self.root.destroy()


# ============================================================
# ЗАПУСК
# ============================================================
def main():
    root = tk.Tk()
    try:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Vertical.TScrollbar",
            background=LauncherApp.BG_INPUT,
            troughcolor=LauncherApp.LOG_BG,
            bordercolor=LauncherApp.LOG_BG,
            arrowcolor=LauncherApp.FG_MUTED,
        )
    except Exception:
        pass
    LauncherApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
