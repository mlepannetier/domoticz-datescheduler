"""
<plugin key="DateScheduler" name="Date Scheduler (pause par dates)" author="mlepannetier" version="1.0.0">
    <description>
        <h2>Date Scheduler</h2>
        Met en pause un automatisme entre une date de debut et une date de fin (incluses),
        comme la suspension d'une alarme sur Android.<br/>
        <h3>Devices</h3>
        <ul style="list-style-type:square">
            <li>Pause - interrupteur : On = pause active, Off = fonctionnement normal</li>
            <li>Statut - texte : periode programmee et etat (aucune, en attente, suspendu, termine)</li>
        </ul>
        <h3>Interface</h3>
        Menu Custom &gt; DateScheduler : calendriers de debut et de fin, Enregistrer, Reprendre maintenant.
    </description>
    <params>
        <param field="Mode6" label="Debug" width="75px">
            <options>
                <option label="True" value="Debug"/>
                <option label="False" value="Normal" default="true"/>
            </options>
        </param>
    </params>
</plugin>
"""
import json
import os
import shutil
import tempfile
import filecmp
from datetime import date, datetime, timedelta

import Domoticz

PLUGIN_VERSION = "1.0.0"
PAGE_NAME = "DateScheduler.html"

UNIT_PAUSE = 1
UNIT_STATUS = 2

STATE_NONE = "none"
STATE_PENDING = "pending"
STATE_ACTIVE = "active"
STATE_DONE = "done"

STATE_LABELS = {
    STATE_NONE: "Aucune pause programmee",
    STATE_PENDING: "En attente",
    STATE_ACTIVE: "Suspendu",
    STATE_DONE: "Termine",
}


def parse_date(value):
    if not value:
        return None
    return datetime.strptime(str(value), "%Y-%m-%d").date()


def fmt_date(d):
    return d.strftime("%d/%m/%Y") if d else ""


def compute_state(start, end, today):
    """Start and end dates are both inclusive: the pause covers the whole end day."""
    if start is None or end is None:
        return STATE_NONE
    if today < start:
        return STATE_PENDING
    if today > end:
        return STATE_DONE
    return STATE_ACTIVE


def status_text(start, end, state):
    if state == STATE_NONE:
        return STATE_LABELS[STATE_NONE]
    period = "du %s au %s" % (fmt_date(start), fmt_date(end))
    if state == STATE_PENDING:
        return "En attente : pause %s" % period
    if state == STATE_ACTIVE:
        return "Suspendu %s (reprise le %s)" % (period, fmt_date(end + timedelta(days=1)))
    return "Termine : pause %s" % period


