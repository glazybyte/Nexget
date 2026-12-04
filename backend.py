"""Backend for Nexget: connects the PySide6 QML UI to the real Windows
package management, marketplace search, icon lookup, security verification,
offline caching, and 11-state installation engine in engine.py.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import threading
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import (
    QAbstractListModel,
    QCoreApplication,
    QModelIndex,
    QObject,
    QStandardPaths,
    QTimer,
    QUrl,
    Property,
    Qt,
    Signal,
    Slot,
)

from engine import (
    CACHE_DIR,
    HOME,
    AppLauncher,
    IconResolver,
    InstallEngine,
    OfflineRepo,
    WinGetClient,
    _infer_category,
    _make_mono,
    _pick_tint,
    is_admin,
    refresh_process_path,
    request_elevation,
    set_windows_startup,
)

STATES = (
    "QUEUED",
    "RESOLVING",
    "DOWNLOADING",
    "VERIFYING_DOWNLOAD",
    "EXTRACTING",
    "INSTALLING",
    "CONFIGURING_PATH",
    "VERIFYING_INSTALLATION",
    "CLEANING_UP",
    "COMPLETED",
    "FAILED",
)
SOURCES = ("All", "WinGet", "Direct / MSI", "Portable")
TOOLS = ("python", "node", "git", "java", "go", "rustc", "docker", "dotnet")


def _downloads_dir() -> Path:
    """The user's real Downloads folder (honours relocated folders such as F:\\Downloads)."""
    loc = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation)
    return Path(loc) if loc else Path.home() / "Downloads"


def _slug(name: str) -> str:
    return re.sub(r"[^\w\-. ]+", "", name).strip() or "profile"


def _app(
    id: str,
    name: str,
    mono: str,
    tint: str,
    cat: str,
    source: str,
    desc: str,
    winget_id: str = "",
    homepage: str = "",
    icon_slug: str = "",
    aliases: list[str] | None = None,
    launch_hints: list[str] | None = None,
    status: str = "available",
    progress: float = 0.0,
    marketplace: bool = False,
) -> dict:
    return dict(
        id=id,
        name=name,
        mono=mono,
        tint=tint,
        category=cat,
        source=source,
        desc=desc,
        winget_id=winget_id,
        homepage=homepage,
        icon_slug=icon_slug,
        aliases=list(aliases or []),
        launch_hints=list(launch_hints or []),
        iconUrl="",
        status=status,
        progress=progress,
        prev=status,
        stage="",
        cached=False,
        version="",
        available_version="",
        lastError="",
        marketplace=marketplace,
        _matched_queries=set(),
    )


CATEGORIES = [
    dict(name="Browsers", eg="Chrome, Firefox, Brave", icon="browsers"),
    dict(name="Development", eg="VS Code, Git, Python", icon="dev"),
    dict(name="AI / ML", eg="Ollama, LM Studio, CUDA", icon="ai"),
    dict(name="Cybersecurity", eg="Wireshark, Nmap, Burp", icon="sec"),
    dict(name="Gaming", eg="Steam, Discord, GOG", icon="game"),
    dict(name="Multimedia", eg="VLC, OBS, HandBrake", icon="mm"),
    dict(name="Utilities", eg="7-Zip, PowerToys, Everything", icon="ut"),
]
PROFILES = [
    dict(
        name="Developer",
        icon="dev",
        apps=["vscode", "git", "python", "node", "docker"],
        desc="Editor, version control, runtimes and containers for everyday coding.",
    ),
    dict(
        name="AI / ML",
        icon="ai",
        apps=["python", "ollama", "docker", "vscode"],
        desc="Local LLM tooling plus a Python and container base for experiments.",
    ),
    dict(
        name="Gaming",
        icon="game",
        apps=["steam", "discord", "obs", "vlc"],
        desc="Game launcher, voice chat, streaming and a media player.",
    ),
    dict(
        name="Security Lab",
        icon="sec",
        apps=["wireshark", "nmap", "vscode", "docker"],
        desc="Traffic analysis and network auditing tools, ready for a lab setup.",
    ),
]
DEFAULT_SETTINGS = dict(
    verifySha=True,
    verifyAuth=True,
    silent=True,
    autoUpdate=False,
    offlineFirst=False,
    startup=False,
)


def _curated_apps() -> list[dict]:
    return [
        _app("vscode", "VS Code", "VS", "#4FA8FF", "Development", "WinGet",
             "Code editor.", "Microsoft.VisualStudioCode", "https://code.visualstudio.com/",
             "visual-studio-code", ["Visual Studio Code"], ["code"]),
        _app("git", "Git", "Gt", "#FF7A59", "Development", "WinGet",
             "Version control.", "Git.Git", "https://git-scm.com/",
             "git", ["Git"], ["git"]),
        _app("python", "Python 3.13", "Py", "#FFD25E", "Development", "WinGet",
             "Python runtime.", "Python.Python.3.13", "https://www.python.org/",
             "python", ["Python 3.13", "Python 3.12", "Python.Python"], ["python", "py"]),
        _app("node", "Node.js LTS", "Nd", "#6EDC8C", "Development", "WinGet",
             "JavaScript runtime.", "OpenJS.NodeJS.LTS", "https://nodejs.org/",
             "nodejs", ["Node.js", "OpenJS.NodeJS"], ["node"]),
        _app("7zip", "7-Zip", "7z", "#C4C8DA", "Utilities", "Direct / MSI",
             "File archiver.", "7zip.7zip", "https://www.7-zip.org/",
             "7zip", ["7-Zip"], ["7zFM", "7z"]),
        _app("ollama", "Ollama", "Ol", "#E8E9F0", "AI / ML", "WinGet",
             "Run Llama, Mistral and other open LLMs locally with a single command.",
             "Ollama.Ollama", "https://ollama.com/", "ollama", ["Ollama"], ["ollama app", "ollama"]),
        _app("docker", "Docker Desktop", "Dk", "#4FA8FF", "Development", "Direct / MSI",
             "Build, ship and run containers with WSL 2 integration and Compose.",
             "Docker.DockerDesktop", "https://www.docker.com/", "docker", ["Docker Desktop"], ["Docker Desktop"]),
        _app("wireshark", "Wireshark", "Ws", "#5EC8FF", "Cybersecurity", "Direct / MSI",
             "Capture and inspect network traffic with a leading protocol analyzer.",
             "WiresharkFoundation.Wireshark", "https://www.wireshark.org/",
             "wireshark", ["Wireshark"], ["wireshark"]),
        _app("nmap", "Nmap", "Nm", "#8F9BFF", "Cybersecurity", "WinGet",
             "Network discovery and security auditing.",
             "Insecure.Nmap", "https://nmap.org/", "nmap", ["Nmap"], ["zenmap", "nmap"]),
        _app("brave", "Brave", "Br", "#FF8A5E", "Browsers", "WinGet",
             "Privacy-focused Chromium browser.",
             "Brave.Brave", "https://brave.com/", "brave",
             ["Brave", "BraveSoftware Brave-Browser"], ["brave"]),
        _app("firefox", "Firefox", "Ff", "#FF9F4A", "Browsers", "WinGet",
             "Open-source browser from Mozilla.",
             "Mozilla.Firefox", "https://www.firefox.com/", "firefox", ["Mozilla Firefox"], ["firefox"]),
        _app("steam", "Steam", "St", "#7FB5FF", "Gaming", "Direct / MSI",
             "Game library and store client.",
             "Valve.Steam", "https://store.steampowered.com/", "steam", ["Steam"], ["steam"]),
        _app("discord", "Discord", "Dc", "#8C9EFF", "Gaming", "WinGet",
             "Voice, video and text chat for communities.",
             "Discord.Discord", "https://discord.com/", "discord", ["Discord"], ["Discord"]),
        _app("vlc", "VLC", "Vl", "#FFAA3B", "Multimedia", "WinGet",
             "Plays nearly any media format.",
             "VideoLAN.VLC", "https://www.videolan.org/", "vlc", ["VLC media player"], ["vlc"]),
        _app("obs", "OBS Studio", "Ob", "#B9C0D4", "Multimedia", "WinGet",
             "Screen recording and live streaming.",
             "OBSProject.OBSStudio", "https://obsproject.com/", "obs-studio", ["OBS Studio"], ["obs64"]),
        _app("github-desktop", "GitHub Desktop", "GH", "#6E7681", "Development", "WinGet",
             "Git GUI client by GitHub — visual branch, commit and PR management.",
             "GitHub.GitHubDesktop", "https://desktop.github.com/", "github-desktop",
             ["GitHub Desktop"], ["GitHub Desktop"]),
        _app("msys2", "MSYS2", "M2", "#4CAF50", "Development", "WinGet",
             "Unix-like build environment for Windows — bash, pacman, GCC, MinGW-w64.",
             "MSYS2.MSYS2", "https://www.msys2.org/", "msys2",
             ["MSYS2", "msys64", "Git Bash (MSYS2 Shell)"], ["msys2", "mintty", "bash"]),
        _app("everything", "Everything", "Ev", "#7DE0A8", "Utilities", "Portable",
             "Instant file name search.",
             "voidtools.Everything", "https://www.voidtools.com/", "everything", ["Everything"], ["Everything"]),
        _app("powertoys", "PowerToys", "Pt", "#FFD25E", "Utilities", "WinGet",
             "Productivity utilities for Windows.",
             "Microsoft.PowerToys", "https://learn.microsoft.com/windows/powertoys/",
             "powertoys", ["PowerToys"], ["PowerToys"]),
    ]


