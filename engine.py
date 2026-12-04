"""Real Windows package management, marketplace search, icon lookup, security
verification, offline caching, and 11-stage installation engine for Nexget.
"""
from __future__ import annotations

import concurrent.futures
import ctypes
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

if sys.platform == "win32":
    import winreg
else:
    winreg = None

HOME = Path.home() / "Nexget"
REPO_DIR = HOME / "Repo"
APPS_DIR = HOME / "Apps"
TEMP_DIR = HOME / "Temp"
CACHE_DIR = HOME / "Cache"
ICONS_DIR = CACHE_DIR / "Icons"

USER_AGENT = "Nexget/1.0 (+https://github.com/microsoft/winget-pkgs)"
DASHBOARD_META_URL = "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/metadata.json"
DASHBOARD_PNG_URL = "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/{slug}.png"
WINGET_RUN_SEARCH_URL = "https://api.winget.run/v2/packages?query={query}&take={take}"
GOOGLE_FAVICON_URL = "https://www.google.com/s2/favicons?domain={domain}&sz=128"
ICONIFY_SEARCH_URL = "https://api.iconify.design/search?query={query}&prefixes=simple-icons,logos,arcticons&limit=4"
ICONIFY_SVG_URL = "https://api.iconify.design/{prefix}/{name}.svg"

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

_CATEGORY_KEYWORDS = (
    ("Browsers", ("browser", "chromium", "firefox", "web-browser", "privacy-browser")),
    ("AI / ML", ("llm", "ai", "ml", "machine-learning", "ollama", "pytorch", "cuda", "diffusion", "gpt")),
    ("Cybersecurity", ("security", "wireshark", "nmap", "packet", "pentest", "burp", "vpn", "firewall", "crypto")),
    ("Gaming", ("game", "gaming", "steam", "epic", "discord", "emulator", "launcher", "mod")),
    ("Multimedia", ("video", "audio", "media", "player", "stream", "obs", "ffmpeg", "editor", "music", "photo", "blender", "image")),
    ("Development", ("code", "ide", "git", "python", "node", "sdk", "compiler", "docker", "container", "dev", "terminal", "api", "database", "sql")),
)

_TINT_PALETTE = (
    "#4FA8FF", "#FF7A59", "#FFD25E", "#6EDC8C", "#8F9BFF",
    "#FF8A5E", "#5EC8FF", "#B06BFF", "#7DE0A8", "#FFAA3B",
)


def _subprocess_kwargs() -> dict:
    kw: dict = {
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if CREATE_NO_WINDOW:
        kw["creationflags"] = CREATE_NO_WINDOW
    return kw


def _make_mono(name: str) -> str:
    words = [w for w in re.split(r"[^A-Za-z0-9]+", name) if w]
    if not words:
        return "Ap"
    if len(words) == 1:
        return words[0][:2].capitalize()
    return (words[0][0] + words[1][0]).upper()


def _pick_tint(key: str) -> str:
    idx = sum(ord(c) for c in key) % len(_TINT_PALETTE)
    return _TINT_PALETTE[idx]


def _infer_category(text: str, tags: list[str] | None = None) -> str:
    hay = " ".join([text.lower()] + [t.lower() for t in (tags or [])])
    for cat, kws in _CATEGORY_KEYWORDS:
        if any(kw in hay for kw in kws):
            return cat
    return "Utilities"


def _extract_domain(url: str) -> str:
    if not url:
        return ""
    try:
        parsed = urllib.parse.urlparse(url if "://" in url else f"https://{url}")
        host = parsed.netloc.lower()
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""


def _http_get_bytes(url: str, timeout: int = 12) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def refresh_process_path() -> None:
    """Reload System + User PATH from the Windows Registry into os.environ['PATH']."""
    if sys.platform != "win32" or winreg is None:
        return
    parts: list[str] = []
    locations = (
        (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
        (winreg.HKEY_CURRENT_USER, r"Environment"),
    )
    for root, subkey in locations:
        try:
            with winreg.OpenKey(root, subkey) as key:
                val, _ = winreg.QueryValueEx(key, "Path")
                expanded = os.path.expandvars(val)
                for p in expanded.split(os.pathsep):
                    p = p.strip()
                    if p:
                        parts.append(p)
        except OSError:
            pass
    if parts:
        seen = set()
        deduped = []
        for p in parts:
            norm = os.path.normcase(p)
            if norm not in seen:
                seen.add(norm)
                deduped.append(p)
        os.environ["PATH"] = os.pathsep.join(deduped)


def add_user_path_entry(directory: Path) -> bool:
    """Append a directory to HKCU\\Environment\\Path if not already present."""
    if sys.platform != "win32" or winreg is None:
        return False
    target = str(directory)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment", 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
            try:
                cur, reg_type = winreg.QueryValueEx(key, "Path")
            except FileNotFoundError:
                cur, reg_type = "", winreg.REG_EXPAND_SZ
            entries = [e.strip() for e in cur.split(os.pathsep) if e.strip()]
            if any(os.path.normcase(e) == os.path.normcase(target) for e in entries):
                return False
            entries.append(target)
            winreg.SetValueEx(key, "Path", 0, reg_type, os.pathsep.join(entries))
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "Environment", 0x0002, 2000, None)
        refresh_process_path()
        return True
    except OSError:
        return False


def set_windows_startup(enabled: bool) -> tuple[bool, str]:
    """Register or remove Nexget from HKCU Run startup registry key."""
    if sys.platform != "win32" or winreg is None:
        return False, "Startup registration is only supported on Windows."
    run_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
    main_py = Path(__file__).resolve().parent / "main.py"
    if getattr(sys, "frozen", False):
        cmd = f'"{sys.executable}"'
    else:
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        exe = str(pythonw if pythonw.exists() else sys.executable)
        cmd = f'"{exe}" "{main_py}"'
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, "Nexget", 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, "Nexget")
                except FileNotFoundError:
                    pass
        return True, ""
    except OSError as exc:
        return False, str(exc)


