"""Desktop prototype. Run with a Python environment containing PySide6."""
import os
import socket
import sys
import secrets
from pathlib import Path

from PySide6.QtCore import QLockFile, QProcess, QStandardPaths, QTimer, QUrl
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest
from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox, QLabel, QFileDialog
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEnginePage
from PySide6.QtGui import QDesktopServices

ROOT = Path(__file__).resolve().parents[1]


class DesktopWindow(QMainWindow):
    def closeEvent(self, event):
        answer = QMessageBox.question(
            self, '退出知行', '确认退出？请先保存答案或学习记录，并等待下载完成。未提交内容可能丢失，未完成下载会中断。',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer == QMessageBox.Yes:
            event.accept()
        else:
            event.ignore()


class LocalPage(QWebEnginePage):
    def __init__(self, profile, parent, port):
        super().__init__(profile, parent)
        self.port = port

    def acceptNavigationRequest(self, url, navigation_type, is_main_frame):
        if url.scheme() == 'http' and url.host() == '127.0.0.1' and url.port() == self.port:
            return True
        if url.toString() == 'about:blank':
            return True
        if is_main_frame and url.scheme() in ('http', 'https', 'mailto'):
            QDesktopServices.openUrl(url)
        return False

    def createWindow(self, window_type):
        page = LocalPage(self.profile(), self, self.port)
        page.urlChanged.connect(lambda url: page.deleteLater() if url.scheme() in ('http', 'https') else None)
        return page


def main():
    app = QApplication(sys.argv)
    app.setApplicationName('Zhixing')
    app.setOrganizationName('Zhixing')
    data = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
    data.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(data / 'desktop.lock'))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.information(None, '知行', '知行已在运行，请切换到已有窗口。')
        return 0
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    window = DesktopWindow()
    window.setWindowTitle('知行 · 学习规划助手')
    window.resize(1200, 820)
    window.setCentralWidget(QLabel('正在启动知行，请稍候……'))
    process = QProcess(app)
    from PySide6.QtCore import QProcessEnvironment
    environment = QProcessEnvironment.systemEnvironment()
    environment.insert('ZHIXING_DATA', str(data / 'data'))
    environment.insert('ZHIXING_MODEL_DIR', str(data / 'models'))
    environment.insert('PYTHONUTF8', '1')
    setup_token = secrets.token_urlsafe(32)
    environment.insert('ZHIXING_DESKTOP_SETUP_TOKEN', setup_token)
    process.setProcessEnvironment(environment)
    process.setWorkingDirectory(str(ROOT))
    process.setStandardOutputFile(str(data / 'service.log'))
    process.setStandardErrorFile(str(data / 'service-error.log'))
    manager = QNetworkAccessManager(app)
    profile = QWebEngineProfile('ZhixingDesktop', app)
    profile.setPersistentStoragePath(str(data / 'web-profile'))
    profile.setCachePath(str(data / 'web-cache'))
    downloads = set()

    def download_requested(download):
        import re
        suggested = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', download.suggestedFileName()).strip('. ') or 'download'
        directory = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation)
        destination, _ = QFileDialog.getSaveFileName(window, '保存资料', str(Path(directory) / suggested))
        if not destination:
            download.cancel()
            return
        target = Path(destination)
        download.setDownloadDirectory(str(target.parent))
        download.setDownloadFileName(target.name)
        downloads.add(download)

        def finished():
            if not download.isFinished():
                return
            downloads.discard(download)
            from PySide6.QtWebEngineCore import QWebEngineDownloadRequest
            if download.state() == QWebEngineDownloadRequest.DownloadInterrupted:
                QMessageBox.warning(window, '下载失败', download.interruptReasonString())
        download.isFinishedChanged.connect(finished)
        download.accept()

    profile.downloadRequested.connect(download_requested)
    timer = QTimer(app)
    attempts = 0
    pending = False

    def check():
        nonlocal attempts, pending
        if pending:
            return
        attempts += 1
        if attempts > 120 or process.state() == QProcess.NotRunning:
            timer.stop()
            window.setCentralWidget(QLabel('启动失败。日志位置：' + str(data)))
            return
        pending = True
        request = QNetworkRequest(QUrl(f'http://127.0.0.1:{port}/api/v1/health'))
        request.setTransferTimeout(2000)
        reply = manager.get(request)

        def finished():
            nonlocal pending
            pending = False
            if reply.attribute(QNetworkRequest.HttpStatusCodeAttribute) == 200:
                timer.stop()
                view = QWebEngineView(window)
                view.setPage(LocalPage(profile, view, port))
                view.setUrl(QUrl(f'http://127.0.0.1:{port}/desktop-setup#{setup_token}'))
                window.setCentralWidget(view)
            reply.deleteLater()
        reply.finished.connect(finished)

    def stop():
        timer.stop()
        process.terminate()
        if not process.waitForFinished(5000):
            process.kill()
            process.waitForFinished(3000)
        lock.unlock()

    app.aboutToQuit.connect(stop)
    process.errorOccurred.connect(lambda error: window.setCentralWidget(
        QLabel('无法启动本地服务，请检查运行环境。日志位置：' + str(data))))
    process.start(sys.executable, [str(ROOT / 'scripts/run.py'), '--port', str(port)])
    timer.timeout.connect(check)
    timer.start(500)
    window.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
