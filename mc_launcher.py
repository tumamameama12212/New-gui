#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Minecraft Launcher Offline v3.5 - Python + Tkinter
UI moderna rediseñada con tema oscuro profesional.
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, filedialog
import urllib.request
import urllib.error
import json
import os
import sys
import subprocess
import threading
import platform
import zipfile
import shutil
import hashlib
import base64
import time
from pathlib import Path
from datetime import datetime
from PIL import Image, ImageTk
import io

# ============================================================
# CONFIGURACION
# ============================================================
LAUNCHER_DIR = Path.home() / ".mc_launcher_py"
MINECRAFT_DIR = LAUNCHER_DIR / ".minecraft"
VERSIONS_DIR = MINECRAFT_DIR / "versions"
LIBS_DIR = MINECRAFT_DIR / "libraries"
ASSETS_DIR = MINECRAFT_DIR / "assets"
NATIVES_DIR = LAUNCHER_DIR / "natives"
MODS_DIR = MINECRAFT_DIR / "mods"
SKINS_DIR = LAUNCHER_DIR / "skins"
LOG_FILE = LAUNCHER_DIR / "launcher.log"

MOJANG_VERSIONS_URL = "https://piston-meta.mojang.com/mc/game/version_manifest.json"
MOJANG_RESOURCES = "https://resources.download.minecraft.net"
FABRIC_MAVEN = "https://meta.fabricmc.net"

# ============================================================
# COLORES DEL TEMA
# ============================================================
BG_DARK      = "#0f0f1a"
BG_CARD      = "#16162a"
BG_INPUT     = "#1e1e3a"
BORDER       = "#2a2a4a"
TEXT_PRIMARY = "#e0e0ff"
TEXT_SECOND  = "#9ca3af"
ACCENT_GREEN = "#22c55e"
ACCENT_BLUE  = "#3b82f6"
ACCENT_AMBER = "#f59e0b"
ACCENT_PURPLE= "#8b5cf6"
ACCENT_RED   = "#ef4444"

# ============================================================
# UTILIDADES
# ============================================================
def ensure_dir(path: Path):
    path.mkdir(parents=True, exist_ok=True)

def download_file(url: str, dest: Path, progress_callback=None, chunk_size=8192, timeout=60):
    ensure_dir(dest.parent)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MCLauncher/3.6"})
        with urllib.request.urlopen(req, timeout=timeout) as response:
            total = int(response.headers.get("Content-Length", 0))
            downloaded = 0
            with open(dest, "wb") as f:
                while True:
                    chunk = response.read(chunk_size)
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded += len(chunk)
                    if progress_callback and total > 0:
                        progress_callback(downloaded, total)
        return True
    except Exception as e:
        print(f"ERROR descargando {url}: {e}")
        return False

def download_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "MCLauncher/3.6"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))

def generate_offline_uuid(username: str) -> str:
    data = ("OfflinePlayer:" + username).encode("utf-8")
    md5 = hashlib.md5(data).digest()
    md5 = bytearray(md5)
    md5[6] = (md5[6] & 0x0f) | 0x30
    md5[8] = (md5[8] & 0x3f) | 0x80
    uuid_hex = md5.hex()
    return f"{uuid_hex[:8]}-{uuid_hex[8:12]}-{uuid_hex[12:16]}-{uuid_hex[16:20]}-{uuid_hex[20:32]}"

def find_java():
    java_cmd = "java"
    if platform.system().lower() == "windows":
        common_paths = [
            r"C:\Program Files\Java",
            r"C:\Program Files\Eclipse Adoptium",
            r"C:\Program Files\BellSoft",
            r"C:\Program Files\Amazon Corretto",
            r"C:\Program Files\Microsoft",
            r"C:\Program Files (x86)\Java",
        ]
        for base in common_paths:
            if os.path.exists(base):
                for root, dirs, files in os.walk(base):
                    if "java.exe" in files:
                        return os.path.join(root, "java.exe")
    else:
        try:
            result = subprocess.run(["which", "java"], capture_output=True, text=True)
            if result.returncode == 0:
                return result.stdout.strip()
        except:
            pass
    return java_cmd

def get_java_version(java_path: str) -> str:
    try:
        result = subprocess.run([java_path, "-version"], capture_output=True, text=True)
        output = result.stderr or result.stdout
        return output.split("\n")[0]
    except Exception as e:
        return f"Error: {e}"

def open_folder(path: Path):
    if platform.system().lower() == "windows":
        os.startfile(str(path))
    elif platform.system().lower() == "darwin":
        subprocess.run(["open", str(path)])
    else:
        subprocess.run(["xdg-open", str(path)])