def is_admin() -> bool:
    """Return True if the current process already holds Windows Administrator privileges."""
    if sys.platform != "win32":
        return os.geteuid() == 0 if hasattr(os, "geteuid") else True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def request_elevation(script_path: Path | None = None, extra_args: list[str] | None = None) -> bool:
    """Relaunch Nexget once via Windows UAC (`runas`) so batch installs need no further prompts.

    Returns True if the elevated process was started (caller should exit),
    or False if already elevated, skipped, or declined by the user.
    """
    if sys.platform != "win32" or is_admin():
        return False

    entry = str((script_path or (Path(__file__).resolve().parent / "main.py")).resolve())
    raw_args = list(extra_args if extra_args is not None else sys.argv[1:])
    if "--elevated-attempt" in raw_args or "--no-elevate" in raw_args:
        return False
    args = raw_args + ["--elevated-attempt"]

    if getattr(sys, "frozen", False):
        exe = sys.executable
        params = subprocess.list2cmdline(args)
    else:
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        exe = str(pythonw if pythonw.exists() else sys.executable)
        params = subprocess.list2cmdline([entry] + args)

    rc = ctypes.windll.shell32.ShellExecuteW(
        None,
        "runas",
        exe,
        params,
        str(Path(entry).parent),
        1,  # SW_SHOWNORMAL
    )
    return int(rc) > 32