class AppListModel(QAbstractListModel):
    ROLES = [
        "appId",
        "name",
        "mono",
        "tint",
        "iconUrl",
        "status",
        "stage",
        "progress",
        "desc",
        "category",
        "source",
        "cached",
        "inCart",
        "wingetId",
        "version",
        "marketplace",
        "picked",
    ]

    def __init__(self, store: "AppStore", kind: str):
        super().__init__(store)
        self._s, self._kind, self._rows = store, kind, []
        self.refresh()
        store.membership.connect(self.refresh)
        store.ticked.connect(self._on_tick)
        store.cartChanged.connect(self._on_cart)
        if kind == "migration":
            store.pickedChanged.connect(self.refresh)

    def _matches_query(self, a: dict, q: str) -> bool:
        if not q:
            return True
        ql = q.lower()
        if ql in a["name"].lower() or ql in a["id"].lower() or ql in a.get("winget_id", "").lower():
            return True
        if any(ql in al.lower() for al in a.get("aliases", [])):
            return True
        if ql in a.get("_matched_queries", set()):
            return True
        return False

    def _match(self, a: dict) -> bool:
        s, k = self._s, self._kind
        if k in ("all", "migration"):
            return True
        if k == "updates":
            return a["status"] == "update"
        if k == "queue":
            return a["status"] == "installing"
        if not self._matches_query(a, s._query):
            return False
        if s._source != "All" and a["source"] != s._source:
            return False
        if k == "installed":
            return a["status"] != "available"
        if k == "recommended":
            return a["status"] == "available" and (not s._selected or a["category"] in s._selected)
        if k == "catalog":  # empty filter list == "All"
            if a.get("marketplace"):
                # Show marketplace search hits for the active query even if category chips are set
                return bool(s._query and s._query.lower() in a.get("_matched_queries", set())) or (
                    not s._query and (not s._filters or a["category"] in s._filters)
                )
            return not s._filters or a["category"] in s._filters
        return False

    def refresh(self):
        self.beginResetModel()
        rows = [a for a in self._s._apps if self._match(a)]
        if self._kind == "recommended":
            rows = rows[:3]
        elif self._kind == "migration":
            picked_order = {aid: idx for idx, aid in enumerate(self._s._picked)}
            rows.sort(key=lambda a: (0, picked_order[a["id"]]) if a["id"] in picked_order else (1, a["name"].lower()))
        self._rows = rows
        self.endResetModel()

    def _on_tick(self, app_id: str):
        for i, a in enumerate(self._rows):
            if a["id"] == app_id:
                self.dataChanged.emit(self.index(i), self.index(i))

    def _on_cart(self):
        if self._rows:
            role = Qt.UserRole + 1 + self.ROLES.index("inCart")
            self.dataChanged.emit(self.index(0), self.index(len(self._rows) - 1), [role])

    def rowCount(self, parent=QModelIndex()):
        return len(self._rows)

    def roleNames(self):
        return {Qt.UserRole + 1 + i: r.encode() for i, r in enumerate(self.ROLES)}

    def data(self, index, role):
        if not index.isValid():
            return None
        key = self.ROLES[role - Qt.UserRole - 1]
        row = self._rows[index.row()]
        if key == "inCart":
            return row["id"] in self._s._cart
        if key == "picked":
            return row["id"] in self._s._picked
        if key == "appId":
            return row["id"]
        if key == "wingetId":
            return row.get("winget_id", "")
        return row.get(key, "")


