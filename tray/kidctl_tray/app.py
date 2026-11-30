"""Tray-App: Symbol mit Restzeit, Menü, Chatfenster, Anfrage-Dialog.

``kidctl-tray --show`` (Eintrag „KidCTL“ in der GNOME-Anwendungsübersicht) öffnet das Fenster; läuft die
Tray-App schon, bittet es sie darüber über einen Socket in ``$XDG_RUNTIME_DIR`` (nur eine Instanz je User).
GNOME zeigt das Tray-Symbol nur mit der AppIndicator-Erweiterung – ob es sichtbar ist, meldet die App dem
Agenten (Integritätsprüfung).
"""

from __future__ import annotations

import os
import sys

from kidctl_common import tray as t

from .qt import QAction, QApplication, QLocalServer, QLocalSocket, QMenu, QMessageBox, QSystemTrayIcon, QTimer

from . import texts, winstyle
from .texts import _
from .client import AgentClient
from .ui import AboutDialog, AccessDialog, BlockedWindow, ChatWindow, ChoreDialog, RequestDialog, render_icon

ICON_CHECK_MS = 30_000   # Sichtbarkeit des Tray-Symbols prüfen (Erweiterung ein-/ausgeschaltet)
INSTANCE_SOCKET = "kidctl-tray.sock"
WINDOWS = sys.platform == "win32"