class WinGetClient:
    """Interface to the official Microsoft WinGet CLI and winget.run metadata API."""

    @staticmethod
    def is_available() -> bool:
        return shutil.which("winget") is not None

    @staticmethod
    def _parse_table(stdout: str) -> list[dict[str, str]]:
        lines = [line.split("\r")[-1] for line in stdout.splitlines()]
        sep_idx = next(
            (i for i, line in enumerate(lines) if len(line.strip()) >= 10 and set(line.strip()) == {"-"}),
            None,
        )
        if sep_idx is None or sep_idx == 0:
            return []
        header = lines[sep_idx - 1]
        cols: list[tuple[int, str]] = []
        for col_name in ("Name", "Id", "Version", "Available", "Match", "Source"):
            pos = header.find(col_name)
            if pos >= 0:
                cols.append((pos, col_name))
        cols.sort()
        if not cols:
            return []
        rows: list[dict[str, str]] = []
        for line in lines[sep_idx + 1:]:
            stripped = line.strip()
            if not stripped or "upgrades available" in stripped.lower() or "package(s)" in stripped.lower():
                continue
            row: dict[str, str] = {}
            for idx, (start, name) in enumerate(cols):
                end = cols[idx + 1][0] if idx + 1 < len(cols) else len(line)
                row[name] = line[start:end].strip()
            if row.get("Id"):
                rows.append(row)
        return rows

    def list_installed(self) -> list[dict[str, str]]:
        if not self.is_available():
            return []
        try:
            proc = subprocess.run(
                ["winget", "list", "--disable-interactivity", "--accept-source-agreements"],
                timeout=35,
                **_subprocess_kwargs(),
            )
            return self._parse_table(proc.stdout)
        except Exception:
            return []

    def list_upgrades(self) -> list[dict[str, str]]:
        if not self.is_available():
            return []
        try:
            proc = subprocess.run(
                ["winget", "upgrade", "--disable-interactivity", "--accept-source-agreements"],
                timeout=35,
                **_subprocess_kwargs(),
            )
            return self._parse_table(proc.stdout)
        except Exception:
            return []

    def show_package(self, winget_id: str) -> dict[str, str]:
        """Parse `winget show --id <winget_id> --exact` into structured metadata."""
        if not self.is_available() or not winget_id:
            return {}
        try:
            proc = subprocess.run(
                [
                    "winget", "show", "--id", winget_id, "--exact",
                    "--disable-interactivity", "--accept-source-agreements",
                ],
                timeout=25,
                **_subprocess_kwargs(),
            )
        except Exception:
            return {}

        info: dict[str, str] = {}
        in_installer = False
        tags: list[str] = []
        in_tags = False
        for raw_line in proc.stdout.splitlines():
            line = raw_line.split("\r")[-1]
            stripped = line.strip()
            if not stripped:
                in_tags = False
                continue
            if stripped.startswith("Found ") and "[" in stripped and stripped.endswith("]"):
                info["FoundName"] = stripped[6:stripped.rfind("[")].strip()
                continue
            if stripped == "Installer:":
                in_installer = True
                in_tags = False
                continue
            if stripped == "Tags:":
                in_tags = True
                continue
            if in_tags:
                if line.startswith("  ") and ":" not in stripped:
                    tags.append(stripped)
                    continue
                in_tags = False
            if ":" in stripped and (not line.startswith("  ") or in_installer):
                key, val = stripped.split(":", 1)
                key = key.strip()
                val = val.strip()
                if key and val:
                    info[key] = val
        if tags:
            info["Tags"] = ", ".join(tags)
        return info

    def search_winget_cli(self, query: str, limit: int = 12) -> list[dict[str, str]]:
        if not self.is_available() or not query.strip():
            return []
        try:
            proc = subprocess.run(
                [
                    "winget", "search", query.strip(), "--source", "winget",
                    "--disable-interactivity", "--accept-source-agreements",
                ],
                timeout=25,
                **_subprocess_kwargs(),
            )
            rows = self._parse_table(proc.stdout)
            q_low = query.strip().lower()
            # Prioritize exact / prefix / name matches over noisy tag-only matches
            rows.sort(key=lambda r: (
                0 if r.get("Name", "").lower() == q_low else
                1 if r.get("Name", "").lower().startswith(q_low) else
                2 if q_low in r.get("Name", "").lower() else
                3 if q_low in r.get("Id", "").lower() else 4
            ))
            return rows[:limit]
        except Exception:
            return []

    def search_winget_run(self, query: str, limit: int = 10) -> dict[str, dict]:
        """Query api.winget.run for fast descriptions, homepages, and tags keyed by Id."""
        try:
            url = WINGET_RUN_SEARCH_URL.format(query=urllib.parse.quote(query.strip()), take=limit)
            raw = _http_get_bytes(url, timeout=8)
            data = json.loads(raw.decode("utf-8", errors="replace"))
            out: dict[str, dict] = {}
            for pkg in data.get("Packages", []):
                pid = pkg.get("Id")
                if pid:
                    out[pid.lower()] = pkg
            return out
        except Exception:
            return {}

    def search_marketplace(self, query: str, limit: int = 9) -> list[dict]:
        """Search authentic WinGet marketplace (CLI + winget.run metadata enrichment)."""
        q = query.strip()
        if len(q) < 2:
            return []

        cli_results: list[dict[str, str]] = []
        run_meta: dict[str, dict] = {}

        def _cli():
            nonlocal cli_results
            cli_results = self.search_winget_cli(q, limit=limit)

        def _api():
            nonlocal run_meta
            run_meta = self.search_winget_run(q, limit=12)

        t1 = threading.Thread(target=_cli, daemon=True)
        t2 = threading.Thread(target=_api, daemon=True)
        t1.start()
        t2.start()
        t1.join(timeout=20)
        t2.join(timeout=8)

        results: list[dict] = []
        seen_ids: set[str] = set()

        for row in cli_results:
            wid = row.get("Id", "").strip()
            name = row.get("Name", "").strip()
            if not wid or not name or wid.lower() in seen_ids:
                continue
            seen_ids.add(wid.lower())
            meta = run_meta.get(wid.lower(), {})
            latest = meta.get("Latest") or {}
            desc = (latest.get("Description") or "").strip()
            homepage = (latest.get("Homepage") or "").strip()
            tags = latest.get("Tags") or []
            publisher = (latest.get("Publisher") or wid.split(".")[0]).strip()
            version = row.get("Version", "").strip()
            if not desc:
                desc = f"{name} by {publisher} · Verified WinGet package ({wid})."
            results.append(dict(
                id=f"wg_{re.sub(r'[^a-zA-Z0-9._-]+', '_', wid)}",
                winget_id=wid,
                name=name,
                mono=_make_mono(name),
                tint=_pick_tint(wid),
                category=_infer_category(f"{name} {desc}", tags),
                source="WinGet",
                desc=desc,
                homepage=homepage,
                publisher=publisher,
                version=version,
                icon_slug="",
                marketplace=True,
            ))

        # Fallback if winget CLI returned nothing (e.g., offline CLI issue while API responded)
        if not results and run_meta:
            for pkg in list(run_meta.values())[:limit]:
                wid = pkg.get("Id", "")
                latest = pkg.get("Latest") or {}
                name = latest.get("Name") or wid.split(".")[-1]
                versions = pkg.get("Versions") or []
                desc = (latest.get("Description") or f"{name} · WinGet package ({wid})").strip()
                results.append(dict(
                    id=f"wg_{re.sub(r'[^a-zA-Z0-9._-]+', '_', wid)}",
                    winget_id=wid,
                    name=name,
                    mono=_make_mono(name),
                    tint=_pick_tint(wid),
                    category=_infer_category(f"{name} {desc}", latest.get("Tags")),
                    source="WinGet",
                    desc=desc,
                    homepage=(latest.get("Homepage") or "").strip(),
                    publisher=(latest.get("Publisher") or "").strip(),
                    version=versions[0] if versions else "",
                    icon_slug="",
                    marketplace=True,
                ))

        # Enrich missing homepage/description for top few results via `winget show` in parallel
        need_show = [r for r in results[:6] if not r.get("homepage")]
        if need_show:
            def _enrich(item: dict) -> None:
                shown = self.show_package(item["winget_id"])
                if shown.get("Homepage"):
                    item["homepage"] = shown["Homepage"]
                elif shown.get("Publisher Url"):
                    item["homepage"] = shown["Publisher Url"]
                if shown.get("Description") and "Verified WinGet package" in item["desc"]:
                    item["desc"] = shown["Description"]
                if shown.get("Installer Type", "").lower() in ("msi", "wix", "nullsoft", "inno"):
                    pass
                if shown.get("Tags"):
                    item["category"] = _infer_category(
                        f"{item['name']} {item['desc']}",
                        [t.strip() for t in shown["Tags"].split(",")],
                    )

            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
                ex.map(_enrich, need_show)

        return results

    _WINDOWS_SHIPPED_PREFIXES = (
        "microsoft.appinstaller",
        "microsoft.edge",
        "microsoft.onedrive",
        "microsoft.outlook",
        "microsoft.teams",
        "microsoft.windowsterminal",
        "microsoft.wsl",
        "microsoft.windows",
        "microsoft.vcredist.",
        "microsoft.vclibs.",
        "microsoft.ui.xaml.",
        "microsoft.windowsappruntime.",
        "microsoft.dotnet.",
        "microsoft.clrtypes",
        "microsoft.directx",
        "microsoft.webview2",
        "microsoft.office",
        "microsoft.onenote",
        "python.launcher",
        "nvidia.physx",
    )

    _NOISE_NAME_TERMS = (
        "redistributable",
        "targeting pack",
        "runtime package",
        "uwp runtime",
        "uwp desktop runtime",
        "ui.xaml",
        "windowsappruntime",
        "language pack",
        "local experience pack",
        "handwriting",
        "video extension",
        "image extension",
        "clr types",
        "steam app ",
        "meeting add-in",
        "windows driver package",
        "graphics driver",
        "audio driver",
        "usbc driver",
        "application compatibility fix",
    )

    _ARP_TO_WINGET = {
        "google chrome": ("Google.Chrome", "Browsers", "https://www.google.com/chrome/"),
        "android studio": ("Google.AndroidStudio", "Development", "https://developer.android.com/studio"),
        "vivaldi": ("Vivaldi.Vivaldi", "Browsers", "https://vivaldi.com/"),
        "msys2": ("MSYS2.MSYS2", "Development", "https://www.msys2.org/"),
        "xampp": ("ApacheFriends.Xampp.8.2", "Development", "https://www.apachefriends.org/"),
        "msi afterburner": ("Guru3D.Afterburner", "Utilities", "https://www.msi.com/Landing/afterburner"),
        "lenovo legion toolkit": ("BartoszCichecki.LenovoLegionToolkit", "Utilities", "https://github.com/BartoszCichecki/LenovoLegionToolkit"),
        "razer synapse": ("RazerInc.RazerInstaller.RazerSynapse", "Utilities", "https://www.razer.com/synapse-3"),
        "overwolf": ("Overwolf.Overwolf", "Gaming", "https://www.overwolf.com/"),
        "cheat engine": ("CheatEngine.CheatEngine", "Utilities", "https://www.cheatengine.org/"),
        "realvnc connect viewer": ("RealVNC.VNCViewer", "Utilities", "https://www.realvnc.com/"),
    }

    @classmethod
    def is_user_software(cls, row: dict[str, str]) -> bool:
        """Return True when a winget list row represents user-installed software (not shipped with Windows)."""
        wid = (row.get("Id") or "").strip()
        name = (row.get("Name") or "").strip()
        source = (row.get("Source") or "").strip().lower()
        if not wid or not name:
            return False
        wid_low = wid.lower()
        name_low = name.lower()

        # Exclude Windows Store / inbox MSIX packages and Windows-shipped runtimes/OS apps
        if wid_low.startswith("msix\\"):
            return False
        if any(wid_low.startswith(pref) for pref in cls._WINDOWS_SHIPPED_PREFIXES):
            return False
        if any(term in name_low for term in cls._NOISE_NAME_TERMS):
            return False
        if source == "winget":
            return True
        # Non-winget ARP entries: include only if mapped to an authentic WinGet package
        if wid_low.startswith("arp\\"):
            return any(k in name_low for k in cls._ARP_TO_WINGET)
        return False

    def detect_user_apps(self, installed_rows: list[dict[str, str]] | None = None) -> list[dict]:
        """Detect user-installed software (excluding Windows-shipped apps & runtimes)."""
        rows = installed_rows if installed_rows is not None else self.list_installed()
        detected: list[dict] = []
        seen_wids: set[str] = set()

        for row in rows:
            if not self.is_user_software(row):
                continue
            raw_wid = row["Id"].strip()
            name = row["Name"].strip()
            source = (row.get("Source") or "").strip().lower()
            extra_cat = ""
            extra_home = ""

            if source == "winget":
                wid = raw_wid
            else:
                name_low = name.lower()
                mapped = next((v for k, v in self._ARP_TO_WINGET.items() if k in name_low), None)
                if not mapped:
                    continue
                wid, extra_cat, extra_home = mapped

            if wid.lower() in seen_wids:
                continue
            seen_wids.add(wid.lower())

            clean_name = re.sub(r"\s+\((?:64-bit|32-bit|x64|x86|User|Machine)\)$", "", name, flags=re.I).strip()
            detected.append(dict(
                id=f"wg_{re.sub(r'[^a-zA-Z0-9._-]+', '_', wid)}",
                winget_id=wid,
                name=clean_name or name,
                mono=_make_mono(clean_name or name),
                tint=_pick_tint(wid),
                category=extra_cat or _infer_category(f"{clean_name} {wid}"),
                source="WinGet",
                desc=f"{clean_name or name} · Installed on this PC ({wid}).",
                homepage=extra_home,
                version=row.get("Version", "").strip(),
                available_version=row.get("Available", "").strip(),
                marketplace=True,
            ))

        return detected


