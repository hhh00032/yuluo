"""Application entry point for YuLuo (语落)."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

log = logging.getLogger(__name__)


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="yuluo",
        description="语落 YuLuo — 按住说，松手成字的本地语音听写工具",
    )
    parser.add_argument("--version", action="store_true", help="显示版本号后退出")
    parser.add_argument("--hidden", action="store_true", help="启动后只显示托盘图标，不打开主窗口")
    parser.add_argument("--data-dir", default=None, help="覆盖数据目录（默认：程序旁的 data 或源码的 .runtime）")
    parser.add_argument("--models-dir", default=None, help="覆盖模型目录（默认：程序旁的 models）")
    args, _unknown = parser.parse_known_args(argv)
    return args


def _install_qt_message_handler() -> None:
    from PySide6.QtCore import QtMsgType, qInstallMessageHandler

    qt_log = logging.getLogger("yuluo.qt")
    mapping = {
        QtMsgType.QtDebugMsg: logging.DEBUG,
        QtMsgType.QtInfoMsg: logging.INFO,
        QtMsgType.QtWarningMsg: logging.WARNING,
        QtMsgType.QtCriticalMsg: logging.ERROR,
        QtMsgType.QtFatalMsg: logging.CRITICAL,
    }

    def handler(mode, _context, message) -> None:
        level = mapping.get(mode, logging.INFO)
        # Qt emits a couple of harmless platform notices during startup; keep them at debug.
        if "QWindowsWindow::setGeometry" in str(message) or "QFont::setPointSize" in str(message):
            level = logging.DEBUG
        qt_log.log(level, "%s", message)

    qInstallMessageHandler(handler)


class SingleInstance:
    """One tray app per user. A second launch asks the first one to show itself."""

    def __init__(self) -> None:
        from PySide6.QtNetwork import QLocalServer, QLocalSocket

        self._server_cls = QLocalServer
        self._socket_cls = QLocalSocket
        self.name = "yuluo-voice-notes-single-instance-v1"
        self._server = None

    def acquire(self, on_activate) -> bool:
        probe = self._socket_cls()
        probe.connectToServer(self.name)
        if probe.waitForConnected(180):
            probe.write(b"show\n")
            probe.flush()
            probe.waitForBytesWritten(250)
            probe.disconnectFromServer()
            return False

        # No live owner answered; clear any stale endpoint left by a crash.
        self._server_cls.removeServer(self.name)
        server = self._server_cls()
        server.setSocketOptions(self._server_cls.SocketOption.UserAccessOption)
        if not server.listen(self.name):
            log.warning("单实例锁不可用（%s），本次仍会启动", server.errorString())
            self._server = server
            return True
        self._server = server

        def _accept() -> None:
            while server.hasPendingConnections():
                conn = server.nextPendingConnection()
                if conn is None:
                    continue
                conn.waitForReadyRead(80)
                conn.readAll()
                conn.write(b"ok\n")
                conn.flush()
                conn.disconnectFromServer()
                conn.deleteLater()
                try:
                    on_activate()
                except Exception:
                    log.exception("处理第二实例激活请求失败")

        server.newConnection.connect(_accept)
        return True


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(list(sys.argv[1:] if argv is None else argv))
    from . import __app_name__, __version__

    if args.version:
        print(f"{__app_name__} YuLuo {__version__}")
        return 0

    if args.data_dir:
        os.environ["YULUO_DATA_DIR"] = args.data_dir
    if args.models_dir:
        os.environ["YULUO_MODELS_DIR"] = args.models_dir

    from .paths import ensure_dirs, get_paths

    paths = get_paths()
    ensure_dirs(paths)

    from .logging_setup import setup_logging

    setup_logging(paths.log_file, console=not bool(getattr(sys, "frozen", False)))
    log.info("语落启动：程序目录 %s，数据目录 %s，模型目录 %s", paths.root, paths.data_dir, paths.models_dir)

    # Keep runtime caches away from the C: profile; everything lives under our D: data dir.
    os.environ.setdefault("QT_LOGGING_RULES", "qt.qpa.window=false")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")

    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("YuLuo.VoiceNotes.1")
        except Exception:
            pass

    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QFont, QIcon
    from PySide6.QtWidgets import QApplication

    from .controller import AppController
    from .i18n import set_language, tr
    from .ui import theme
    from .ui.main_window import MainWindow

    app = QApplication(sys.argv[:1])
    app.setApplicationName("YuLuo")
    app.setApplicationDisplayName(__app_name__)
    app.setOrganizationName("YuLuo")
    app.setDesktopFileName("yuluo")
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    app.setFont(QFont("Microsoft YaHei UI", 10))
    _install_qt_message_handler()
    app.setWindowIcon(theme.brand_icon())
    app.setStyleSheet(theme.stylesheet())

    def _excepthook(exc_type, exc, tb) -> None:
        log.critical("未捕获异常", exc_info=(exc_type, exc, tb))
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = _excepthook

    window_holder: dict[str, MainWindow] = {}
    instance = SingleInstance()

    def _show_existing() -> None:
        window = window_holder.get("window")
        if window is not None:
            window.show_main()

    if not instance.acquire(_show_existing):
        log.info("已有语落在运行，已唤醒原窗口")
        return 0

    controller = AppController(paths)
    set_language(controller.config.ui_language)
    theme.set_theme(controller.config.theme)
    app.setFont(theme.ui_font(10))
    app.setStyleSheet(theme.stylesheet())
    window = MainWindow(controller, paths)
    window_holder["window"] = window

    # Load persisted hotwords and replacement rules into the correctors.
    try:
        controller.reapply_postprocess()
    except Exception:
        log.exception("加载热词/替换规则失败")
        controller.notice.emit(tr("notice.postprocess_failed"), "error")

    cleaned = {"done": False}

    def _cleanup() -> None:
        if cleaned["done"]:
            return
        cleaned["done"] = True
        try:
            controller.shutdown()
        except Exception:
            log.exception("关闭时清理失败")

    app.aboutToQuit.connect(_cleanup)

    if args.hidden and window._tray is not None:
        log.info("以隐藏模式启动，只显示托盘图标")
    else:
        window.show_main()

    # Let the first frame paint before the background thread starts loading the model.
    QTimer.singleShot(180, controller.start_engine)
    exit_code = app.exec()
    log.info("语落退出，代码 %s", exit_code)
    return int(exit_code)


if __name__ == "__main__":
    raise SystemExit(main())