class TrayApp:
    def __init__(self, app: QApplication, socket_path: str | None = None) -> None:
        self._notice_done = False
        self.app = app
        self.state: t.TrayState | None = None
        self.client = AgentClient(socket_path)
        self.window = ChatWindow()
        self.blocked = BlockedWindow()
        self.tray = QSystemTrayIcon(render_icon("offline"))
        self.tray.setToolTip("KidCTL")

        self.menu = QMenu()
        self.status_action = QAction(_("Verbinde …"), enabled=False)
        self.menu.addAction(self.status_action)
        if WINDOWS:   # Windows 11: runde Ecken; Restzeit steht im Menü, nicht im Symbol
            self.menu.aboutToShow.connect(lambda: winstyle.round_corners(self.menu, small=True))
            winstyle.STYLE.listeners.append(self._redraw_icon)   # Taskleiste hell/dunkel umgeschaltet
        else:   # Plasma: Farbschema gewechselt -> Symbol passend zur Leiste neu zeichnen
            try:
                app.styleHints().colorSchemeChanged.connect(lambda *_: self._redraw_icon())
            except AttributeError:
                pass
        self.menu.addSeparator()
        self.menu.addAction(_("Chat öffnen"), self.show_chat)
        self.menu.addAction(_("Verlängerung anfordern …"), lambda: self.request_extension())
        self.menu.addAction(_("Gesperrt – Freigabe anfragen …"), self.show_blocked)
        self.chore_action = self.menu.addAction(_("Aufgabe erledigt …"), self.report_chore)
        self.chore_action.setVisible(False)   # nur, wenn das Kind Aufgaben hat
        self.menu.addSeparator()
        self.menu.addAction(_("Info"), self.show_about)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._activated)
        self._message_action: str | None = None   # Knopf der zuletzt gezeigten einfachen Meldung
        self.tray.messageClicked.connect(self._message_clicked)
        self.toaster = None
        self.countdown = None
        if WINDOWS:
            from .countdown import CountdownWindow
            from .winplatform import Toaster
            self.toaster = Toaster(winstyle.logo_png(toast_logo_path()))
            self.countdown = CountdownWindow()
            self.countdown.requestExtension.connect(self.request_extension)

        c = self.client
        c.connectionChanged.connect(self._connection_changed)
        c.stateChanged.connect(self._state_changed)
        c.historyReceived.connect(self.window.set_history)
        c.messageReceived.connect(self.window.upsert)
        c.openRequestDialog.connect(self.request_extension)
        c.blockedReceived.connect(self.blocked.set_items)
        c.openAccessDialog.connect(self.request_access)
        c.notifyReceived.connect(self.notify)
        self.blocked.requestAccess.connect(self.request_access)
        self.blocked.refresh.connect(lambda: c.send(t.TrayGetBlocked()))
        c.errorReceived.connect(self.info)
        self.window.sendText.connect(lambda text: c.send(t.TrayChatSend(body=text)))
        self.window.requestExtension.connect(lambda: self.request_extension())
        self.window.showBlocked.connect(self.show_blocked)
        c.set_tray_icon(QSystemTrayIcon.isSystemTrayAvailable())
        self._icon_timer = QTimer(interval=ICON_CHECK_MS)
        self._icon_timer.timeout.connect(lambda: c.set_tray_icon(QSystemTrayIcon.isSystemTrayAvailable()))
        self._icon_timer.start()
        c.connect_to_agent()

    def info(self, text: str) -> None:
        """Kurzer Hinweis: als Tray-Meldung, ohne sichtbares Tray-Symbol als Dialog."""
        if self.tray.isVisible() and QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.showMessage("KidCTL", text)
        else:
            QMessageBox.information(self.window if self.window.isVisible() else None, "KidCTL", text)

    def notify(self, msg: t.TrayNotify) -> None:
        """Benachrichtigung vom Agenten (Windows): Toast mit Knopf, sonst Meldung am Tray-Symbol."""
        if self.toaster and self.toaster.show(msg.title, msg.body, msg.action_id, msg.action_label, msg.critical):
            return
        self._message_action = msg.action_id
        icon = (QSystemTrayIcon.MessageIcon.Warning if msg.critical else QSystemTrayIcon.MessageIcon.Information)
        self.tray.showMessage(msg.title, msg.body, icon, 15_000)

    def _message_clicked(self) -> None:
        if self._message_action:
            self.action(self._message_action)
            self._message_action = None

    def action(self, action_id: str) -> None:
        """Klick auf den Knopf eines Toasts (über ``kidctl://action/<id>``)."""
        self.client.send(t.TrayAction(id=action_id))

    def _activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show_chat()

    def show_chat(self) -> None:
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def show_about(self) -> None:
        if getattr(self, "about", None) is None:
            self.about = AboutDialog()
        self.about.show()
        self.about.raise_()
        self.about.activateWindow()

    def request_extension(self, target: str = "screen") -> None:
        dlg = RequestDialog(self.state, self.window if self.window.isVisible() else None, target)
        if dlg.exec() and (req := dlg.request()):
            self.client.send(req)
            self.show_chat()

    def report_chore(self) -> None:
        if self.state is None or not self.state.chores:
            return
        dlg = ChoreDialog(self.state, self.window if self.window.isVisible() else None)
        if dlg.exec() and (req := dlg.request()):
            self.client.send(req)
            self.show_chat()

    def show_blocked(self) -> None:
        self.client.send(t.TrayGetBlocked())
        self.blocked.show()
        self.blocked.raise_()
        self.blocked.activateWindow()

    def request_access(self, item: t.BlockedItem) -> None:
        if item.pending:
            self.info(_("„{name}“ ist schon angefragt.").format(name=item.name))
            return
        parent = self.blocked if self.blocked.isVisible() else None
        dlg = AccessDialog(item, parent)
        if dlg.exec():
            self.client.send(dlg.request())
            self.show_chat()

    def _connection_changed(self, connected: bool) -> None:
        if not connected:
            self.tray.setIcon(render_icon("offline"))
            self.status_action.setText(_("Keine Verbindung zum kidctl-Dienst"))
        self.window.set_state(self.state, connected)

    def _first_notice(self) -> None:
        """Beim ersten Anmelden nach der Zuordnung einmal zeigen, dass der Account verwaltet wird und was erfasst wird."""
        flag = notice_flag()
        if self._notice_done or os.path.exists(flag):
            return
        self._notice_done = True
        try:
            os.makedirs(os.path.dirname(flag), exist_ok=True)
            with open(flag, "w", encoding="utf-8") as f:
                f.write("1\n")
        except OSError:
            pass   # dann eben beim nächsten Start noch einmal
        box = QMessageBox(QMessageBox.Icon.Information, "KidCTL", texts.first_notice())
        box.setModal(False)   # nicht blockierend: die Tray-App läuft weiter
        box.show()
        self._notice_box = box   # Referenz halten, sonst schließt Qt das Fenster sofort

    def _redraw_icon(self) -> None:
        state = self.state
        if state is not None and state.restricted:
            self.tray.setIcon(render_icon(texts.level(state)))

    def _state_changed(self, state: t.TrayState) -> None:
        self.state = state
        if self.countdown is not None:
            self.countdown.set_state(state)
        if not state.restricted:  # nicht zugeordneter User: nichts anzeigen
            if state.paused:       # Ruhemodus: Symbol mit Hinweis, sonst nichts
                self.tray.setIcon(render_icon("ok"))
                self.tray.setToolTip(texts.paused_line())
                self.status_action.setText(texts.paused_line())
                self.tray.show()
            else:
                self.tray.hide()
            self.window.hide()
            self.blocked.hide()
            return
        self._first_notice()
        self.chore_action.setVisible(bool(state.chores))
        self._redraw_icon()
        line = texts.status_line(state)
        self.tray.setToolTip("\n".join(texts.detail_lines(state)))
        self.status_action.setText(line)
        self.window.set_state(state, True)
        self.tray.show()