class IconResolver:
    """Resolves and caches real application icons from online APIs."""

    def __init__(self, on_icon_ready: Callable[[str, str], None]):
        ICONS_DIR.mkdir(parents=True, exist_ok=True)
        self._cb = on_icon_ready
        self._meta: dict[str, dict] | None = None
        self._alias_map: dict[str, str] = {}
        self._meta_lock = threading.Lock()
        self._in_flight: set[str] = set()
        self._flight_lock = threading.Lock()
        self._pool = concurrent.futures.ThreadPoolExecutor(max_workers=4, thread_name_prefix="wm-icon")

    def cached_url(self, app_id: str) -> str:
        for ext in ("png", "svg", "ico", "webp"):
            p = ICONS_DIR / f"{self._safe(app_id)}.{ext}"
            if p.exists() and p.stat().st_size > 100:
                return p.as_uri()
        return ""

    def resolve_async(self, app: dict) -> None:
        app_id = app["id"]
        existing = self.cached_url(app_id)
        if existing:
            self._cb(app_id, existing)
            return
        with self._flight_lock:
            if app_id in self._in_flight:
                return
            self._in_flight.add(app_id)
        self._pool.submit(self._worker, dict(app))

    def shutdown(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)

    @staticmethod
    def _safe(app_id: str) -> str:
        return re.sub(r"[^a-zA-Z0-9._-]+", "_", app_id)

    def _ensure_metadata(self) -> dict[str, dict]:
        with self._meta_lock:
            if self._meta is not None:
                return self._meta
            meta_file = CACHE_DIR / "dashboard-icons-meta.json"
            raw_data = None
            if meta_file.exists():
                age = time.time() - meta_file.stat().st_mtime
                if age < 86400:
                    try:
                        raw_data = json.loads(meta_file.read_text(encoding="utf-8"))
                    except Exception:
                        raw_data = None
            if raw_data is None:
                try:
                    raw_bytes = _http_get_bytes(DASHBOARD_META_URL, timeout=10)
                    raw_data = json.loads(raw_bytes.decode("utf-8"))
                    CACHE_DIR.mkdir(parents=True, exist_ok=True)
                    meta_file.write_bytes(raw_bytes)
                except Exception:
                    raw_data = {}
            self._meta = raw_data if isinstance(raw_data, dict) else {}
            self._alias_map = {}
            for slug, info in self._meta.items():
                self._alias_map[slug.lower()] = slug
                for alias in info.get("aliases", []) or []:
                    self._alias_map[str(alias).lower()] = slug
            return self._meta

    def _match_dashboard_slug(self, app: dict) -> str:
        meta = self._ensure_metadata()
        if not meta:
            return ""
        candidates = []
        if app.get("icon_slug"):
            candidates.append(app["icon_slug"])
        name = app.get("name", "")
        wid = app.get("winget_id", "")
        clean_name = re.sub(r"\b(\d+(\.\d+)+|lts|desktop|studio|player)\b", "", name, flags=re.I).strip()
        for raw in (name, clean_name, wid.split(".")[-1] if wid else "", app.get("id", "")):
            if not raw:
                continue
            s1 = re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")
            s2 = re.sub(r"[^a-z0-9]+", "", raw.lower())
            candidates.extend([s1, s2])
        for c in candidates:
            if c in meta:
                return c
            if c in self._alias_map:
                return self._alias_map[c]
        return ""

    def _save_icon(self, app_id: str, data: bytes, ext: str) -> str:
        p = ICONS_DIR / f"{self._safe(app_id)}.{ext}"
        p.write_bytes(data)
        return p.as_uri()

    def _worker(self, app: dict) -> None:
        app_id = app["id"]
        try:
            # 1) Dashboard Icons CDN (curated high-res PNGs)
            slug = self._match_dashboard_slug(app)
            if slug:
                try:
                    data = _http_get_bytes(DASHBOARD_PNG_URL.format(slug=slug), timeout=8)
                    if data[:4] == b"\x89PNG" and len(data) > 200:
                        url = self._save_icon(app_id, data, "png")
                        self._cb(app_id, url)
                        return
                except Exception:
                    pass

            # 2) Homepage / Publisher domain favicon (128px PNG)
            domain = _extract_domain(app.get("homepage", ""))
            if domain:
                try:
                    data = _http_get_bytes(GOOGLE_FAVICON_URL.format(domain=urllib.parse.quote(domain)), timeout=8)
                    # Google returns a valid PNG; >300 bytes avoids blank 16x16 defaults
                    if data[:4] == b"\x89PNG" and len(data) > 300:
                        url = self._save_icon(app_id, data, "png")
                        self._cb(app_id, url)
                        return
                except Exception:
                    pass

            # 3) Iconify API (simple-icons / logos / arcticons SVG)
            q_term = re.sub(r"\b(\d+(\.\d+)+|lts)\b", "", app.get("name", ""), flags=re.I).strip()
            if q_term:
                try:
                    raw = _http_get_bytes(ICONIFY_SEARCH_URL.format(query=urllib.parse.quote(q_term)), timeout=8)
                    icons = json.loads(raw.decode("utf-8")).get("icons", [])
                    # Prefer full-color `logos:` first, then `simple-icons:` / `arcticons:` tinted
                    icons.sort(key=lambda i: 0 if i.startswith("logos:") else 1 if i.startswith("simple-icons:") else 2)
                    if icons:
                        prefix, icon_name = icons[0].split(":", 1)
                        svg_url = ICONIFY_SVG_URL.format(prefix=prefix, name=icon_name)
                        if prefix != "logos":
                            tint = urllib.parse.quote(app.get("tint", "#E8E9F0"))
                            svg_url += f"?color={tint}"
                        svg_data = _http_get_bytes(svg_url, timeout=8)
                        if b"<svg" in svg_data[:300]:
                            url = self._save_icon(app_id, svg_data, "svg")
                            self._cb(app_id, url)
                            return
                except Exception:
                    pass
        finally:
            with self._flight_lock:
                self._in_flight.discard(app_id)