class BasePlugin:
    def __init__(self):
        self.start = None
        self.end = None

    # ---------- lifecycle ----------

    def onStart(self):
        if Parameters["Mode6"] == "Debug":
            Domoticz.Debugging(1)
        Domoticz.Log("DateScheduler v%s started (hwid=%s)" % (PLUGIN_VERSION, Parameters["HardwareID"]))

        if UNIT_PAUSE not in Devices:
            Domoticz.Device(Name="Pause", Unit=UNIT_PAUSE, TypeName="Switch", Used=1).Create()
        if UNIT_STATUS not in Devices:
            Domoticz.Device(Name="Statut", Unit=UNIT_STATUS, TypeName="Text", Used=1).Create()

        self._load()
        self._install_page()
        Domoticz.Heartbeat(30)
        self.refresh(force=True)

    def onStop(self):
        Domoticz.Log("DateScheduler stopped")

    def onHeartbeat(self):
        self.refresh()

    # ---------- device commands (UI switch, Lua, JSON API) ----------

    def onCommand(self, Unit, Command, Level, Hue):
        Domoticz.Debug("onCommand unit=%s command=%s" % (Unit, Command))
        if Unit != UNIT_PAUSE:
            return
        today = date.today()
        state = compute_state(self.start, self.end, today)
        cmd = Command.strip().lower()
        if cmd == "off":
            # "Reprendre maintenant": only an active pause is cancelled, a future one is kept
            if state == STATE_ACTIVE:
                self._set_period(None, None)
        elif cmd == "on":
            # Start the pause now, keeping the planned end date if it is still valid
            if state != STATE_ACTIVE:
                end = self.end if (self.end and self.end >= today) else today
                self._set_period(today, end)
        self.refresh(force=True)

    # ---------- web page channel ----------

    def onWebSocketMessage(self, Data):
        try:
            msg = json.loads(Data) if isinstance(Data, str) else Data
        except ValueError:
            msg = {}
        if not isinstance(msg, dict):
            return
        cmd = msg.get("cmd")
        Domoticz.Debug("onWebSocketMessage: %s" % msg)

        if cmd == "set":
            try:
                start = parse_date(msg.get("start"))
                end = parse_date(msg.get("end"))
            except ValueError:
                self._send_error("Date invalide")
                return
            if start is None or end is None:
                self._send_error("Les deux dates sont obligatoires")
                return
            if end < start:
                self._send_error("La date de fin doit etre posterieure ou egale a la date de debut")
                return
            if end < date.today():
                self._send_error("La date de fin est deja passee")
                return
            self._set_period(start, end)
            self.refresh(force=True)
        elif cmd in ("resume", "clear"):
            self._set_period(None, None)
            self.refresh(force=True)
        else:
            # "get" or anything else: just publish the current state
            self._publish(compute_state(self.start, self.end, date.today()))

    # ---------- internals ----------

    def refresh(self, force=False):
        state = compute_state(self.start, self.end, date.today())
        n_value = 1 if state == STATE_ACTIVE else 0
        s_value = "On" if n_value else "Off"
        text = status_text(self.start, self.end, state)

        if UNIT_PAUSE in Devices:
            dev = Devices[UNIT_PAUSE]
            if force or dev.nValue != n_value or dev.sValue != s_value:
                dev.Update(nValue=n_value, sValue=s_value)
        if UNIT_STATUS in Devices:
            dev = Devices[UNIT_STATUS]
            if force or dev.sValue != text:
                dev.Update(nValue=0, sValue=text)
        if force:
            self._publish(state)

    def _publish(self, state):
        Domoticz.WebSocketSend({
            "type": "state",
            "name": Parameters["Name"],
            "start": self.start.isoformat() if self.start else "",
            "end": self.end.isoformat() if self.end else "",
            "state": state,
            "label": STATE_LABELS[state],
            "text": status_text(self.start, self.end, state),
            "today": date.today().isoformat(),
        })

    def _send_error(self, message):
        Domoticz.Error(message)
        Domoticz.WebSocketSend({"type": "error", "name": Parameters["Name"], "message": message})

    def _set_period(self, start, end):
        self.start, self.end = start, end
        Domoticz.Configuration({
            "start": start.isoformat() if start else "",
            "end": end.isoformat() if end else "",
        })
        Domoticz.Log("Pause programmee : %s" % status_text(start, end, compute_state(start, end, date.today())))

    def _load(self):
        try:
            config = Domoticz.Configuration() or {}
            self.start = parse_date(config.get("start"))
            self.end = parse_date(config.get("end"))
        except Exception as e:
            Domoticz.Error("Lecture de la configuration impossible : %r" % e)
            self.start = self.end = None

    def _templates_dir(self):
        # In Docker the plugin lives in userdata/plugins, so plugin_dir/../.. is not the Domoticz root.
        plugin_dir = os.path.dirname(os.path.abspath(__file__))
        candidates = [
            Parameters.get("StartupFolder") or "",
            os.getcwd(),
            os.path.join(plugin_dir, "..", ".."),
            os.path.join(plugin_dir, "..", "..", ".."),
        ]
        for root in candidates:
            www = os.path.join(os.path.abspath(root), "www")
            if root != "" and os.path.isdir(www):
                return os.path.join(www, "templates")
        return None

    def _install_page(self):
        source = os.path.join(os.path.dirname(os.path.abspath(__file__)), PAGE_NAME)
        dest_dir = self._templates_dir()
        if dest_dir is None:
            Domoticz.Error("Dossier www de Domoticz introuvable, page %s non installee" % PAGE_NAME)
            return
        dest = os.path.join(dest_dir, PAGE_NAME)
        try:
            os.makedirs(dest_dir, exist_ok=True)
            if os.path.isfile(dest) and filecmp.cmp(source, dest, shallow=False):
                return
            fd, tmp = tempfile.mkstemp(prefix=".datescheduler-", dir=dest_dir)
            os.close(fd)
            try:
                shutil.copyfile(source, tmp)
                os.chmod(tmp, 0o644)
                os.replace(tmp, dest)
            finally:
                if os.path.exists(tmp):
                    os.remove(tmp)
            Domoticz.Log("Page installee : %s" % dest)
        except Exception as e:
            if not os.path.isfile(dest):
                Domoticz.Error("Installation de la page impossible : %r" % e)


_plugin = BasePlugin()


def onStart():
    _plugin.onStart()


def onStop():
    _plugin.onStop()


def onHeartbeat():
    _plugin.onHeartbeat()


def onCommand(Unit, Command, Level, Hue):
    _plugin.onCommand(Unit, Command, Level, Hue)


def onWebSocketMessage(Data):
    _plugin.onWebSocketMessage(Data)