# ============================================================
# LOGGING
# ============================================================
class Logger:
    def __init__(self, file_path: Path):
        self.file_path = file_path
        ensure_dir(file_path.parent)
        with open(file_path, "a", encoding="utf-8") as f:
            f.write("\n" + "="*60 + "\n")
            f.write(f"[{datetime.now()}] Launcher v3.6 iniciado\n")
            f.write("="*60 + "\n")

    def write(self, msg: str):
        line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
        with open(self.file_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        print(line)

logger = Logger(LOG_FILE)

# ============================================================
# SKIN MANAGER
# ============================================================
class SkinManager:
    def __init__(self, app):
        self.app = app

    def get_uuid_from_username(self, username: str) -> str:
        url = f"https://api.mojang.com/users/profiles/minecraft/{username}"
        try:
            data = download_json(url)
            return data.get("id", "")
        except Exception as e:
            raise RuntimeError(f"No se encontro el jugador '{username}' en Mojang.")

    def get_skin_url_from_uuid(self, uuid: str) -> str:
        url = f"https://sessionserver.mojang.com/session/minecraft/profile/{uuid}"
        try:
            data = download_json(url)
            properties = data.get("properties", [])
            for prop in properties:
                if prop.get("name") == "textures":
                    textures_json = base64.b64decode(prop.get("value", "")).decode("utf-8")
                    textures = json.loads(textures_json)
                    skin_url = textures.get("textures", {}).get("SKIN", {}).get("url", "")
                    if skin_url:
                        return skin_url
            raise RuntimeError("El jugador no tiene skin personalizada")
        except Exception as e:
            raise RuntimeError(f"Error obteniendo skin: {e}")

    def download_skin(self, premium_username: str, dest_path: Path) -> bool:
        self.app.log(f"Buscando UUID de '{premium_username}'...")
        uuid = self.get_uuid_from_username(premium_username)
        self.app.log(f"UUID encontrado: {uuid}")
        self.app.log(f"Obteniendo URL de skin...")
        skin_url = self.get_skin_url_from_uuid(uuid)
        self.app.log(f"URL de skin: {skin_url}")
        self.app.set_status("Descargando skin...")
        if download_file(skin_url, dest_path):
            self.app.log(f"Skin guardada en: {dest_path}")
            return True
        return False

    def inject_skin_into_jar(self, jar_path: Path, skin_path: Path):
        self.app.log("Inyectando skin en client.jar...")
        backup_path = jar_path.with_suffix(".jar.backup")
        if not backup_path.exists():
            shutil.copy2(str(jar_path), str(backup_path))
            self.app.log("Backup del client.jar creado")
        skin_paths = [
            "assets/minecraft/textures/entity/steve.png",
            "assets/minecraft/textures/entity/alex.png",
        ]
        temp_dir = LAUNCHER_DIR / "temp_jar"
        ensure_dir(temp_dir)
        with zipfile.ZipFile(jar_path, "r") as zf:
            zf.extractall(temp_dir)
        injected = False
        for sp in skin_paths:
            target = temp_dir / sp
            if target.parent.exists():
                shutil.copy2(str(skin_path), str(target))
                self.app.log(f"Skin inyectada en: {sp}")
                injected = True
        if not injected:
            target_dir = temp_dir / "assets" / "minecraft" / "textures" / "entity"
            ensure_dir(target_dir)
            shutil.copy2(str(skin_path), str(target_dir / "steve.png"))
            self.app.log("Skin inyectada en assets/minecraft/textures/entity/steve.png")
        new_jar = jar_path.with_suffix(".jar.new")
        with zipfile.ZipFile(new_jar, "w", zipfile.ZIP_DEFLATED) as zf:
            for root, dirs, files in os.walk(temp_dir):
                for file in files:
                    file_path = Path(root) / file
                    arcname = str(file_path.relative_to(temp_dir))
                    zf.write(file_path, arcname)
        jar_path.unlink()
        shutil.move(str(new_jar), str(jar_path))
        shutil.rmtree(temp_dir, ignore_errors=True)
        self.app.log("Skin inyectada correctamente")
        return True

# ============================================================
# FORGE / FABRIC UTILS
# ============================================================
class ModloaderManager:
    def __init__(self, app):
        self.app = app

    def get_forge_versions(self, mc_version: str) -> list:
        try:
            url = "https://files.minecraftforge.net/net/minecraftforge/forge/maven-metadata.json"
            data = download_json(url)
            versions = []
            for full_version in data.get("versioning", {}).get("versions", []):
                if full_version.startswith(mc_version + "-"):
                    versions.append(full_version)
            return versions[:10]
        except Exception as e:
            logger.write(f"Error obteniendo versiones Forge: {e}")
            return []

    def get_fabric_versions(self, mc_version: str) -> list:
        try:
            url = f"{FABRIC_MAVEN}/v2/versions/loader/{mc_version}"
            data = download_json(url)
            versions = [v["loader"]["version"] for v in data[:10]]
            return versions
        except Exception as e:
            logger.write(f"Error obteniendo versiones Fabric: {e}")
            return []

    def install_forge(self, mc_version: str, forge_version: str = None) -> bool:
        if not forge_version:
            versions = self.get_forge_versions(mc_version)
            if not versions:
                raise RuntimeError(f"No se encontraron versiones de Forge para {mc_version}")
            forge_version = versions[0]
        self.app.log(f"Instalando Forge {forge_version}...")
        forge_dir = VERSIONS_DIR / forge_version
        if (forge_dir / f"{forge_version}.json").exists():
            self.app.log(f"Forge {forge_version} ya instalado")
            return True
        installer_url = f"https://maven.minecraftforge.net/net/minecraftforge/forge/{forge_version}/forge-{forge_version}-installer.jar"
        installer_path = LAUNCHER_DIR / "forge-installer.jar"
        self.app.set_status("Descargando installer de Forge...")
        if not download_file(installer_url, installer_path):
            raise RuntimeError("No se pudo descargar el installer de Forge")
        self.app.set_status("Ejecutando installer de Forge...")
        cmd = [self.app.java_path, "-jar", str(installer_path), "--installClient", str(MINECRAFT_DIR)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            logger.write(f"Forge installer error: {result.stderr}")
            raise RuntimeError(f"El installer de Forge fallo: {result.stderr[:200]}")
        installer_path.unlink(missing_ok=True)
        self.app.log(f"Forge {forge_version} instalado correctamente")
        return True

    def install_fabric(self, mc_version: str, loader_version: str = None) -> bool:
        if not loader_version:
            versions = self.get_fabric_versions(mc_version)
            if not versions:
                raise RuntimeError(f"No se encontraron versiones de Fabric para {mc_version}")
            loader_version = versions[0]
        fabric_version_id = f"fabric-loader-{loader_version}-{mc_version}"
        fabric_dir = VERSIONS_DIR / fabric_version_id
        if (fabric_dir / f"{fabric_version_id}.json").exists():
            self.app.log(f"Fabric {loader_version} ya instalado")
            return True
        self.app.log(f"Instalando Fabric {loader_version} para {mc_version}...")
        profile_url = f"{FABRIC_MAVEN}/v2/versions/loader/{mc_version}/{loader_version}/profile/json"
        profile_path = fabric_dir / f"{fabric_version_id}.json"
        ensure_dir(fabric_dir)
        self.app.set_status("Descargando perfil de Fabric...")
        if not download_file(profile_url, profile_path):
            raise RuntimeError("No se pudo descargar el perfil de Fabric")
        with open(profile_path, "r", encoding="utf-8") as f:
            profile_data = json.load(f)
        libs = profile_data.get("libraries", [])
        self.app.log(f"Descargando {len(libs)} librerias de Fabric...")
        for lib in libs:
            artifact = lib.get("downloads", {}).get("artifact")
            if artifact:
                lib_path = LIBS_DIR / artifact["path"]
                if not lib_path.exists():
                    download_file(artifact["url"], lib_path)
        self.app.log(f"Fabric {loader_version} instalado correctamente")
        return True

    def get_forge_profile_name(self, mc_version: str) -> str:
        try:
            versions = self.get_forge_versions(mc_version)
            if versions:
                return versions[0]
        except:
            pass
        return None

    def get_fabric_profile_name(self, mc_version: str) -> str:
        try:
            versions = self.get_fabric_versions(mc_version)
            if versions:
                return f"fabric-loader-{versions[0]}-{mc_version}"
        except:
            pass
        return None

# ============================================================
# WIDGETS PERSONALIZADOS
# ============================================================
class CardFrame(tk.Frame):
    def __init__(self, parent, title=None, **kwargs):
        super().__init__(parent, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, **kwargs)
        self.configure(padx=16, pady=14)
        if title:
            tk.Label(self, text=title, font=("Segoe UI", 9, "bold"), bg=BG_CARD, fg=TEXT_SECOND).pack(anchor="w", pady=(0, 10))

class StyledEntry(tk.Entry):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, font=("Segoe UI", 11), bg=BG_INPUT, fg=TEXT_PRIMARY,
                         insertbackground=TEXT_PRIMARY, relief=tk.FLAT, highlightbackground=BORDER,
                         highlightthickness=1, **kwargs)

class StyledCombo(ttk.Combobox):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, font=("Segoe UI", 11), state="readonly", **kwargs)
        self.configure(height=8)