class SecurityVerifier:
    """SHA-256 checksum and Windows Authenticode signature verification."""

    @staticmethod
    def sha256_file(path: Path) -> str:
        h = hashlib.sha256()
        with path.open("rb") as fh:
            while chunk := fh.read(1024 * 1024):
                h.update(chunk)
        return h.hexdigest().lower()

    @classmethod
    def verify_sha256(cls, path: Path, expected: str) -> tuple[bool, str]:
        if not expected:
            return True, "No published SHA-256 hash in manifest; skipped hash compare"
        actual = cls.sha256_file(path)
        if actual == expected.strip().lower():
            return True, f"SHA-256 verified ({actual[:12]}...)"
        return False, f"SHA-256 mismatch! Expected {expected[:12]}..., got {actual[:12]}..."

    @staticmethod
    def verify_authenticode(path: Path) -> tuple[bool, str]:
        if sys.platform != "win32":
            return True, "Authenticode skipped (non-Windows)"
        ext = path.suffix.lower()
        if ext in (".zip", ".7z", ".tar", ".gz"):
            return True, "Archive package (no PE Authenticode container)"
        ps_cmd = (
            f"$sig = Get-AuthenticodeSignature -LiteralPath '{str(path).replace(chr(39), chr(39)*2)}'; "
            "$subj = if ($sig.SignerCertificate) { $sig.SignerCertificate.Subject } else { '' }; "
            "[PSCustomObject]@{ Status=$sig.Status.ToString(); Subject=$subj } | ConvertTo-Json -Compress"
        )
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
                timeout=20,
                **_subprocess_kwargs(),
            )
            data = json.loads(proc.stdout.strip() or "{}")
            status = data.get("Status", "Unknown")
            subject = data.get("Subject", "")
            if status == "Valid":
                cn = ""
                m = re.search(r"CN=([^,]+)", subject)
                if m:
                    cn = f" ({m.group(1)})"
                return True, f"Authenticode valid{cn}"
            if status in ("HashMismatch", "NotTrusted"):
                return False, f"Authenticode failed: {status}"
            # NotSigned / UnknownError / Incompatible: warn but do not block —
            # many legitimate installers (OBS, GitHub Desktop, MSYS2) may surface
            # these on Windows 11 depending on catalog version and execution context.
            return True, f"Authenticode warning (non-critical): {status}"
        except Exception as exc:
            return False, f"Authenticode check error: {exc}"


class OfflineRepo:
    """Manages locally cached, verified installers in ~/WinManager/Repo."""

    def __init__(self):
        REPO_DIR.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _app_dir(app_id: str) -> Path:
        safe = re.sub(r"[^a-zA-Z0-9._-]+", "_", app_id)
        return REPO_DIR / safe

    def is_cached(self, app_id: str) -> bool:
        return self.get_cached(app_id) is not None

    def get_cached(self, app_id: str) -> tuple[Path, dict] | None:
        d = self._app_dir(app_id)
        meta_path = d / "manifest.json"
        if not meta_path.exists():
            return None
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            inst_path = d / meta["filename"]
            if inst_path.exists() and inst_path.stat().st_size > 0:
                return inst_path, meta
        except Exception:
            pass
        return None

    def store_installer(self, app_id: str, src_file: Path, meta: dict) -> Path:
        d = self._app_dir(app_id)
        d.mkdir(parents=True, exist_ok=True)
        for old in d.iterdir():
            if old.is_file():
                old.unlink(missing_ok=True)
        dest = d / src_file.name
        shutil.copy2(src_file, dest)
        payload = dict(meta)
        payload["filename"] = dest.name
        payload["cached_at"] = datetime.now().isoformat(timespec="seconds")
        (d / "manifest.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return dest

    def remove(self, app_id: str) -> None:
        d = self._app_dir(app_id)
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)