def toast_logo_path() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "KidCTL", "toast-logo.png")


def notice_flag() -> str:
    """Merker „Hinweis gezeigt“ im Profil des Kindes (löscht es ihn, kommt der Hinweis eben noch einmal)."""
    if WINDOWS:
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, "KidCTL", "notice-shown")
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "kidctl-tray", "notice-shown")


def instance_path() -> str | None:
    if WINDOWS:
        from .winplatform import instance_name
        return instance_name()
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    return os.path.join(runtime, INSTANCE_SOCKET) if runtime else None


def ask_running_instance(path: str, command: str = "show") -> bool:
    """Laufende Tray-App bitten, ihr Fenster zu zeigen (``show``) bzw. einen Toast-Knopf weiterzugeben
    (``action <id>``). False = keine läuft."""
    sock = QLocalSocket()
    sock.connectToServer(path)
    if not sock.waitForConnected(500):
        return False
    sock.write(command.encode() + b"\n")
    sock.flush()
    sock.waitForBytesWritten(500)
    sock.disconnectFromServer()
    return True


def serve_instance(path: str, tray: TrayApp) -> QLocalServer:
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    QLocalServer.removeServer(path)   # verwaister Socket einer abgestürzten Instanz
    server.listen(path)

    def on_ready(conn) -> None:
        while conn.canReadLine():
            command = bytes(conn.readLine()).decode(errors="replace").strip()
            kind, _sep, arg = command.partition(" ")
            if kind == "action" and arg:
                tray.action(arg[:64])
            else:
                tray.show_chat()

    def on_connection() -> None:
        while (conn := server.nextPendingConnection()) is not None:
            conn.readyRead.connect(lambda c=conn: on_ready(c))
            conn.disconnected.connect(conn.deleteLater)
    server.newConnection.connect(on_connection)
    return server


def main() -> int:
    texts.setup_language()   # vor dem Aufbau der Fenster
    show = "--show" in sys.argv[1:]
    command = "show"
    if WINDOWS:
        from .winplatform import parse_url, set_app_id
        set_app_id()
        for arg in sys.argv[1:]:   # kidctl://… (Klick auf einen Toast)
            if parsed := parse_url(arg):
                command = "show" if parsed[0] == "show" else f"action {parsed[1]}"
                show = parsed[0] == "show"
    app = QApplication(sys.argv)
    app.setApplicationName("kidctl-tray")
    # GNOME: Fenster dem sichtbaren Eintrag „KidCTL“ zuordnen (Symbol im Dock, anheftbar)
    gnome = "gnome" in os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    app.setDesktopFileName("kidctl" if gnome else "kidctl-tray")
    app.setQuitOnLastWindowClosed(False)
    from . import winstyle
    winstyle.apply(app)   # Windows: Fluent-Stil (Linux behält den nativen Look)
    path = instance_path()
    if path and ask_running_instance(path, command):
        return 0   # läuft schon – Fenster dort geöffnet bzw. Klick weitergegeben
    tray = TrayApp(app)  # Referenz halten – sonst räumt Python Objekt und Verbindungen ab
    server = serve_instance(path, tray) if path else None
    if show:
        tray.show_chat()
    code = app.exec()
    del tray, server
    return code
