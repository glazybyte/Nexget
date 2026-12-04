import os, sys
from pathlib import Path

os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")  # lets us fully custom-style controls

from PySide6.QtCore import QUrl
from PySide6.QtGui import QFont, QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine

from backend import AppStore
from engine import request_elevation
import winfx


def main() -> int:
    if os.environ.get("NEXGET_NO_ELEVATE") != "1":
        if request_elevation(Path(__file__).resolve(), sys.argv[1:]):
            return 0

    app = QGuiApplication(sys.argv)
    app.setWindowIcon(QIcon(str(Path(__file__).parent / "nexget.ico")))
    font = QFont()
    font.setFamilies(["Segoe UI Variable", "Segoe UI", "Inter"])
    app.setFont(font)

    store = AppStore()
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("store", store)
    engine.rootContext().setContextProperty("installedModel", store.installedModel)
    engine.rootContext().setContextProperty("recommendedModel", store.recommendedModel)
    engine.warnings.connect(lambda ws: [print("QML:", w.toString(), file=sys.stderr, flush=True) for w in ws])
    engine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "qml" / "Main.qml")))
    if not engine.rootObjects():
        return 1
    winfx.apply_backdrop(int(engine.rootObjects()[0].winId()))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