class StyledButton(tk.Button):
    def __init__(self, parent, text, bg_color, fg_color, command=None, **kwargs):
        super().__init__(parent, text=text, font=("Segoe UI", 10, "bold"), bg=bg_color, fg=fg_color,
                          activebackground=bg_color, activeforeground=fg_color, relief=tk.FLAT,
                          cursor="hand2", command=command, **kwargs)
        self.bind("<Enter>", lambda e: self.configure(bg=self._lighten(bg_color)))
        self.bind("<Leave>", lambda e: self.configure(bg=bg_color))

    def _lighten(self, color):
        # Simple lightening for hover effect
        return {"#22c55e": "#34d399", "#3b82f6": "#60a5fa", "#f59e0b": "#fbbf24",
                "#8b5cf6": "#a78bfa", "#ef4444": "#f87171"}.get(color, color)

# ============================================================
# CLASE PRINCIPAL
# ============================================================
class MinecraftLauncherApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Minecraft Launcher")
        self.root.geometry("580x720")
        self.root.configure(bg=BG_DARK)
        self.root.resizable(False, False)

        self.versions = []
        self.latest_release = ""
        self.latest_snapshot = ""
        self.java_path = find_java()
        self.modloader_mgr = ModloaderManager(self)
        self.skin_mgr = SkinManager(self)
        self.current_skin_path = None

        self.setup_ui()
        self.check_java()
        self.load_versions()

    def setup_ui(self):
        # Scrollable canvas for the whole app
        canvas = tk.Canvas(self.root, bg=BG_DARK, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.root, orient="vertical", command=canvas.yview)
        self.main_frame = tk.Frame(canvas, bg=BG_DARK, padx=24, pady=20)
        self.main_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.main_frame, anchor="nw", width=580)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # HEADER
        header = tk.Frame(self.main_frame, bg=BG_DARK)
        header.pack(fill=tk.X, pady=(0, 16))
        icon_lbl = tk.Label(header, text="🎮", font=("Segoe UI", 28), bg=BG_DARK, fg=ACCENT_GREEN)
        icon_lbl.pack(side=tk.LEFT)
        title_frame = tk.Frame(header, bg=BG_DARK, padx=12)
        title_frame.pack(side=tk.LEFT)
        tk.Label(title_frame, text="MINECRAFT LAUNCHER", font=("Segoe UI", 18, "bold"),
                 bg=BG_DARK, fg=TEXT_PRIMARY).pack(anchor="w")
        self.lbl_version_info = tk.Label(title_frame, text="Cargando...", font=("Segoe UI", 9),
                                          bg=BG_DARK, fg=TEXT_SECOND)
        self.lbl_version_info.pack(anchor="w")

        # STATUS BAR
        status_card = CardFrame(self.main_frame)
        status_card.pack(fill=tk.X, pady=(0, 12))
        self.lbl_java_status = tk.Label(status_card, text="● Buscando Java...", font=("Segoe UI", 10, "bold"),
                                         bg=BG_CARD, fg=ACCENT_RED)
        self.lbl_java_status.pack(anchor="w")

        # CONFIG CARD
        config_card = CardFrame(self.main_frame, title="⚙️ CONFIGURACION")
        config_card.pack(fill=tk.X, pady=(0, 12))

        # Grid de 2 columnas
        grid = tk.Frame(config_card, bg=BG_CARD)
        grid.pack(fill=tk.X)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        # Usuario
        self._make_label(grid, 0, 0, "USUARIO")
        self.entry_user = StyledEntry(grid)
        self.entry_user.grid(row=1, column=0, sticky="ew", padx=(0, 6), pady=(0, 10))
        self.entry_user.insert(0, "Player")

        # Version
        self._make_label(grid, 0, 1, "VERSION")
        self.combo_version = StyledCombo(grid)
        self.combo_version.grid(row=1, column=1, sticky="ew", padx=(6, 0), pady=(0, 10))
        self.combo_version.bind("<<ComboboxSelected>>", self.on_version_change)

        # Modloader
        self._make_label(grid, 2, 0, "MODLOADER")
        self.combo_modloader = StyledCombo(grid, values=["Vanilla", "Forge", "Fabric"])
        self.combo_modloader.set("Vanilla")
        self.combo_modloader.grid(row=3, column=0, sticky="ew", padx=(0, 6), pady=(0, 10))
        self.combo_modloader.bind("<<ComboboxSelected>>", self.on_modloader_change)

        # RAM
        self._make_label(grid, 2, 1, "RAM")
        self.combo_ram = StyledCombo(grid, values=["1", "2", "3", "4", "6", "8"])
        self.combo_ram.set("4")
        self.combo_ram.grid(row=3, column=1, sticky="ew", padx=(6, 0), pady=(0, 10))

        # Version personalizada
        self.chk_custom_var = tk.BooleanVar(value=False)
        self.chk_custom = tk.Checkbutton(config_card, text="Usar version personalizada", font=("Segoe UI", 9),
                                          bg=BG_CARD, fg=TEXT_SECOND, selectcolor=BG_INPUT,
                                          activebackground=BG_CARD, activeforeground=TEXT_PRIMARY,
                                          variable=self.chk_custom_var, command=self.toggle_custom)
        self.chk_custom.pack(anchor="w", pady=(4, 0))
        self.entry_custom = StyledEntry(config_card)
        self.entry_custom.pack(fill=tk.X, pady=(6, 0))
        self.entry_custom.config(state=tk.DISABLED)

        self.lbl_modloader_status = tk.Label(config_card, text="", font=("Segoe UI", 9),
                                                bg=BG_CARD, fg=TEXT_SECOND)
        self.lbl_modloader_status.pack(anchor="w", pady=(8, 0))

        # SKIN CARD
        skin_card = CardFrame(self.main_frame, title="🎨 SKIN PERSONALIZADA")
        skin_card.pack(fill=tk.X, pady=(0, 12))

        skin_row = tk.Frame(skin_card, bg=BG_CARD)
        skin_row.pack(fill=tk.X)

        # Preview de skin
        self.skin_preview = tk.Label(skin_row, text="👤", font=("Segoe UI", 32), bg=BG_INPUT,
                                      fg=TEXT_SECOND, width=4, height=2, relief=tk.FLAT)
        self.skin_preview.pack(side=tk.LEFT, padx=(0, 12))

        skin_right = tk.Frame(skin_row, bg=BG_CARD)
        skin_right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._make_label(skin_right, 0, 0, "JUGADOR PREMIUM", parent=skin_right)
        self.entry_skin = StyledEntry(skin_right)
        self.entry_skin.pack(fill=tk.X, pady=(0, 8))

        skin_btns = tk.Frame(skin_right, bg=BG_CARD)
        skin_btns.pack(fill=tk.X)
        self.btn_download_skin = StyledButton(skin_btns, "⬇ Descargar", ACCENT_AMBER, BG_DARK,
                                               command=self.on_download_skin)
        self.btn_download_skin.pack(side=tk.LEFT, padx=(0, 4), ipady=4, ipadx=6)
        self.btn_import_skin = StyledButton(skin_btns, "📂 Importar", ACCENT_BLUE, "#fff",
                                             command=self.on_import_skin)
        self.btn_import_skin.pack(side=tk.LEFT, padx=(0, 4), ipady=4, ipadx=6)
        self.btn_inject_skin = StyledButton(skin_btns, "🎮 Aplicar", ACCENT_PURPLE, "#fff",
                                             command=self.on_inject_skin)
        self.btn_inject_skin.pack(side=tk.LEFT, ipady=4, ipadx=6)

        self.lbl_skin_status = tk.Label(skin_card, text="", font=("Segoe UI", 9),
                                         bg=BG_CARD, fg=ACCENT_GREEN)
        self.lbl_skin_status.pack(anchor="w", pady=(10, 0))

        # PLAY BUTTON
        self.btn_play = tk.Button(self.main_frame, text="▶  JUGAR", font=("Segoe UI", 16, "bold"),
                                   bg=ACCENT_GREEN, fg=BG_DARK, activebackground="#34d399",
                                   activeforeground=BG_DARK, relief=tk.FLAT, cursor="hand2",
                                   command=self.on_play, height=1)
        self.btn_play.pack(fill=tk.X, pady=(0, 12), ipady=6)
        self.btn_play.bind("<Enter>", lambda e: self.btn_play.configure(bg="#34d399"))
        self.btn_play.bind("<Leave>", lambda e: self.btn_play.configure(bg=ACCENT_GREEN))

        # SECONDARY BUTTONS
        btn_row = tk.Frame(self.main_frame, bg=BG_DARK)
        btn_row.pack(fill=tk.X, pady=(0, 12))
        btn_row.columnconfigure(0, weight=1)
        btn_row.columnconfigure(1, weight=1)

        self.btn_mods = StyledButton(btn_row, "📁 Mods", ACCENT_BLUE, "#fff", command=self.open_mods_folder)
        self.btn_mods.grid(row=0, column=0, sticky="ew", padx=(0, 6), ipady=6)
        self.btn_debug = StyledButton(btn_row, "🔧 Debug", BG_INPUT, TEXT_PRIMARY,
                                       command=self.open_debug_folder)
        self.btn_debug.grid(row=0, column=1, sticky="ew", padx=(6, 0), ipady=6)

        # PROGRESS
        self.progress = ttk.Progressbar(self.main_frame, orient=tk.HORIZONTAL, mode="determinate",
                                         length=100)
        self.progress.pack(fill=tk.X, pady=(0, 8))
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Horizontal.TProgressbar", background=ACCENT_GREEN, troughcolor=BG_INPUT,
                        bordercolor=BG_INPUT, lightcolor=ACCENT_GREEN, darkcolor=ACCENT_GREEN)

        self.lbl_status = tk.Label(self.main_frame, text="Listo", font=("Segoe UI", 9, "bold"),
                                    bg=BG_DARK, fg=TEXT_SECOND)
        self.lbl_status.pack(anchor="w")

        # CONSOLE
        console_card = CardFrame(self.main_frame, title="📋 CONSOLA")
        console_card.pack(fill=tk.X, pady=(8, 0), expand=True)
        self.console = scrolledtext.ScrolledText(console_card, height=10, font=("Consolas", 9),
                                                  bg="#0a0a14", fg="#a5b4fc", insertbackground="#a5b4fc",
                                                  relief=tk.FLAT, state=tk.DISABLED, padx=8, pady=6)
        self.console.pack(fill=tk.BOTH, expand=True)

    def _make_label(self, parent, row, col, text, parent_grid=None):
        target = parent_grid if parent_grid else parent
        lbl = tk.Label(target, text=text, font=("Segoe UI", 8, "bold"), bg=BG_CARD, fg=TEXT_SECOND)
        if parent_grid:
            lbl.pack(anchor="w", pady=(0, 2))
        else:
            lbl.grid(row=row, column=col, sticky="w", padx=(0 if col==0 else 6, 6 if col==0 else 0), pady=(8, 2))

    def toggle_custom(self):
        if self.chk_custom_var.get():
            self.entry_custom.config(state=tk.NORMAL)
            self.combo_version.config(state=tk.DISABLED)
        else:
            self.entry_custom.config(state=tk.DISABLED)
            self.combo_version.config(state="readonly")

    def on_version_change(self, event=None):
        self.check_modloader_status()

    def on_modloader_change(self, event=None):
        self.check_modloader_status()

    def check_modloader_status(self):
        mc_version = self.get_version_id()
        modloader = self.combo_modloader.get()
        if not mc_version or modloader == "Vanilla":
            self.lbl_modloader_status.config(text="")
            return
        def task():
            try:
                if modloader == "Forge":
                    profile = self.modloader_mgr.get_forge_profile_name(mc_version)
                    if profile:
                        installed = (VERSIONS_DIR / profile / f"{profile}.json").exists()
                        status = f"● Forge {profile} {'instalado' if installed else 'no instalado — se descargara al jugar'}"
                        color = ACCENT_GREEN if installed else ACCENT_RED
                    else:
                        status = "● Forge no disponible para esta version"
                        color = ACCENT_RED
                elif modloader == "Fabric":
                    profile = self.modloader_mgr.get_fabric_profile_name(mc_version)
                    if profile:
                        installed = (VERSIONS_DIR / profile / f"{profile}.json").exists()
                        status = f"● Fabric {profile} {'instalado' if installed else 'no instalado — se descargara al jugar'}"
                        color = ACCENT_GREEN if installed else ACCENT_RED
                    else:
                        status = "● Fabric no disponible para esta version"
                        color = ACCENT_RED
                else:
                    status = ""
                    color = TEXT_SECOND
                self.root.after(0, lambda: self.lbl_modloader_status.config(text=status, fg=color))
            except Exception as e:
                self.root.after(0, lambda: self.lbl_modloader_status.config(text=f"● Error: {e}", fg=ACCENT_RED))
        threading.Thread(target=task, daemon=True).start()

    def open_mods_folder(self):
        ensure_dir(MODS_DIR)
        open_folder(MODS_DIR)
        self.log(f"📁 Carpeta de mods abierta: {MODS_DIR}")

    def open_debug_folder(self):
        open_folder(LAUNCHER_DIR)
        self.log(f"🔧 Carpeta del launcher abierta: {LAUNCHER_DIR}")

    def on_import_skin(self):
        """Abre un dialogo para seleccionar una skin PNG local."""
        file_path = filedialog.askopenfilename(
            title="Seleccionar skin PNG",
            filetypes=[("Imagen PNG", "*.png"), ("Todos los archivos", "*.*")],
            initialdir=str(Path.home() / "Downloads")
        )
        if not file_path:
            return

        threading.Thread(target=self._import_skin_thread, args=(file_path,), daemon=True).start()

    def _import_skin_thread(self, file_path: str):
        try:
            self.btn_import_skin.config(state=tk.DISABLED)
            self.set_status("Importando skin...")
            ensure_dir(SKINS_DIR)

            # Generar nombre basado en el archivo original
            original_name = Path(file_path).stem
            dest_name = f"imported_{original_name}"
            dest_path = SKINS_DIR / f"{dest_name}.png"

            # Si ya existe, agregar numero
            counter = 1
            while dest_path.exists():
                dest_path = SKINS_DIR / f"{dest_name}_{counter}.png"
                counter += 1

            shutil.copy2(file_path, str(dest_path))
            self.current_skin_path = dest_path

            # Actualizar campo de texto con el nombre
            self.root.after(0, lambda: self.entry_skin.delete(0, tk.END))
            self.root.after(0, lambda: self.entry_skin.insert(0, dest_path.stem))

            self.root.after(0, lambda: self.lbl_skin_status.config(
                text=f"✓ Skin importada: {dest_path.name}", fg=ACCENT_GREEN))
            self.log(f"✅ Skin importada desde: {file_path}")
            self.log(f"   Guardada en: {dest_path}")
            self.log("Haz clic en '🎮 Aplicar' para inyectarla en el juego.")

            # Mostrar preview
            try:
                img = Image.open(dest_path)
                img = img.resize((64, 64), Image.LANCZOS)
                photo = ImageTk.PhotoImage(img)
                self.root.after(0, lambda: self.skin_preview.config(image=photo, text=""))
                self.skin_preview.image = photo
            except Exception as e:
                self.log(f"⚠️ No se pudo mostrar preview: {e}")

        except Exception as e:
            self.log(f"❌ ERROR importando skin: {e}")
            self.root.after(0, lambda: self.lbl_skin_status.config(text=f"✗ {e}", fg=ACCENT_RED))
        finally:
            self.root.after(0, lambda: self.btn_import_skin.config(state=tk.NORMAL))
            self.set_status("Listo")

    def on_download_skin(self):
        premium_name = self.entry_skin.get().strip()
        if not premium_name:
            messagebox.showerror("Error", "Escribe el nombre de un jugador premium")
            return
        threading.Thread(target=self._download_skin_thread, args=(premium_name,), daemon=True).start()

    def _download_skin_thread(self, premium_name: str):
        try:
            self.btn_download_skin.config(state=tk.DISABLED)
            self.set_status("Descargando skin...")
            ensure_dir(SKINS_DIR)
            skin_path = SKINS_DIR / f"{premium_name}.png"
            if self.skin_mgr.download_skin(premium_name, skin_path):
                self.current_skin_path = skin_path
                self.root.after(0, lambda: self.lbl_skin_status.config(
                    text=f"✓ Skin descargada: {premium_name}.png", fg=ACCENT_GREEN))
                self.log(f"✅ Skin guardada en: {skin_path}")
                self.log("Haz clic en '🎮 Aplicar' para inyectarla en el juego.")
                # Try to show preview
                try:
                    img = Image.open(skin_path)
                    img = img.resize((64, 64), Image.LANCZOS)
                    photo = ImageTk.PhotoImage(img)
                    self.root.after(0, lambda: self.skin_preview.config(image=photo, text=""))
                    self.skin_preview.image = photo
                except:
                    pass
            else:
                self.root.after(0, lambda: self.lbl_skin_status.config(
                    text="✗ Error descargando skin", fg=ACCENT_RED))
        except Exception as e:
            self.log(f"❌ ERROR skin: {e}")
            self.root.after(0, lambda: self.lbl_skin_status.config(text=f"✗ {e}", fg=ACCENT_RED))
        finally:
            self.root.after(0, lambda: self.btn_download_skin.config(state=tk.NORMAL))
            self.set_status("Listo")

    def on_inject_skin(self):
        premium_name = self.entry_skin.get().strip()
        if not premium_name:
            messagebox.showerror("Error", "Primero descarga una skin")
            return
        skin_path = SKINS_DIR / f"{premium_name}.png"
        if not skin_path.exists():
            messagebox.showerror("Error", f"No se encontro la skin. Descargala primero.")
            return
        version_id = self.get_version_id()
        if not version_id:
            messagebox.showerror("Error", "Selecciona una version primero")
            return
        jar_path = VERSIONS_DIR / version_id / f"{version_id}.jar"
        if not jar_path.exists():
            messagebox.showerror("Error", f"No se encontro client.jar para {version_id}. Juega una vez primero.")
            return
        threading.Thread(target=self._inject_skin_thread, args=(jar_path, skin_path), daemon=True).start()

    def _inject_skin_thread(self, jar_path: Path, skin_path: Path):
        try:
            self.btn_inject_skin.config(state=tk.DISABLED)
            self.set_status("Inyectando skin...")
            self.skin_mgr.inject_skin_into_jar(jar_path, skin_path)
            self.root.after(0, lambda: self.lbl_skin_status.config(
                text="✓ Skin aplicada! Reinicia el juego para verla.", fg=ACCENT_GREEN))
            self.log("✅ Skin inyectada correctamente.")
        except Exception as e:
            self.log(f"❌ ERROR inyectando skin: {e}")
            self.root.after(0, lambda: self.lbl_skin_status.config(text=f"✗ {e}", fg=ACCENT_RED))
        finally:
            self.root.after(0, lambda: self.btn_inject_skin.config(state=tk.NORMAL))
            self.set_status("Listo")

    def log(self, msg: str):
        self.console.config(state=tk.NORMAL)
        self.console.insert(tk.END, msg + "\n")
        self.console.see(tk.END)
        self.console.config(state=tk.DISABLED)
        logger.write(msg)

    def set_status(self, text: str):
        self.lbl_status.config(text=text)
        self.root.update_idletasks()

    def set_progress(self, value: int, maximum: int = 100):
        self.progress["maximum"] = maximum
        self.progress["value"] = value
        self.root.update_idletasks()

    def check_java(self):
        version = get_java_version(self.java_path)
        logger.write(f"Java detectado: {self.java_path}")
        logger.write(f"Version: {version}")
        if "Error" in version or "not found" in version.lower():
            self.lbl_java_status.config(text="● Java NO encontrado! Instala Java 17+", fg=ACCENT_RED)
            self.log("❌ Java no encontrado. Instala Java 17 o superior desde https://adoptium.net/")
        else:
            self.lbl_java_status.config(text=f"● Java OK  —  {version[:50]}", fg=ACCENT_GREEN)
            self.log(f"✅ Java detectado: {version}")

    def load_versions(self):
        def task():
            self.set_status("Descargando lista de versiones...")
            try:
                req = urllib.request.Request(MOJANG_VERSIONS_URL, headers={"User-Agent": "MCLauncher/3.6"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                self.latest_release = data.get("latest", {}).get("release", "")
                self.latest_snapshot = data.get("latest", {}).get("snapshot", "")
                self.versions = [v["id"] for v in data.get("versions", [])]
                self.root.after(0, self.populate_versions)
            except Exception as e:
                logger.write(f"Error cargando versiones: {e}")
                self.root.after(0, lambda: self.handle_load_error(str(e)))
        threading.Thread(target=task, daemon=True).start()

    def populate_versions(self):
        self.combo_version["values"] = self.versions
        if self.latest_release in self.versions:
            self.combo_version.set(self.latest_release)
        elif self.versions:
            self.combo_version.set(self.versions[0])
        self.lbl_version_info.config(text=f"Ultima: {self.latest_release}  |  {len(self.versions)} versiones disponibles")
        self.set_status(f"{len(self.versions)} versiones cargadas")
        self.log(f"✅ {len(self.versions)} versiones cargadas. Release: {self.latest_release}")
        self.check_modloader_status()

    def handle_load_error(self, error: str):
        self.log(f"❌ ERROR al cargar versiones: {error}")
        fallback = ["1.21", "1.20.4", "1.20.1", "1.19.4", "1.18.2", "1.16.5", "1.12.2", "1.8.9"]
        self.combo_version["values"] = fallback
        self.combo_version.set(fallback[0])
        self.lbl_version_info.config(text="Modo offline (sin internet)")
        self.set_status("Fallback cargado")

    def get_version_id(self) -> str:
        if self.chk_custom_var.get():
            return self.entry_custom.get().strip()
        return self.combo_version.get()

    def download_version_json(self, version_id: str) -> dict:
        version_dir = VERSIONS_DIR / version_id
        ensure_dir(version_dir)
        json_path = version_dir / f"{version_id}.json"
        if json_path.exists():
            self.log(f"📄 JSON de {version_id} ya existe")
            with open(json_path, "r", encoding="utf-8") as f:
                return json.load(f)
        self.set_status("Descargando version manifest...")
        req = urllib.request.Request(MOJANG_VERSIONS_URL, headers={"User-Agent": "MCLauncher/3.6"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            manifest = json.loads(resp.read().decode("utf-8"))
        version_url = None
        for v in manifest.get("versions", []):
            if v["id"] == version_id:
                version_url = v["url"]
                break
        if not version_url:
            raise ValueError(f"Version {version_id} no encontrada en el manifest de Mojang")
        self.log(f"⬇ Descargando JSON de version...")
        req2 = urllib.request.Request(version_url, headers={"User-Agent": "MCLauncher/3.6"})
        with urllib.request.urlopen(req2, timeout=30) as resp:
            version_data = json.loads(resp.read().decode("utf-8"))
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(version_data, f, indent=2)
        return version_data

    def download_client_jar(self, version_id: str, version_data: dict):
        client_url = version_data["downloads"]["client"]["url"]
        client_path = VERSIONS_DIR / version_id / f"{version_id}.jar"
        if client_path.exists():
            self.log("📦 Client.jar ya descargado")
            return client_path
        self.set_status("Descargando client.jar...")
        self.log("⬇ Descargando client.jar (esto puede tardar)...")
        success = download_file(client_url, client_path, lambda d, t: self.set_progress(d, t))
        if not success:
            raise RuntimeError("No se pudo descargar client.jar")
        self.set_progress(0)
        self.log("✅ Client.jar descargado")
        return client_path

    def download_libraries(self, version_data: dict):
        libs = version_data.get("libraries", [])
        total = len(libs)
        self.log(f"📚 Procesando {total} librerias...")
        classpath_entries = []
        natives_to_extract = []
        system = platform.system().lower()
        arch = "64" if platform.machine().endswith("64") else "32"
        for i, lib in enumerate(libs):
            self.set_status(f"Libreria {i+1}/{total}")
            self.set_progress(i, total)
            rules = lib.get("rules", [])
            if rules:
                allowed = False
                for rule in rules:
                    action = rule.get("action", "allow")
                    os_info = rule.get("os", {})
                    if os_info:
                        os_name = os_info.get("name", "")
                        arch_name = os_info.get("arch", "")
                        if os_name == "windows" and system == "windows":
                            allowed = (action == "allow")
                        elif os_name == "linux" and system == "linux":
                            allowed = (action == "allow")
                        elif os_name == "osx" and system == "darwin":
                            allowed = (action == "allow")
                        else:
                            allowed = (action == "disallow")
                        if arch_name and arch_name != ("x64" if arch == "64" else "x86"):
                            allowed = False
                    else:
                        allowed = (action == "allow")
                if not allowed:
                    continue
            downloads = lib.get("downloads", {})
            artifact = downloads.get("artifact")
            classifiers = downloads.get("classifiers", {})
            native_key = None
            if system == "windows":
                native_key = classifiers.get("natives-windows")
                if not native_key and arch == "64" and "natives-windows-64" in classifiers:
                    native_key = classifiers["natives-windows-64"]
            elif system == "linux":
                native_key = classifiers.get("natives-linux")
            elif system == "darwin":
                native_key = classifiers.get("natives-osx")
                if not native_key and "natives-osx-arm64" in classifiers:
                    native_key = classifiers["natives-osx-arm64"]
            if native_key:
                native_path = LIBS_DIR / native_key["path"]
                if not native_path.exists():
                    download_file(native_key["url"], native_path)
                natives_to_extract.append(native_path)
            if artifact:
                lib_path = LIBS_DIR / artifact["path"]
                if not lib_path.exists():
                    download_file(artifact["url"], lib_path)
                classpath_entries.append(str(lib_path))
        self.set_progress(0)
        self.set_status("Extrayendo nativas...")
        self.extract_natives(natives_to_extract)
        return classpath_entries

    def extract_natives(self, native_jars):
        ensure_dir(NATIVES_DIR)
        for f in NATIVES_DIR.iterdir():
            if f.is_file():
                try:
                    f.unlink()
                except:
                    pass
        extracted_count = 0
        for jar_path in native_jars:
            try:
                with zipfile.ZipFile(jar_path, "r") as zf:
                    for member in zf.namelist():
                        if member.endswith("/"):
                            continue
                        if member.endswith(".dll") or member.endswith(".so") or member.endswith(".dylib") or member.endswith(".jnilib"):
                            zf.extract(member, NATIVES_DIR)
                            extracted = NATIVES_DIR / member
                            if "/" in member:
                                target = NATIVES_DIR / Path(member).name
                                if target.exists():
                                    target.unlink()
                                shutil.move(str(extracted), str(target))
                            extracted_count += 1
            except Exception as e:
                self.log(f"⚠️ Advertencia extrayendo nativa {jar_path.name}: {e}")
        self.log(f"✅ Nativas extraidas: {extracted_count}")

    def download_assets(self, version_data: dict):
        asset_index = version_data.get("assetIndex")
        if not asset_index:
            return
        index_url = asset_index["url"]
        index_id = asset_index["id"]
        index_dir = ASSETS_DIR / "indexes"
        ensure_dir(index_dir)
        index_path = index_dir / f"{index_id}.json"
        if not index_path.exists():
            self.set_status("Descargando indice de assets...")
            download_file(index_url, index_path)
        with open(index_path, "r", encoding="utf-8") as f:
            index_data = json.load(f)
        objects_dir = ASSETS_DIR / "objects"
        ensure_dir(objects_dir)
        objects = index_data.get("objects", {})
        total = len(objects)
        self.log(f"🎨 Verificando {total} assets...")
        missing = 0
        for i, (name, info) in enumerate(objects.items()):
            if i % 10 == 0:
                self.set_progress(i, total)
                self.set_status(f"Asset {i}/{total} ({missing} descargados)")
                self.root.update_idletasks()
            hash_val = info["hash"]
            prefix = hash_val[:2]
            dest = objects_dir / prefix / hash_val
            if dest.exists():
                continue
            missing += 1
            ensure_dir(dest.parent)
            url = f"{MOJANG_RESOURCES}/{prefix}/{hash_val}"
            if not download_file(url, dest, timeout=10):
                self.log(f"  ⚠️ Fallo asset: {name}")
            if missing % 100 == 0:
                self.log(f"  ⬇ Descargados {missing} assets nuevos...")
        self.set_progress(0)
        self.log(f"✅ Assets listos. Descargados: {missing}")

    def build_classpath(self, client_jar: Path, lib_entries: list) -> str:
        entries = [str(client_jar)] + lib_entries
        if platform.system().lower() == "windows":
            return ";".join(entries)
        else:
            return ":".join(entries)

    def get_jvm_args(self, ram_gb: int, natives_dir: Path) -> list:
        args = [
            f"-Xmx{ram_gb}G",
            f"-Xms{ram_gb//2}G",
            "-XX:+UseG1GC",
            "-XX:+ParallelRefProcEnabled",
            "-XX:MaxGCPauseMillis=200",
            "-XX:+UnlockExperimentalVMOptions",
            "-XX:+DisableExplicitGC",
            "-XX:G1NewSizePercent=30",
            "-XX:G1MaxNewSizePercent=40",
            "-XX:G1HeapRegionSize=8M",
            "-XX:G1ReservePercent=20",
            "-Djava.library.path=" + str(natives_dir),
        ]
        return args

    def launch_game(self, version_id: str, username: str):
        try:
            self.btn_play.config(state=tk.DISABLED)
            self.set_status("Descargando metadatos...")
            self.log("=" * 50)
            self.log(f"🚀 Iniciando preparacion para {version_id}")
            logger.write(f"Version: {version_id}, Usuario: {username}")
            java_test = get_java_version(self.java_path)
            if "Error" in java_test:
                raise RuntimeError("Java no encontrado. Instala Java 17+ desde https://adoptium.net/")
            modloader = self.combo_modloader.get()
            profile_name = version_id
            is_modded = False
            if modloader == "Forge":
                self.log("🔧 Modloader: Forge")
                self.modloader_mgr.install_forge(version_id)
                profile_name = self.modloader_mgr.get_forge_profile_name(version_id)
                if not profile_name:
                    raise RuntimeError("No se pudo determinar el perfil de Forge")
                is_modded = True
                self.log(f"✅ Perfil Forge: {profile_name}")
            elif modloader == "Fabric":
                self.log("🔧 Modloader: Fabric")
                self.modloader_mgr.install_fabric(version_id)
                profile_name = self.modloader_mgr.get_fabric_profile_name(version_id)
                if not profile_name:
                    raise RuntimeError("No se pudo determinar el perfil de Fabric")
                is_modded = True
                self.log(f"✅ Perfil Fabric: {profile_name}")
            version_data = self.download_version_json(profile_name)
            client_jar = self.download_client_jar(profile_name, version_data)
            lib_entries = self.download_libraries(version_data)
            self.download_assets(version_data)
            ram = int(self.combo_ram.get())
            jvm_args = self.get_jvm_args(ram, NATIVES_DIR)
            main_class = version_data.get("mainClass", "net.minecraft.client.main.Main")
            uuid_val = generate_offline_uuid(username)
            game_dir = str(MINECRAFT_DIR)
            assets_dir = str(ASSETS_DIR)
            asset_index = version_data.get("assetIndex", {}).get("id", version_id)
            classpath = self.build_classpath(client_jar, lib_entries)
            version_parts = version_id.split(".")
            is_legacy = False
            try:
                if len(version_parts) >= 2:
                    major = int(version_parts[0])
                    minor = int(version_parts[1])
                    if major == 1 and minor <= 12:
                        is_legacy = True
                    if major == 1 and minor == 8:
                        is_legacy = True
            except:
                pass
            if is_modded and not is_legacy:
                is_legacy = False
            if is_legacy:
                game_args = [
                    main_class,
                    "--username", username,
                    "--version", profile_name,
                    "--gameDir", game_dir,
                    "--assetsDir", assets_dir,
                    "--assetIndex", asset_index,
                    "--uuid", uuid_val,
                    "--accessToken", "0",
                    "--userType", "legacy",
                ]
            else:
                game_args = [
                    main_class,
                    "--username", username,
                    "--version", profile_name,
                    "--gameDir", game_dir,
                    "--assetsDir", assets_dir,
                    "--assetIndex", asset_index,
                    "--uuid", uuid_val,
                    "--accessToken", "0",
                    "--userType", "legacy",
                    "--versionType", "release",
                ]
            cmd = [self.java_path] + jvm_args + ["-cp", classpath] + game_args
            self.log(f"☕ Java: {self.java_path}")
            self.log(f"🧠 RAM: {ram}GB")
            self.log(f"📦 Main class: {main_class}")
            self.log(f"📚 Classpath: {len(lib_entries) + 1} entries")
            self.log(f"🎮 Lanzando Minecraft...")
            self.set_status("Lanzando Minecraft...")
            logger.write(f"Comando: {' '.join(cmd)}")
            if platform.system().lower() == "windows":
                bat_path = LAUNCHER_DIR / "run_debug.bat"
                with open(bat_path, "w", encoding="utf-8") as f:
                    f.write("@echo off\n")
                    f.write(f'cd /d "{LAUNCHER_DIR}"\n')
                    f.write(" ".join(cmd) + "\n")
                    f.write("pause\n")
                self.log(f"🔧 Debug: {bat_path}")
            creationflags = subprocess.CREATE_NO_WINDOW if platform.system().lower() == "windows" else 0
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                creationflags=creationflags,
                cwd=str(LAUNCHER_DIR)
            )
            self.log("✅ Minecraft lanzado!")
            self.set_status("Minecraft corriendo")
            def read_output():
                game_started = False
                for line in process.stdout:
                    self.log(line.rstrip())
                    if "LWJGL Version:" in line or "Setting user:" in line or "Backend library:" in line or "ModLauncher" in line:
                        game_started = True
                        self.root.after(0, lambda: self.set_status("✅ Minecraft iniciado"))
                process.wait()
                exit_code = process.returncode
                self.root.after(0, lambda: self.btn_play.config(state=tk.NORMAL))
                if exit_code != 0 and not game_started:
                    self.root.after(0, lambda: self.set_status(f"❌ Minecraft fallo (codigo {exit_code})"))
                    self.log(f"❌ ERROR: Codigo {exit_code}")
                    self.log(f"🔧 Revisa: {LOG_FILE}")
                else:
                    self.root.after(0, lambda: self.set_status("Minecraft cerrado"))
                self.log("🏁 Proceso terminado.")
            threading.Thread(target=read_output, daemon=True).start()
        except Exception as e:
            self.log(f"❌ ERROR: {e}")
            self.set_status(f"Error: {e}")
            logger.write(f"ERROR: {e}")
            import traceback
            logger.write(traceback.format_exc())
            self.btn_play.config(state=tk.NORMAL)

    def on_play(self):
        username = self.entry_user.get().strip()
        if not username:
            messagebox.showerror("Error", "El nombre de usuario no puede estar vacio")
            return
        version_id = self.get_version_id()
        if not version_id:
            messagebox.showerror("Error", "Selecciona o escribe una version")
            return
        threading.Thread(target=self.launch_game, args=(version_id, username), daemon=True).start()

if __name__ == "__main__":
    root = tk.Tk()
    app = MinecraftLauncherApp(root)
    root.mainloop()