class AppLauncher:
    """Finds and launches installed Windows applications."""

    @staticmethod
    def open_app(app: dict) -> tuple[bool, str]:
        name = app.get("name", "")
        app_id = app.get("id", "")

        # 1) Check portable installation folder under ~/WinManager/Apps/<app_id>
        portable_dir = APPS_DIR / re.sub(r"[^a-zA-Z0-9._-]+", "_", app_id)
        if portable_dir.is_dir():
            exes = sorted(portable_dir.rglob("*.exe"), key=lambda p: len(p.parts))
            if exes:
                try:
                    os.startfile(str(exes[0]))
                    return True, f"Launched {exes[0].name}"
                except OSError as exc:
                    return False, str(exc)

        # 2) Explicit command hints on PATH
        for hint in app.get("launch_hints", []) or []:
            exe = shutil.which(hint)
            if exe:
                try:
                    subprocess.Popen([exe], creationflags=CREATE_NO_WINDOW)
                    return True, f"Launched {Path(exe).name}"
                except OSError:
                    pass

        # 3) Windows Registry App Paths
        if sys.platform == "win32" and winreg is not None:
            for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                try:
                    with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths") as base:
                        i = 0
                        while True:
                            try:
                                sub = winreg.EnumKey(base, i)
                                i += 1
                            except OSError:
                                break
                            tokens = [t.lower() for t in re.split(r"[^a-zA-Z0-9]+", name) if len(t) >= 2]
                            sub_low = sub.lower()
                            if any(tok in sub_low for tok in tokens):
                                try:
                                    with winreg.OpenKey(base, sub) as sk:
                                        val, _ = winreg.QueryValueEx(sk, "")
                                        exe_path = val.strip().strip('"')
                                        if exe_path and Path(exe_path).exists():
                                            os.startfile(exe_path)
                                            return True, f"Launched {Path(exe_path).name}"
                                except OSError:
                                    pass
                except OSError:
                    pass

        # 4) Start Menu shortcuts (.lnk)
        if sys.platform == "win32":
            start_dirs = [
                Path(os.environ.get("PROGRAMDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
                Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
            ]
            tokens = [t.lower() for t in re.split(r"[^a-zA-Z0-9]+", name) if len(t) >= 2]
            for sd in start_dirs:
                if not sd.is_dir():
                    continue
                for lnk in sd.rglob("*.lnk"):
                    stem_low = lnk.stem.lower()
                    if "uninstall" in stem_low:
                        continue
                    if tokens and all(tok in stem_low for tok in tokens[:2]):
                        try:
                            os.startfile(str(lnk))
                            return True, f"Opened {lnk.stem}"
                        except OSError:
                            pass

        return False, f"Could not locate an executable or shortcut for {name}"


@dataclass
class JobControl:
    app_id: str
    cancel_event: threading.Event = field(default_factory=threading.Event)
    process: subprocess.Popen | None = None
    lock: threading.Lock = field(default_factory=threading.Lock)

    def cancel(self) -> None:
        self.cancel_event.set()
        with self.lock:
            if self.process and self.process.poll() is None:
                try:
                    self.process.terminate()
                except Exception:
                    pass


class InstallEngine:
    """Concurrent 11-state real download/verify/extract/install/PATH pipeline."""

    def __init__(
        self,
        winget: WinGetClient,
        repo: OfflineRepo,
        get_settings: Callable[[], dict],
        on_progress: Callable[[str, str, float], None],
        on_finished: Callable[[str, bool, str, str], None],
        on_log: Callable[[str], None],
    ):
        self.winget = winget
        self.repo = repo
        self._get_settings = get_settings
        self._on_progress = on_progress
        self._on_finished = on_finished
        self._on_log = on_log
        self._concurrency = 3
        self._pool = concurrent.futures.ThreadPoolExecutor(max_workers=self._concurrency, thread_name_prefix="wm-inst")
        self._jobs: dict[str, JobControl] = {}
        self._jobs_lock = threading.Lock()

    def set_concurrency(self, n: int) -> None:
        n = max(1, min(6, int(n)))
        if n == self._concurrency:
            return
        self._concurrency = n
        old_pool = self._pool
        self._pool = concurrent.futures.ThreadPoolExecutor(max_workers=n, thread_name_prefix="wm-inst")
        old_pool.shutdown(wait=False)

    def enqueue(self, app: dict, is_update: bool = False) -> None:
        app_id = app["id"]
        with self._jobs_lock:
            if app_id in self._jobs and not self._jobs[app_id].cancel_event.is_set():
                return
            ctrl = JobControl(app_id=app_id)
            self._jobs[app_id] = ctrl
        self._on_progress(app_id, "QUEUED", 2.0)
        self._pool.submit(self._run_job, dict(app), is_update, ctrl)

    def cancel(self, app_id: str) -> bool:
        with self._jobs_lock:
            ctrl = self._jobs.get(app_id)
        if ctrl:
            ctrl.cancel()
            return True
        return False

    def shutdown(self) -> None:
        with self._jobs_lock:
            ctrls = list(self._jobs.values())
        for c in ctrls:
            c.cancel()
        self._pool.shutdown(wait=False, cancel_futures=True)

    def cache_app(self, app: dict, on_done: Callable[[str, bool, str], None]) -> None:
        """Download and verify an installer into the Offline Repository without installing."""
        def _task():
            app_id = app["id"]
            wid = app.get("winget_id", "")
            settings = self._get_settings()
            temp_dir = TEMP_DIR / f"cache_{re.sub(r'[^a-zA-Z0-9._-]+', '_', app_id)}"
            temp_dir.mkdir(parents=True, exist_ok=True)
            try:
                manifest = self.winget.show_package(wid)
                url = manifest.get("Installer Url", "")
                if not url:
                    on_done(app_id, False, f"No direct download URL published for {app['name']}")
                    return
                fname = self._filename_from_url(url, app_id, manifest.get("Installer Type", ""))
                dest = temp_dir / fname
                self._download_stream(url, dest, None, None)
                if settings.get("verifySha", True):
                    ok, msg = SecurityVerifier.verify_sha256(dest, manifest.get("Installer SHA256", ""))
                    if not ok:
                        on_done(app_id, False, msg)
                        return
                if settings.get("verifyAuth", True):
                    ok, msg = SecurityVerifier.verify_authenticode(dest)
                    if not ok:
                        on_done(app_id, False, msg)
                        return
                self.repo.store_installer(app_id, dest, {
                    "app_id": app_id,
                    "winget_id": wid,
                    "version": manifest.get("Version", app.get("version", "")),
                    "sha256": manifest.get("Installer SHA256", "") or SecurityVerifier.sha256_file(dest),
                    "installer_type": manifest.get("Installer Type", ""),
                    "url": url,
                })
                on_done(app_id, True, f"Cached verified installer for {app['name']}")
            except Exception as exc:
                on_done(app_id, False, f"Cache failed for {app['name']}: {exc}")
            finally:
                shutil.rmtree(temp_dir, ignore_errors=True)

        self._pool.submit(_task)

    @staticmethod
    def _filename_from_url(url: str, app_id: str, inst_type: str) -> str:
        path = urllib.parse.urlparse(url).path
        base = Path(urllib.parse.unquote(path)).name
        if base and "." in base and len(base) <= 96:
            return re.sub(r'[<>:"/\\|?*]+', "_", base)
        ext = ".msi" if inst_type.lower() in ("msi", "wix") else ".zip" if inst_type.lower() in ("zip", "portable") else ".exe"
        return f"{re.sub(r'[^a-zA-Z0-9._-]+', '_', app_id)}{ext}"

    def _download_stream(
        self,
        url: str,
        dest: Path,
        ctrl: JobControl | None,
        progress_cb: Callable[[float], None] | None,
    ) -> None:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=45) as resp, dest.open("wb") as out:
            total = int(resp.headers.get("Content-Length") or 0)
            read_bytes = 0
            last_emit = 0.0
            while True:
                if ctrl and ctrl.cancel_event.is_set():
                    raise InterruptedError("Cancelled by user")
                chunk = resp.read(65536)
                if not chunk:
                    break
                out.write(chunk)
                read_bytes += len(chunk)
                now = time.monotonic()
                if progress_cb and (now - last_emit >= 0.08 or (total and read_bytes >= total)):
                    pct = (read_bytes / total) if total > 0 else min(0.95, read_bytes / (40 * 1024 * 1024))
                    progress_cb(pct)
                    last_emit = now

    def _run_subprocess(self, cmd: list[str], ctrl: JobControl, timeout: int = 600) -> tuple[int, str]:
        kw = {"stdout": subprocess.PIPE, "stderr": subprocess.STDOUT, "text": True, "encoding": "utf-8", "errors": "replace"}
        if CREATE_NO_WINDOW:
            kw["creationflags"] = CREATE_NO_WINDOW
        proc = subprocess.Popen(cmd, **kw)
        with ctrl.lock:
            ctrl.process = proc
        try:
            deadline = time.monotonic() + timeout
            while proc.poll() is None:
                if ctrl.cancel_event.is_set():
                    proc.terminate()
                    raise InterruptedError("Cancelled by user")
                if time.monotonic() > deadline:
                    proc.terminate()
                    raise TimeoutError("Installer timed out")
                time.sleep(0.25)
            out = proc.stdout.read() if proc.stdout else ""
            return proc.returncode or 0, out
        finally:
            with ctrl.lock:
                ctrl.process = None

    def _run_job(self, app: dict, is_update: bool, ctrl: JobControl) -> None:
        app_id = app["id"]
        name = app["name"]
        wid = app.get("winget_id", "")
        settings = self._get_settings()
        temp_dir = TEMP_DIR / re.sub(r"[^a-zA-Z0-9._-]+", "_", app_id)
        temp_dir.mkdir(parents=True, exist_ok=True)
        local_file: Path | None = None
        used_cache = False
        inst_type = ""
        expected_sha = ""
        resolved_version = app.get("available_version") or app.get("version") or ""
        extracted_dir: Path | None = None

        try:
            # 1. RESOLVING
            if ctrl.cancel_event.is_set():
                raise InterruptedError("Cancelled")
            self._on_progress(app_id, "RESOLVING", 6.0)

            cached = self.repo.get_cached(app_id)
            if cached and settings.get("offlineFirst", False):
                local_file, meta = cached
                used_cache = True
                inst_type = (meta.get("installer_type") or "").lower()
                expected_sha = meta.get("sha256", "")
                resolved_version = meta.get("version", resolved_version)
                self._on_log(f"{name}: resolved from Offline Repository")
            else:
                manifest = self.winget.show_package(wid)
                url = manifest.get("Installer Url", "")
                inst_type = (manifest.get("Installer Type") or "").lower()
                expected_sha = manifest.get("Installer SHA256", "")
                resolved_version = manifest.get("Version", resolved_version)

                # 2. DOWNLOADING
                if ctrl.cancel_event.is_set():
                    raise InterruptedError("Cancelled")
                self._on_progress(app_id, "DOWNLOADING", 10.0)
                if url:
                    fname = self._filename_from_url(url, app_id, inst_type)
                    local_file = temp_dir / fname
                    try:
                        self._download_stream(
                            url,
                            local_file,
                            ctrl,
                            lambda frac: self._on_progress(app_id, "DOWNLOADING", 10.0 + frac * 58.0),
                        )
                    except InterruptedError:
                        raise
                    except Exception as dl_err:
                        # Fallback to offline cache if download fails
                        if cached:
                            local_file, meta = cached
                            used_cache = True
                            inst_type = (meta.get("installer_type") or "").lower()
                            expected_sha = meta.get("sha256", "")
                            self._on_log(f"{name}: download failed ({dl_err}), falling back to Offline Repository")
                        else:
                            local_file = None
                            self._on_log(f"{name}: direct download unavailable ({dl_err}), delegating to WinGet")
                elif cached:
                    local_file, meta = cached
                    used_cache = True
                    inst_type = (meta.get("installer_type") or "").lower()
                    expected_sha = meta.get("sha256", "")

            # 3. VERIFYING_DOWNLOAD
            if ctrl.cancel_event.is_set():
                raise InterruptedError("Cancelled")
            self._on_progress(app_id, "VERIFYING_DOWNLOAD", 72.0)
            if local_file and local_file.exists():
                if settings.get("verifySha", True):
                    ok, msg = SecurityVerifier.verify_sha256(local_file, expected_sha)
                    self._on_log(f"{name}: {msg}")
                    if not ok:
                        raise RuntimeError(msg)
                if settings.get("verifyAuth", True):
                    ok, msg = SecurityVerifier.verify_authenticode(local_file)
                    self._on_log(f"{name}: {msg}")
                    if not ok:
                        raise RuntimeError(msg)
                if app.get("cached") and not used_cache:
                    self.repo.store_installer(app_id, local_file, {
                        "app_id": app_id,
                        "winget_id": wid,
                        "version": resolved_version,
                        "sha256": expected_sha or SecurityVerifier.sha256_file(local_file),
                        "installer_type": inst_type,
                    })

            # 4. EXTRACTING
            if ctrl.cancel_event.is_set():
                raise InterruptedError("Cancelled")
            self._on_progress(app_id, "EXTRACTING", 78.0)
            is_zip = local_file is not None and (local_file.suffix.lower() == ".zip" or inst_type == "zip")
            if is_zip and local_file is not None:
                extracted_dir = APPS_DIR / re.sub(r"[^a-zA-Z0-9._-]+", "_", app_id)
                if extracted_dir.exists():
                    shutil.rmtree(extracted_dir, ignore_errors=True)
                extracted_dir.mkdir(parents=True, exist_ok=True)
                with zipfile.ZipFile(local_file, "r") as zf:
                    zf.extractall(extracted_dir)
                self._on_log(f"{name}: extracted archive to {extracted_dir}")

            # 5. INSTALLING
            if ctrl.cancel_event.is_set():
                raise InterruptedError("Cancelled")
            self._on_progress(app_id, "INSTALLING", 85.0)
            silent = settings.get("silent", True)
            installed_ok = False

            if is_zip and extracted_dir and extracted_dir.exists():
                # Look if the zip actually wraps an MSI/EXE installer or is truly portable
                nested_msi = list(extracted_dir.rglob("*.msi"))
                if nested_msi and not app.get("source") == "Portable":
                    cmd = ["msiexec", "/i", str(nested_msi[0])] + (["/qn", "/norestart"] if silent else [])
                    rc, _ = self._run_subprocess(cmd, ctrl)
                    installed_ok = rc in (0, 3010)
                else:
                    installed_ok = True
            elif local_file and local_file.exists() and (
                local_file.suffix.lower() == ".msi" or inst_type in ("msi", "wix", "nullsoft", "inno", "exe", "burn")
            ):
                ext = local_file.suffix.lower()
                if ext == ".msi" or inst_type in ("msi", "wix"):
                    cmd = ["msiexec", "/i", str(local_file)] + (["/qn", "/norestart"] if silent else [])
                    rc, out = self._run_subprocess(cmd, ctrl)
                    if rc in (0, 3010):
                        installed_ok = True
                    elif rc in (1602, 1223):
                        raise InterruptedError("Installer cancelled by user")
                elif inst_type == "inno":
                    cmd = [str(local_file)] + (["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"] if silent else [])
                    rc, _ = self._run_subprocess(cmd, ctrl)
                    if rc in (0, 3010):
                        installed_ok = True
                    elif rc in (1602, 1223):
                        raise InterruptedError("Installer cancelled by user")
                elif inst_type == "nullsoft":
                    cmd = [str(local_file)] + (["/S"] if silent else [])
                    rc, _ = self._run_subprocess(cmd, ctrl)
                    if rc in (0, 3010):
                        installed_ok = True
                    elif rc in (1602, 1223):
                        raise InterruptedError("Installer cancelled by user")
                else:
                    # Generic exe / burn installer: try common silent flags in order,
                    # fall through to WinGet if none succeed.
                    silent_attempts = (
                        ["-s"],
                        ["/S"],
                        ["/SILENT"],
                        ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                        ["/quiet", "/norestart"],
                    ) if silent else ([],)
                    for flags in silent_attempts:
                        if ctrl.cancel_event.is_set():
                            raise InterruptedError("Cancelled")
                        try:
                            rc, _ = self._run_subprocess([str(local_file)] + list(flags), ctrl, timeout=90)
                        except TimeoutError:
                            rc = -1
                            continue
                        if rc in (0, 3010):
                            installed_ok = True
                            break
                        if rc in (1602, 1223):
                            raise InterruptedError("Installer cancelled by user")
                    # If none of the silent flags worked, let WinGet take over below
                    if not installed_ok:
                        self._on_log(f"{name}: direct exe install unsuccessful (rc={rc}), delegating to WinGet")

            # Use official WinGet CLI when package uses custom exe/burn/msix or when direct installer failed and online
            if not installed_ok and wid and self.winget.is_available():
                verb = "upgrade" if is_update else "install"
                cmd = [
                    "winget", verb, "--id", wid, "--exact",
                    "--accept-package-agreements", "--accept-source-agreements",
                    "--disable-interactivity",
                ]
                cmd.append("--silent" if silent else "--interactive")
                rc, out = self._run_subprocess(cmd, ctrl)
                # 0 = success, -1978335189 (0x8A15002B) = already installed / no applicable upgrade
                if rc == 0 or "already installed" in out.lower() or "no available upgrade" in out.lower():
                    installed_ok = True
                else:
                    tail = " | ".join([l.strip() for l in out.splitlines() if l.strip()][-3:])
                    raise RuntimeError(f"WinGet exited with code {rc}" + (f": {tail}" if tail else ""))

            if not installed_ok:
                raise RuntimeError(f"Installation failed for {name}")

            # 6. CONFIGURING_PATH
            if ctrl.cancel_event.is_set():
                raise InterruptedError("Cancelled")
            self._on_progress(app_id, "CONFIGURING_PATH", 92.0)
            if is_zip and extracted_dir and extracted_dir.exists():
                add_user_path_entry(extracted_dir)
            refresh_process_path()

            # 7. VERIFYING_INSTALLATION
            if ctrl.cancel_event.is_set():
                raise InterruptedError("Cancelled")
            self._on_progress(app_id, "VERIFYING_INSTALLATION", 95.0)
            if is_zip and extracted_dir:
                if not any(extracted_dir.rglob("*.exe")):
                    raise RuntimeError("No executable found after archive extraction")

            # 8. CLEANING_UP
            self._on_progress(app_id, "CLEANING_UP", 98.0)
            shutil.rmtree(temp_dir, ignore_errors=True)

            # 9. COMPLETED
            self._on_finished(app_id, True, resolved_version, "")
        except InterruptedError as exc:
            shutil.rmtree(temp_dir, ignore_errors=True)
            self._on_finished(app_id, False, "", f"CANCELLED:{exc}")
        except Exception as exc:
            shutil.rmtree(temp_dir, ignore_errors=True)
            self._on_finished(app_id, False, "", str(exc))
        finally:
            with self._jobs_lock:
                self._jobs.pop(app_id, None)