class AppStore(QObject):
    membership = Signal()
    ticked = Signal(str)
    countChanged = Signal()
    selectedChanged = Signal()
    profilesChanged = Signal()
    highlightChanged = Signal()
    cartChanged = Signal()
    pageChanged = Signal()
    filtersChanged = Signal()
    onboardedChanged = Signal()
    logChanged = Signal()
    settingsChanged = Signal()
    toolsChanged = Signal()
    blueprintsChanged = Signal()
    searchingChanged = Signal()
    checkingUpdatesChanged = Signal()
    pickedChanged = Signal()
    detectingChanged = Signal()

    # Thread-safe internal signals from worker threads to GUI thread
    _sigProgress = Signal(str, str, float)
    _sigFinished = Signal(str, bool, str, str)
    _sigLog = Signal(str)
    _sigIcon = Signal(str, str)
    _sigScanDone = Signal(object, object)
    _sigSearchDone = Signal(str, object)
    _sigCacheDone = Signal(str, bool, str)
    _sigBlueprintApp = Signal(object)
    _sigDetected = Signal(object, object)
    _sigImportedProfile = Signal(str, str, object)

    def __init__(self):
        super().__init__()
        HOME.mkdir(parents=True, exist_ok=True)
        CACHE_DIR.mkdir(parents=True, exist_ok=True)

        self._selected: list[str] = []
        self._page = "All Apps"
        self._filters: list[str] = []
        self._cart: list[str] = []
        self._picked: list[str] = []
        self._source = "All"
        self._query = ""
        self._onboarded = False
        self._log: list[str] = []
        self._settings = dict(DEFAULT_SETTINGS)
        self._concurrency = 3
        self._last_export = ""
        self._bps: list[dict] = []
        self._tools: list[dict] = []
        self._path: list[dict] = []
        self._searching = False
        self._checking_updates = False
        self._detecting = False
        self._installed_by_wid: dict[str, dict] = {}
        self._upgrades_by_wid: dict[str, dict] = {}
        self._search_cache: dict[str, list[dict]] = {}
        self._search_seq = 0

        self._apps = _curated_apps()
        self._load_state()
        self._load_extra_apps()

        # Real engine components
        self._winget = WinGetClient()
        self._repo = OfflineRepo()
        self._icons = IconResolver(lambda aid, url: self._sigIcon.emit(aid, url))
        self._engine = InstallEngine(
            winget=self._winget,
            repo=self._repo,
            get_settings=lambda: dict(self._settings),
            on_progress=lambda aid, st, pct: self._sigProgress.emit(aid, st, pct),
            on_finished=lambda aid, ok, ver, err: self._sigFinished.emit(aid, ok, ver, err),
            on_log=lambda msg: self._sigLog.emit(msg),
        )
        self._engine.set_concurrency(self._concurrency)

        for a in self._apps:
            a["cached"] = self._repo.is_cached(a["id"])
            cached_icon = self._icons.cached_url(a["id"])
            if cached_icon:
                a["iconUrl"] = cached_icon

        self._sigProgress.connect(self._on_engine_progress)
        self._sigFinished.connect(self._on_engine_finished)
        self._sigLog.connect(self._add_log)
        self._sigIcon.connect(self._on_icon_ready)
        self._sigScanDone.connect(self._on_scan_done)
        self._sigSearchDone.connect(self._on_search_done)
        self._sigCacheDone.connect(self._on_cache_done)
        self._sigBlueprintApp.connect(self._on_blueprint_app_resolved)
        self._sigDetected.connect(self._on_apps_detected)
        self._sigImportedProfile.connect(self._on_imported_profile_ready)

        self._scan_tools()
        self._scan_bps()
        self._export = dict(name="", path="")
        self._highlight: list[str] = []
        self._load_profiles()

        self.installed = AppListModel(self, "installed")
        self.recommended = AppListModel(self, "recommended")
        self.catalog = AppListModel(self, "catalog")
        self.updates = AppListModel(self, "updates")
        self.queue = AppListModel(self, "queue")
        self.everything = AppListModel(self, "all")
        self.migration = AppListModel(self, "migration")

        self.countChanged.connect(self.profilesChanged)
        self.cartChanged.connect(self.profilesChanged)

        # Debounced online marketplace search timer
        self._search_timer = QTimer(self, singleShot=True, interval=350)
        self._search_timer.timeout.connect(self._execute_marketplace_search)

        # Background auto-update timer (checks every 30 minutes if enabled)
        self._auto_update_timer = QTimer(self, interval=30 * 60 * 1000)
        self._auto_update_timer.timeout.connect(self._on_auto_update_tick)
        if self._settings.get("autoUpdate"):
            self._auto_update_timer.start()

        self._elevated = is_admin()
        self._add_log(
            "Running with Administrator privileges (unattended batch installs enabled)"
            if self._elevated
            else "Running without Administrator privileges (some installers may prompt for UAC)"
        )

        # Kick off online icon resolution for curated apps + initial PC scan
        for a in self._apps:
            if not a["iconUrl"]:
                self._icons.resolve_async(a)
        self.checkUpdates()

        if (app_inst := QCoreApplication.instance()) is not None:
            app_inst.aboutToQuit.connect(self.shutdown)

    @Slot()
    def shutdown(self):
        self._search_timer.stop()
        self._auto_update_timer.stop()
        self._engine.shutdown()
        self._icons.shutdown()

    @Slot()
    def relaunchElevated(self):
        if request_elevation(Path(__file__).resolve().parent / "main.py", []):
            if (app_inst := QCoreApplication.instance()) is not None:
                app_inst.quit()

    # ---- models / constants ----------------------------------------------
    @Property(QObject, constant=True)
    def installedModel(self): return self.installed
    @Property(QObject, constant=True)
    def recommendedModel(self): return self.recommended
    @Property(QObject, constant=True)
    def catalogModel(self): return self.catalog
    @Property(QObject, constant=True)
    def updatesModel(self): return self.updates
    @Property(QObject, constant=True)
    def queueModel(self): return self.queue
    @Property(QObject, constant=True)
    def allModel(self): return self.everything
    @Property(QObject, constant=True)
    def migrationModel(self): return self.migration
    @Property("QVariantList", constant=True)
    def categories(self): return CATEGORIES
    @Property("QStringList", constant=True)
    def states(self): return list(STATES[:10])
    @Property("QStringList", constant=True)
    def sources(self): return list(SOURCES)
    @Property(str, constant=True)
    def repoPath(self): return str(HOME / "Repo")
    @Property(str, constant=True)
    def downloadsPath(self): return _downloads_dir().as_uri()
    @Property(bool, constant=True)
    def isElevated(self): return self._elevated

    # ---- reactive state ---------------------------------------------------
    @Property(str, notify=pageChanged)
    def page(self): return self._page
    @Property("QStringList", notify=filtersChanged)
    def filters(self): return self._filters
    @Property(str, notify=filtersChanged)
    def source(self): return self._source
    @Property(bool, notify=onboardedChanged)
    def onboarded(self): return self._onboarded
    @Property("QStringList", notify=selectedChanged)
    def selected(self): return self._selected
    @Property("QStringList", notify=logChanged)
    def log(self): return self._log
    @Property("QVariantMap", notify=settingsChanged)
    def settings(self): return dict(self._settings)
    @Property(int, notify=settingsChanged)
    def concurrency(self): return self._concurrency
    @Property("QVariantList", notify=toolsChanged)
    def toolchains(self): return self._tools
    @Property("QVariantList", notify=toolsChanged)
    def pathEntries(self): return self._path
    @Property("QVariantList", notify=blueprintsChanged)
    def blueprints(self): return self._bps
    @Property(str, notify=blueprintsChanged)
    def lastExport(self): return self._last_export
    @Property(int, notify=cartChanged)
    def cartCount(self): return len(self._cart)
    @Property(bool, notify=searchingChanged)
    def searching(self): return self._searching
    @Property(bool, notify=checkingUpdatesChanged)
    def checkingUpdates(self): return self._checking_updates
    @Property(int, notify=pickedChanged)
    def pickedCount(self): return len(self._picked)
    @Property("QStringList", notify=pickedChanged)
    def pickedIds(self): return list(self._picked)
    @Property(bool, notify=detectingChanged)
    def detecting(self): return self._detecting

    @Property("QVariantList", notify=cartChanged)
    def cartApps(self):
        return [
            dict(
                id=a["id"],
                name=a["name"],
                mono=a["mono"],
                tint=a["tint"],
                iconUrl=a.get("iconUrl", ""),
                category=a["category"],
            )
            for i in self._cart
            if (a := self._find(i))
        ]

    @Property(int, notify=countChanged)
    def updateCount(self): return self._count("update")
    @Property(int, notify=countChanged)
    def queueCount(self): return self._count("installing")
    @Property(int, notify=countChanged)
    def installedCount(self): return sum(a["status"] != "available" for a in self._apps)

    @Property("QVariantList", notify=profilesChanged)
    def profiles(self):
        out = []
        for p in self._all_profiles():
            apps = [a for i in p["apps"] if (a := self._find(i))]
            miss = [a for a in apps if a["status"] == "available"]
            out.append(
                dict(
                    name=p["name"],
                    desc=p["desc"],
                    icon=p["icon"],
                    custom=p.get("custom", False),
                    total=len(apps),
                    names=", ".join(a["name"] for a in apps),
                    icons=[
                        dict(mono=a["mono"], tint=a["tint"], iconUrl=a.get("iconUrl", ""), name=a["name"])
                        for a in apps
                    ],
                    missing=len(miss),
                    inCart=sum(a["id"] in self._cart for a in miss),
                )
            )
        return out

    @Property("QStringList", notify=highlightChanged)
    def highlighted(self): return self._highlight

    @Property("QVariantMap", notify=profilesChanged)
    def profileExport(self): return dict(self._export)

    # ---- navigation / filters / marketplace search -----------------------
    @Slot(str)
    def go(self, page: str):
        self._page = page
        self.pageChanged.emit()
        self.filtersChanged.emit()
        self.membership.emit()

    @Slot(str)
    def setSource(self, s: str):
        self._source = s
        self.filtersChanged.emit()
        self.membership.emit()

    def _local_matches_exist(self, q: str) -> bool:
        ql = q.strip().lower()
        if not ql:
            return True
        for a in self._apps:
            if a.get("marketplace") and ql not in a.get("_matched_queries", set()):
                continue
            if ql in a["name"].lower() or ql in a["id"].lower() or ql in a.get("winget_id", "").lower():
                return True
            if any(ql in al.lower() for al in a.get("aliases", [])):
                return True
        return False

    @Slot(str)
    def setQuery(self, q: str):
        self._query = q.strip()
        if not self._query:
            self._search_timer.stop()
            self._set_searching(False)
            self._set_highlight([])
            self._prune_idle_marketplace_apps()
            self.membership.emit()
            return

        self.membership.emit()
        if len(self._query) >= 2 and not self._local_matches_exist(self._query):
            ql = self._query.lower()
            if ql in self._search_cache:
                self._apply_search_results(self._query, self._search_cache[ql])
            else:
                self._set_searching(True)
                self._search_timer.start()
        else:
            self._search_timer.stop()
            self._set_searching(False)

    @Slot(str)
    def searchMarketplace(self, q: str):
        q = q.strip()
        if len(q) < 2:
            return
        self._query = q
        self._search_timer.stop()
        ql = q.lower()
        if ql in self._search_cache:
            self._apply_search_results(q, self._search_cache[ql])
        else:
            self._set_searching(True)
            self._execute_marketplace_search()

    def _execute_marketplace_search(self):
        q = self._query.strip()
        if len(q) < 2:
            self._set_searching(False)
            return
        self._search_seq += 1
        seq = self._search_seq

        def _worker():
            results = self._winget.search_marketplace(q, limit=9)
            if seq == self._search_seq:
                self._sigSearchDone.emit(q, results)

        threading.Thread(target=_worker, daemon=True, name="wm-search").start()

    @Slot(str, object)
    def _on_search_done(self, query: str, results: list):
        self._search_cache[query.lower()] = results
        if self._query.strip().lower() == query.lower():
            self._apply_search_results(query, results)
        self._set_searching(False)

    def _apply_search_results(self, query: str, results: list[dict]):
        ql = query.lower()
        added = 0
        for item in results:
            existing = self._find_by_winget(item["winget_id"]) or self._find(item["id"])
            if existing:
                existing["_matched_queries"].add(ql)
                continue
            entry = _app(
                id=item["id"],
                name=item["name"],
                mono=item["mono"],
                tint=item["tint"],
                cat=item["category"],
                source=item["source"],
                desc=item["desc"],
                winget_id=item["winget_id"],
                homepage=item.get("homepage", ""),
                icon_slug=item.get("icon_slug", ""),
                marketplace=True,
            )
            entry["version"] = item.get("version", "")
            entry["_matched_queries"].add(ql)
            entry["cached"] = self._repo.is_cached(entry["id"])
            self._sync_single_app_status(entry)
            cached_icon = self._icons.cached_url(entry["id"])
            if cached_icon:
                entry["iconUrl"] = cached_icon
            else:
                self._icons.resolve_async(entry)
            self._apps.append(entry)
            added += 1
        if results:
            self._add_log(f"Marketplace search '{query}': found {len(results)} package(s)")
        elif not self._local_matches_exist(query):
            self._add_log(f"Marketplace search '{query}': no WinGet packages matched")
        self.membership.emit()
        if added:
            self.countChanged.emit()

    def _prune_idle_marketplace_apps(self):
        before = len(self._apps)
        self._apps = [
            a for a in self._apps
            if not a.get("marketplace")
            or a["status"] != "available"
            or a["cached"]
            or a["id"] in self._cart
            or a["id"] in self._picked
            or any(a["id"] in p["apps"] for p in self._all_profiles())
        ]
        if len(self._apps) != before:
            self._save_extra_apps()

    def _set_searching(self, val: bool):
        if val != self._searching:
            self._searching = val
            self.searchingChanged.emit()

    @Slot(str, result=bool)
    def matchProfiles(self, q: str) -> bool:
        """Top-bar search: highlight profiles whose name contains q. True if any matched."""
        q = q.strip().lower()
        self._set_highlight([p["name"] for p in self._all_profiles() if q and q in p["name"].lower()])
        return bool(self._highlight)

    @Slot(str, result=bool)
    def hasApp(self, q: str) -> bool:
        return bool(q.strip()) and self._local_matches_exist(q)

    def _set_highlight(self, names: list[str]):
        if names != self._highlight:
            self._highlight = names
            self.highlightChanged.emit()

    @Slot(str)
    def toggleFilter(self, name: str):
        if name == "All":
            self._filters = []
        elif name in self._filters:
            self._filters = [c for c in self._filters if c != name]
        else:
            self._filters = self._filters + [name]
        self.filtersChanged.emit()
        self.membership.emit()

    @Slot(str)
    def toggleCart(self, app_id: str):
        a = self._find(app_id)
        if not a or a["status"] != "available":
            return
        self._cart = (
            [i for i in self._cart if i != app_id]
            if app_id in self._cart
            else self._cart + [app_id]
        )
        self._save_extra_apps()
        self.cartChanged.emit()

    @Slot(str)
    def toggleProfileCart(self, name: str):
        p = next((p for p in self._all_profiles() if p["name"] == name), None)
        if not p:
            return
        miss = [i for i in p["apps"] if (a := self._find(i)) and a["status"] == "available"]
        if miss and all(i in self._cart for i in miss):
            self._cart = [i for i in self._cart if i not in miss]
        else:
            self._cart = self._cart + [i for i in miss if i not in self._cart]
        self.cartChanged.emit()

    @Slot(str, result=bool)
    def saveCartAsProfile(self, name: str) -> bool:
        return self._save_profile(name, self._cart)

    @Slot(str, "QStringList", result=bool)
    def createProfile(self, name: str, app_ids: list[str]) -> bool:
        return self._save_profile(name, app_ids)

    @Slot(str)
    def togglePicked(self, app_id: str):
        if not self._find(app_id):
            return
        if app_id in self._picked:
            self._picked = [i for i in self._picked if i != app_id]
        else:
            # Newly selected app always moves to the very top of the list
            self._picked = [app_id] + self._picked
        self.pickedChanged.emit()

    @Slot()
    def clearPicked(self):
        if self._picked:
            self._picked = []
            self.pickedChanged.emit()

    @Slot()
    def detectInstalledApps(self):
        if self._detecting:
            return
        self._detecting = True
        self.detectingChanged.emit()

        def _worker():
            installed_rows = self._winget.list_installed()
            detected = self._winget.detect_user_apps(installed_rows)
            self._sigDetected.emit(installed_rows, detected)

        threading.Thread(target=_worker, daemon=True, name="wm-detect").start()

    @Slot(object, object)
    def _on_apps_detected(self, installed_rows: list, detected_list: list):
        self._installed_by_wid = {
            r["Id"].lower(): r for r in installed_rows if r.get("Id")
        }
        detected_ids: list[str] = []

        # 1) Include curated apps already detected as installed on this PC
        for a in self._apps:
            if not a.get("marketplace"):
                self._sync_single_app_status(a)
                if a["status"] != "available":
                    detected_ids.append(a["id"])

        # 2) Include all user-installed software from winget / ARP mapping (excluding Windows-shipped)
        for item in detected_list:
            wid = item["winget_id"]
            wid_low = wid.lower()
            prefix = ".".join(wid_low.split(".")[:2]) + "."
            existing = (
                self._find_by_winget(wid)
                or self._find(item["id"])
                or (next((a for a in self._apps if not a.get("marketplace") and a.get("winget_id", "").lower().startswith(prefix)), None) if len(prefix) > 4 else None)
            )
            if existing:
                if existing["status"] == "available":
                    existing["status"] = "update" if item.get("available_version") else "updated"
                    existing["prev"] = existing["status"]
                if item.get("version") and not existing.get("version"):
                    existing["version"] = item["version"]
                if existing["id"] not in detected_ids:
                    detected_ids.append(existing["id"])
                continue

            st = "update" if item.get("available_version") else "updated"
            entry = _app(
                id=item["id"],
                name=item["name"],
                mono=item["mono"],
                tint=item["tint"],
                cat=item["category"],
                source=item["source"],
                desc=item["desc"],
                winget_id=wid,
                homepage=item.get("homepage", ""),
                status=st,
                marketplace=True,
            )
            entry["version"] = item.get("version", "")
            entry["available_version"] = item.get("available_version", "")
            entry["cached"] = self._repo.is_cached(entry["id"])
            cached_icon = self._icons.cached_url(entry["id"])
            if cached_icon:
                entry["iconUrl"] = cached_icon
            else:
                self._icons.resolve_async(entry)
            self._apps.append(entry)
            detected_ids.append(entry["id"])

        # Select all detected user apps (keeping any manually picked items too) at top
        merged = list(dict.fromkeys(self._picked + detected_ids))
        self._picked = merged
        self._detecting = False
        self._save_extra_apps()
        self.detectingChanged.emit()
        self.pickedChanged.emit()
        self._changed()
        self._add_log(f"Detected {len(detected_ids)} installed user app(s) on this PC")

    def _save_profile(self, name: str, app_ids: list[str], desc: str = "Your custom selection") -> bool:
        return bool(self._create_saved_profile(name, app_ids, desc))

    def _create_saved_profile(self, name: str, app_ids: list[str], desc: str = "Your custom selection") -> str:
        name, ids = name.strip(), [i for i in dict.fromkeys(app_ids) if self._find(i)]
        if not name or not ids:
            return ""
        taken = {p["name"].lower() for p in self._all_profiles()}
        base, n = name, 2
        while name.lower() in taken:
            name, n = f"{base} ({n})", n + 1
        desc = (desc or "Your custom selection").strip()
        try:
            d = HOME / "Profiles"
            d.mkdir(parents=True, exist_ok=True)
            f = d / f"{_slug(name)}.json"
            k = 2
            while f.exists():
                f, k = d / f"{_slug(name)}-{k}.json", k + 1
            f.write_text(json.dumps(dict(name=name, desc=desc, apps=ids), indent=2), encoding="utf-8")
        except OSError:
            return ""
        self._custom.append(dict(name=name, desc=desc, icon="prof", custom=True, apps=ids, file=str(f)))
        self._save_extra_apps()
        self._add_log(f"Saved profile: {name} ({len(ids)} apps)")
        self.profilesChanged.emit()
        return name

    @Slot(str)
    def exportProfile(self, name: str):
        p = next((p for p in self._custom if p["name"] == name), None)
        if not p:
            return
        pkgs = [
            {
                "id": a["id"],
                "winget_id": a.get("winget_id", ""),
                "name": a["name"],
                "category": a["category"],
                "homepage": a.get("homepage", ""),
            }
            for i in p["apps"]
            if (a := self._find(i))
        ]
        try:
            d = _downloads_dir()
            d.mkdir(parents=True, exist_ok=True)
            f = d / f"{_slug(name)}.nexget-profile.json"
            f.write_text(
                json.dumps(dict(name=name, desc=p["desc"], apps=p["apps"], packages=pkgs), indent=2),
                encoding="utf-8",
            )
        except OSError as e:
            self._add_log(f"Export failed: {e}")
            return
        self._export = dict(name=name, path=str(f))
        self._add_log(f"Exported profile {name}")
        self.profilesChanged.emit()

    @Slot(str, result=bool)
    def importProfile(self, file_url_or_path: str) -> bool:
        raw_path = (file_url_or_path or "").strip()
        if not raw_path:
            return False
        local_path = QUrl(raw_path).toLocalFile() if raw_path.startswith("file:") else raw_path
        p = Path(local_path)
        if not p.is_file():
            self._add_log(f"Import failed: file not found ({local_path})")
            return False
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception as exc:
            self._add_log(f"Import failed: invalid JSON ({exc})")
            return False

        # Support Nexget/WinManager profile & blueprint JSON as well as official `winget export` JSON
        raw_ids: list[str] = []
        pkg_meta: dict[str, dict] = {}
        if isinstance(data, dict) and isinstance(data.get("apps"), list):
            raw_ids = [str(i).strip() for i in data["apps"] if str(i).strip()]
            pkg_meta = {str(m["id"]): m for m in data.get("packages", []) if isinstance(m, dict) and m.get("id")}
        elif isinstance(data, dict) and isinstance(data.get("Sources"), list):
            for src in data["Sources"]:
                for pkg in src.get("Packages", []) if isinstance(src, dict) else []:
                    pid = str(pkg.get("PackageIdentifier", "")).strip() if isinstance(pkg, dict) else ""
                    if pid:
                        raw_ids.append(pid)
        else:
            self._add_log("Import failed: unrecognized preset format")
            return False

        if not raw_ids:
            self._add_log("Import failed: preset contains no apps")
            return False

        prof_name = str(data.get("name") or "").strip() or re.sub(r"\.nexget-profile$|\.winmanager-profile$", "", p.stem)
        prof_desc = str(data.get("desc") or "Imported profile preset").strip()

        resolved_ids: list[str] = []
        unresolved: list[tuple[str, dict]] = []
        added_any = False
        for raw_id in dict.fromkeys(raw_ids):
            existing = self._find(raw_id) or self._find_by_winget(raw_id)
            if existing:
                resolved_ids.append(existing["id"])
                continue
            meta = pkg_meta.get(raw_id, {})
            if meta.get("winget_id") and meta.get("name"):
                wid = meta["winget_id"]
                name = meta["name"]
                entry = _app(
                    id=raw_id,
                    name=name,
                    mono=_make_mono(name),
                    tint=_pick_tint(wid),
                    cat=meta.get("category") or "Utilities",
                    source="WinGet",
                    desc=f"{name} · WinGet package ({wid}).",
                    winget_id=wid,
                    homepage=meta.get("homepage", ""),
                    marketplace=True,
                )
                entry["cached"] = self._repo.is_cached(entry["id"])
                self._sync_single_app_status(entry)
                cached_icon = self._icons.cached_url(entry["id"])
                if cached_icon:
                    entry["iconUrl"] = cached_icon
                else:
                    self._icons.resolve_async(entry)
                self._apps.append(entry)
                resolved_ids.append(entry["id"])
                added_any = True
            else:
                unresolved.append((raw_id, meta))

        saved_name = ""
        if resolved_ids:
            saved_name = self._create_saved_profile(prof_name, resolved_ids, prof_desc)
            if saved_name:
                self._set_highlight([saved_name])
            if added_any:
                self._changed()

        if unresolved:
            def _resolve_imported():
                entries: list[dict] = []
                for raw_id, meta in unresolved:
                    wid = meta.get("winget_id") or (raw_id[3:] if raw_id.startswith("wg_") else raw_id)
                    shown = self._winget.show_package(wid)
                    if shown:
                        name = shown.get("FoundName") or meta.get("name") or wid.split(".")[-1]
                        app_id = raw_id if raw_id.startswith("wg_") else f"wg_{re.sub(r'[^a-zA-Z0-9._-]+', '_', wid)}"
                        entries.append(_app(
                            id=app_id,
                            name=name,
                            mono=_make_mono(name),
                            tint=_pick_tint(wid),
                            cat=meta.get("category") or _infer_category(f"{name} {shown.get('Description', '')}"),
                            source="WinGet",
                            desc=shown.get("Description") or f"{name} · WinGet package ({wid}).",
                            winget_id=wid,
                            homepage=shown.get("Homepage") or meta.get("homepage", ""),
                            marketplace=True,
                        ))
                self._sigImportedProfile.emit(saved_name or prof_name, prof_desc, entries)

            if not saved_name:
                self._add_log(f"Resolving {len(unresolved)} package(s) for imported preset '{prof_name}'...")
            threading.Thread(target=_resolve_imported, daemon=True, name="wm-import").start()
            return True

        return bool(saved_name)

    @Slot(str, str, object)
    def _on_imported_profile_ready(self, prof_name: str, prof_desc: str, entries: list):
        new_ids: list[str] = []
        for entry in entries:
            existing = self._find(entry["id"]) or self._find_by_winget(entry.get("winget_id", ""))
            if existing:
                new_ids.append(existing["id"])
                continue
            entry["cached"] = self._repo.is_cached(entry["id"])
            self._sync_single_app_status(entry)
            cached_icon = self._icons.cached_url(entry["id"])
            if cached_icon:
                entry["iconUrl"] = cached_icon
            else:
                self._icons.resolve_async(entry)
            self._apps.append(entry)
            new_ids.append(entry["id"])

        if not new_ids:
            if not any(p["name"] == prof_name for p in self._custom):
                self._add_log(f"Import failed: no matching packages found for '{prof_name}'")
            return

        existing_prof = next((p for p in self._custom if p["name"] == prof_name), None)
        if existing_prof:
            merged = list(dict.fromkeys(existing_prof["apps"] + new_ids))
            existing_prof["apps"] = merged
            try:
                Path(existing_prof["file"]).write_text(
                    json.dumps(dict(name=existing_prof["name"], desc=existing_prof["desc"], apps=merged), indent=2),
                    encoding="utf-8",
                )
            except OSError:
                pass
            self._save_extra_apps()
            self._set_highlight([existing_prof["name"]])
            self.profilesChanged.emit()
            self._changed()
            self._add_log(f"Updated imported profile '{existing_prof['name']}' ({len(merged)} apps)")
        else:
            saved = self._create_saved_profile(prof_name, new_ids, prof_desc)
            if saved:
                self._set_highlight([saved])
            self._changed()

    @Slot(str)
    def deleteProfile(self, name: str):
        p = next((p for p in self._custom if p["name"] == name), None)
        if not p:
            return
        try:
            Path(p["file"]).unlink(missing_ok=True)
        except OSError:
            pass
        self._custom.remove(p)
        self._add_log(f"Deleted profile: {name}")
        self.profilesChanged.emit()

    @Slot()
    def clearCart(self):
        self._cart = []
        self.cartChanged.emit()

    @Slot()
    def installCart(self):
        ids, self._cart = self._cart, []
        n = 0
        for i in ids:
            a = self._find(i)
            if a and a["status"] == "available":
                self._start(i, log=False)
                n += 1
        if n:
            self._add_log(f"Queued {n} selected app{'s' if n != 1 else ''}")
        self.cartChanged.emit()
        self._changed()

    @Slot(str)
    def toggleCategory(self, name: str):
        self._selected = (
            [c for c in self._selected if c != name]
            if name in self._selected
            else self._selected + [name]
        )
        self._save_state()
        self.selectedChanged.emit()
        self.membership.emit()

    @Slot()
    def skip(self):
        self._selected = []
        self._save_state()
        self.selectedChanged.emit()
        self.membership.emit()

    @Slot()
    def finishOnboarding(self):
        self._filters = list(self._selected)
        self._onboarded = True
        self._save_state()
        self.onboardedChanged.emit()
        self.filtersChanged.emit()
        self.membership.emit()

    @Slot()
    def resetSetup(self):
        self._onboarded = False
        self._page = "All Apps"
        self._filters, self._cart = [], []
        self._save_state()
        self.cartChanged.emit()
        self.onboardedChanged.emit()
        self.pageChanged.emit()
        self.filtersChanged.emit()

    # ---- install / update / launch / cache actions ------------------------
    @Slot(str)
    def install(self, app_id: str):
        self._start(app_id)

    @Slot(str)
    def update(self, app_id: str):
        self._start(app_id)

    @Slot()
    def updateAll(self):
        count = 0
        for a in self._apps:
            if a["status"] == "update":
                self._start(a["id"], log=False)
                count += 1
        if count:
            self._add_log(f"Queued {count} update{'s' if count != 1 else ''}")
            self._changed()

    @Slot(str)
    def cancel(self, app_id: str):
        a = self._find(app_id)
        if a and a["status"] == "installing":
            self._engine.cancel(app_id)
            a["status"], a["progress"], a["stage"] = a["prev"], 0.0, ""
            self._add_log(f"Cancelling {a['name']}...")
            self._changed()

    @Slot(str)
    def openApp(self, app_id: str):
        a = self._find(app_id)
        if not a:
            return
        ok, msg = AppLauncher.open_app(a)
        self._add_log(msg if ok else f"Open failed: {msg}")

    @Slot(str)
    def applyProfile(self, name: str):
        p = next((p for p in self._all_profiles() if p["name"] == name), None)
        if not p:
            return
        self._add_log(f"Applying profile: {name}")
        for i in p["apps"]:
            self._start(i, log=False)
        self._changed()

    @Slot(str)
    def toggleCache(self, app_id: str):
        a = self._find(app_id)
        if not a:
            return
        if a["cached"]:
            self._repo.remove(app_id)
            a["cached"] = False
            self._add_log(f"Removed from cache: {a['name']}")
            self.ticked.emit(app_id)
        else:
            self._add_log(f"Downloading installer to Offline Repository: {a['name']}...")
            self._engine.cache_app(a, lambda aid, ok, msg: self._sigCacheDone.emit(aid, ok, msg))

    @Slot()
    def checkUpdates(self):
        if self._checking_updates:
            return
        self._checking_updates = True
        self.checkingUpdatesChanged.emit()

        def _scan():
            installed = self._winget.list_installed()
            upgrades = self._winget.list_upgrades()
            self._sigScanDone.emit(installed, upgrades)

        threading.Thread(target=_scan, daemon=True, name="wm-scan").start()

    # ---- settings ---------------------------------------------------------
    @Slot(str)
    def toggleSetting(self, key: str):
        new_val = not self._settings[key]
        if key == "startup":
            ok, err = set_windows_startup(new_val)
            if not ok:
                self._add_log(f"Startup setting failed: {err}")
                return
        self._settings[key] = new_val
        if key == "autoUpdate":
            if new_val:
                self._auto_update_timer.start()
            else:
                self._auto_update_timer.stop()
        self._save_state()
        self.settingsChanged.emit()

    @Slot(int)
    def setConcurrency(self, n: int):
        self._concurrency = max(1, min(6, n))
        self._engine.set_concurrency(self._concurrency)
        self._save_state()
        self.settingsChanged.emit()

    # ---- toolchain / blueprints ------------------------------------------
    @Slot()
    def rescan(self):
        refresh_process_path()
        self._scan_tools()
        self.toolsChanged.emit()

    @Slot()
    def exportBlueprint(self):
        d = HOME / "Blueprints"
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"blueprint-{datetime.now():%Y%m%d-%H%M%S}.json"
        managed = [a for a in self._apps if a["status"] != "available"]
        ids = [a["id"] for a in managed]
        pkgs = [
            {
                "id": a["id"],
                "winget_id": a.get("winget_id", ""),
                "name": a["name"],
                "category": a["category"],
                "homepage": a.get("homepage", ""),
            }
            for a in managed
        ]
        f.write_text(
            json.dumps({"apps": ids, "packages": pkgs, "exported_at": datetime.now().isoformat(timespec="seconds")}, indent=2),
            encoding="utf-8",
        )
        self._last_export = str(f)
        self._add_log(f"Exported blueprint ({len(ids)} apps)")
        self._scan_bps()
        self.blueprintsChanged.emit()

    @Slot(str)
    def applyBlueprint(self, path: str):
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception as exc:
            self._add_log(f"Failed to read blueprint: {exc}")
            return
        ids = data.get("apps", [])
        pkg_meta = {p["id"]: p for p in data.get("packages", []) if p.get("id")}
        missing = []
        started = 0
        for raw_id in ids:
            a = self._find(raw_id) or self._find_by_winget(raw_id)
            if a:
                if a["status"] in ("available", "update"):
                    self._start(a["id"], log=False)
                    started += 1
            else:
                missing.append((raw_id, pkg_meta.get(raw_id, {})))
        if started:
            self._changed()
        if missing:
            def _resolve_missing():
                for raw_id, meta in missing:
                    wid = meta.get("winget_id") or (raw_id[3:] if raw_id.startswith("wg_") else raw_id)
                    shown = self._winget.show_package(wid)
                    if shown:
                        name = shown.get("FoundName") or meta.get("name") or wid.split(".")[-1]
                        entry = _app(
                            id=raw_id,
                            name=name,
                            mono=_make_mono(name),
                            tint=_pick_tint(wid),
                            cat=meta.get("category") or _infer_category(f"{name} {shown.get('Description', '')}"),
                            source="WinGet",
                            desc=shown.get("Description") or f"{name} · WinGet package ({wid}).",
                            winget_id=wid,
                            homepage=shown.get("Homepage") or meta.get("homepage", ""),
                            marketplace=True,
                        )
                        self._sigBlueprintApp.emit(entry)
            threading.Thread(target=_resolve_missing, daemon=True, name="wm-bp").start()
        self._add_log(f"Applied blueprint {Path(path).stem}")

    # ---- engine signal slots (main thread) --------------------------------
    @Slot(str, str, float)
    def _on_engine_progress(self, app_id: str, stage: str, progress: float):
        a = self._find(app_id)
        if not a or a["status"] != "installing":
            return
        a["stage"] = stage
        a["progress"] = float(progress)
        self.ticked.emit(app_id)

    @Slot(str, bool, str, str)
    def _on_engine_finished(self, app_id: str, ok: bool, version: str, error: str):
        a = self._find(app_id)
        if not a:
            return
        if ok:
            a.update(
                status="updated",
                prev="updated",
                progress=0.0,
                stage="COMPLETED",
                lastError="",
                version=version or a.get("version", ""),
                available_version="",
                cached=self._repo.is_cached(app_id),
            )
            self._save_extra_apps()
            self._add_log(f"Installed {a['name']}" + (f" ({a['version']})" if a["version"] else ""))
            self.rescan()
        else:
            a.update(status=a["prev"], progress=0.0, stage="FAILED" if not error.startswith("CANCELLED:") else "")
            if error.startswith("CANCELLED:"):
                a["lastError"] = ""
                self._add_log(f"Cancelled {a['name']}")
            else:
                a["lastError"] = error
                self._add_log(f"Failed {a['name']}: {error}")
        self._changed()

    @Slot(str, str)
    def _on_icon_ready(self, app_id: str, icon_url: str):
        a = self._find(app_id)
        if a and icon_url and a.get("iconUrl") != icon_url:
            a["iconUrl"] = icon_url
            self.ticked.emit(app_id)
            if app_id in self._cart:
                self.cartChanged.emit()
            if any(app_id in p["apps"] for p in self._all_profiles()):
                self.profilesChanged.emit()

    @Slot(str, bool, str)
    def _on_cache_done(self, app_id: str, ok: bool, msg: str):
        a = self._find(app_id)
        if a:
            a["cached"] = self._repo.is_cached(app_id)
            self._save_extra_apps()
            self.ticked.emit(app_id)
        self._add_log(msg)

    @Slot(object)
    def _on_blueprint_app_resolved(self, entry: dict):
        if not self._find(entry["id"]):
            self._apps.append(entry)
            self._icons.resolve_async(entry)
            self._save_extra_apps()
        self._start(entry["id"], log=False)
        self._changed()

    @Slot(object, object)
    def _on_scan_done(self, installed_rows: list, upgrade_rows: list):
        self._checking_updates = False
        self.checkingUpdatesChanged.emit()

        self._installed_by_wid = {
            r["Id"].lower(): r for r in installed_rows if r.get("Id")
        }
        self._upgrades_by_wid = {
            r["Id"].lower(): r for r in upgrade_rows if r.get("Id")
        }

        changed = False
        for a in self._apps:
            if a["status"] == "installing":
                continue
            if self._sync_single_app_status(a):
                changed = True

        self._add_log(
            f"System scan complete: {self.installedCount} managed app(s), {self.updateCount} update(s) available"
        )
        if changed:
            self._changed()
        else:
            self.countChanged.emit()

    def _sync_single_app_status(self, a: dict) -> bool:
        old_status = a["status"]
        wid = a.get("winget_id", "").lower()
        name_low = a["name"].lower()
        aliases_low = [al.lower() for al in a.get("aliases", [])]

        # Check upgrade map first
        upg = self._upgrades_by_wid.get(wid) if wid else None
        if not upg and wid:
            # Handle prefix matches like Python.Python.* or OpenJS.NodeJS.*
            prefix = ".".join(wid.split(".")[:2]) + "."
            if len(prefix) > 4:
                upg = next((r for k, r in self._upgrades_by_wid.items() if k.startswith(prefix)), None)
        if upg:
            a["status"] = "update"
            a["prev"] = "update"
            a["version"] = upg.get("Version", a.get("version", ""))
            a["available_version"] = upg.get("Available", "")
            return a["status"] != old_status

        # Check installed map
        inst = self._installed_by_wid.get(wid) if wid else None
        if not inst:
            for k, r in self._installed_by_wid.items():
                rn = r.get("Name", "").lower()
                if rn == name_low or any(al == rn or al in k for al in aliases_low):
                    inst = r
                    break
        if inst:
            a["status"] = "update" if inst.get("Available") else "updated"
            a["prev"] = a["status"]
            a["version"] = inst.get("Version", a.get("version", ""))
            a["available_version"] = inst.get("Available", "")
            return a["status"] != old_status

        # Portable extraction directory check
        portable_dir = HOME / "Apps" / re.sub(r"[^a-zA-Z0-9._-]+", "_", a["id"])
        if portable_dir.is_dir() and any(portable_dir.rglob("*.exe")):
            a["status"] = "updated"
            a["prev"] = "updated"
            return a["status"] != old_status

        return False

    def _on_auto_update_tick(self):
        if not self._settings.get("autoUpdate"):
            return
        self.checkUpdates()
        QTimer.singleShot(8000, self.updateAll)

    # ---- persistence & internals ------------------------------------------
    def _load_state(self):
        p = HOME / "settings.json"
        if not p.exists():
            return
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            for k in DEFAULT_SETTINGS:
                if k in data.get("settings", {}):
                    self._settings[k] = bool(data["settings"][k])
            self._concurrency = max(1, min(6, int(data.get("concurrency", 3))))
            self._onboarded = bool(data.get("onboarded", False))
            self._selected = [str(c) for c in data.get("selected", [])]
            if self._onboarded:
                self._filters = list(self._selected)
        except Exception:
            pass

    def _save_state(self):
        try:
            HOME.mkdir(parents=True, exist_ok=True)
            (HOME / "settings.json").write_text(
                json.dumps(
                    {
                        "settings": self._settings,
                        "concurrency": self._concurrency,
                        "onboarded": self._onboarded,
                        "selected": self._selected,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
        except OSError:
            pass

    def _load_extra_apps(self):
        p = CACHE_DIR / "catalog_extra.json"
        if not p.exists():
            return
        try:
            items = json.loads(p.read_text(encoding="utf-8"))
            for item in items:
                if not item.get("id") or self._find(item["id"]):
                    continue
                self._apps.append(
                    _app(
                        id=item["id"],
                        name=item.get("name", item["id"]),
                        mono=item.get("mono", _make_mono(item.get("name", "Ap"))),
                        tint=item.get("tint", "#4FA8FF"),
                        cat=item.get("category", "Utilities"),
                        source=item.get("source", "WinGet"),
                        desc=item.get("desc", ""),
                        winget_id=item.get("winget_id", ""),
                        homepage=item.get("homepage", ""),
                        marketplace=True,
                    )
                )
        except Exception:
            pass

    def _save_extra_apps(self):
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            profile_apps = {i for p in self._custom for i in p.get("apps", [])}
            extras = [
                {
                    "id": a["id"],
                    "name": a["name"],
                    "mono": a["mono"],
                    "tint": a["tint"],
                    "category": a["category"],
                    "source": a["source"],
                    "desc": a["desc"],
                    "winget_id": a.get("winget_id", ""),
                    "homepage": a.get("homepage", ""),
                }
                for a in self._apps
                if a.get("marketplace")
                and (a["status"] != "available" or a["cached"] or a["id"] in self._cart or a["id"] in profile_apps)
            ]
            (CACHE_DIR / "catalog_extra.json").write_text(json.dumps(extras, indent=2), encoding="utf-8")
        except OSError:
            pass

    def _all_profiles(self):
        return PROFILES + self._custom

    def _load_profiles(self):
        self._custom = []
        d = HOME / "Profiles"
        for f in (sorted(d.glob("*.json")) if d.is_dir() else []):
            try:
                j = json.loads(f.read_text(encoding="utf-8"))
                self._custom.append(
                    dict(
                        name=str(j["name"]),
                        desc=j.get("desc") or "Your custom selection",
                        icon="prof",
                        custom=True,
                        file=str(f),
                        apps=[i for i in j.get("apps", []) if self._find(i)],
                    )
                )
            except Exception:
                pass

    def _find(self, app_id: str) -> dict | None:
        return next((a for a in self._apps if a["id"] == app_id), None)

    def _find_by_winget(self, wid: str) -> dict | None:
        if not wid:
            return None
        wl = wid.lower()
        return next((a for a in self._apps if a.get("winget_id", "").lower() == wl), None)

    def _count(self, st: str) -> int:
        return sum(a["status"] == st for a in self._apps)

    @Slot(str)
    def _add_log(self, msg: str):
        self._log = ([f"{datetime.now():%H:%M}  ·  {msg}"] + self._log)[:30]
        self.logChanged.emit()

    def _changed(self):
        self.membership.emit()
        self.countChanged.emit()

    def _start(self, app_id: str, log: bool = True):
        a = self._find(app_id)
        if a and a["status"] in ("available", "update"):
            is_update = a["status"] == "update"
            a.update(prev=a["status"], status="installing", progress=2.0, stage="QUEUED", lastError="")
            if app_id in self._cart:
                self._cart.remove(app_id)
                self.cartChanged.emit()
            self._save_extra_apps()
            if log:
                self._add_log(f"{'Updating' if is_update else 'Queued'} {a['name']}")
                self._changed()
            self._engine.enqueue(a, is_update=is_update)

    def _scan_tools(self):
        self._tools = [dict(name=t, path=shutil.which(t) or "") for t in TOOLS]
        seen, entries = set(), []
        for p in os.environ.get("PATH", "").split(os.pathsep):
            if p:
                key = os.path.normcase(p)
                entries.append(dict(path=p, exists=os.path.isdir(p), dup=key in seen))
                seen.add(key)
        self._path = entries

    def _scan_bps(self):
        self._bps = []
        d = HOME / "Blueprints"
        for f in (sorted(d.glob("*.json"), reverse=True) if d.is_dir() else []):
            try:
                self._bps.append(
                    dict(
                        name=f.stem,
                        path=str(f),
                        count=len(json.loads(f.read_text(encoding="utf-8")).get("apps", [])),
                    )
                )
            except Exception:
                pass
