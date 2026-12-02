import json

from kivy.app import App
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.properties import ListProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivymd.uix.screen import MDScreen

from config.settings import (
    CONNECTION_PROFILES,
    DEFAULT_PROFILE,
    DEFAULT_SCAN_TIME,
    TAGS_MAP_PATH,
)


class _TagRow(BoxLayout):
    """Linha de diagnóstico de uma tag na tabela."""

    def __init__(self, tag: str, meta: dict, even: bool, **kwargs):
        super().__init__(**kwargs)
        self.orientation = "horizontal"
        self.size_hint_y = None
        self.height = dp(26)
        self.padding = (dp(6), 0)
        self.tag_name = tag
        self.description = meta.get("description", "")

        bg = (0.90, 0.90, 0.90, 1) if even else (0.84, 0.84, 0.84, 1)
        with self.canvas.before:
            Color(*bg)
            self._rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._sync_rect, size=self._sync_rect)

        addr_str = f"{meta.get('type', '4X')} {meta.get('address', '-')}"
        if meta.get("bit") is not None:
            addr_str += f".{meta['bit']}"

        self.add_widget(self._cell(tag, 0.24, "left", bold=True))
        self.add_widget(self._cell(addr_str, 0.14, "center"))
        self.lbl_val = self._cell("---", 0.16, "right", bold=True, color=(0.05, 0.15, 0.45, 1))
        self.add_widget(self.lbl_val)
        self.add_widget(self._cell(meta.get("unit", "") or "-", 0.10, "center"))
        self.add_widget(self._cell(self.description, 0.36, "left"))

    def _sync_rect(self, *_args):
        self._rect.pos = self.pos
        self._rect.size = self.size

    @staticmethod
    def _cell(text: str, size_x: float, halign: str, bold: bool = False, color=(0.15, 0.15, 0.15, 1)):
        lbl = Label(
            text=str(text),
            font_size="11sp",
            bold=bold,
            color=color,
            size_hint_x=size_x,
            halign=halign,
            valign="middle",
            shorten=True,
            shorten_from="right",
        )
        lbl.bind(size=lbl.setter("text_size"))
        return lbl


class ConfigScreen(MDScreen):
    """Tela 5 (ISA-101 Nível 4): Configuração de conexão e diagnóstico de todas as tags."""

    profile_labels = ListProperty([p["label"] for p in CONNECTION_PROFILES.values()])

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._tags_meta = self._load_tags_map()
        self._rows: dict[str, _TagRow] = {}
        # Callbacks que o DataManager vai plugar na integração
        self.on_connect_callback = None
        self.on_disconnect_callback = None

    def _load_tags_map(self) -> dict:
        if not TAGS_MAP_PATH.exists():
            return {}
        with open(TAGS_MAP_PATH, "r", encoding="utf-8") as f:
            return json.load(f)

    def on_kv_post(self, _base_widget):
        default_cfg = CONNECTION_PROFILES[DEFAULT_PROFILE]
        self.ids.profile_spinner.text = default_cfg["label"]
        self._fill_fields(default_cfg)
        self.ids.inp_scan_time.text = str(DEFAULT_SCAN_TIME)
        self._populate_table()

    def _fill_fields(self, cfg: dict):
        self.ids.inp_host.text = str(cfg["host"])
        self.ids.inp_port.text = str(cfg["port"])
        self.ids.inp_unit_id.text = str(cfg["unit_id"])

    def on_select_profile(self, label: str):
        for cfg in CONNECTION_PROFILES.values():
            if cfg["label"] == label:
                self._fill_fields(cfg)
                break

    def _populate_table(self, query: str = ""):
        body = self.ids.tags_table_body
        body.clear_widgets()
        self._rows.clear()

        q = query.strip().lower()
        read_tags = [
            (tag, meta)
            for tag, meta in self._tags_meta.items()
            if "R" in meta.get("access", "R")
        ]

        shown = 0
        for tag, meta in read_tags:
            if q and q not in tag.lower() and q not in meta.get("description", "").lower():
                continue
            row = _TagRow(tag=tag, meta=meta, even=(shown % 2 == 0))
            self._rows[tag] = row
            body.add_widget(row)
            shown += 1

        self.ids.lbl_tags_count.text = f"DIAGNÓSTICO DE TAGS MONITORADAS ({shown} exibidas / {len(read_tags)} leitura)"

    def filter_tags(self, text: str):
        self._populate_table(query=text)

    def update_data(self, data: dict, is_stale: bool = False):
        """Atualiza os valores na tabela de diagnóstico a partir do DataManager."""
        for tag, row in self._rows.items():
            if is_stale or tag not in data:
                row.lbl_val.text = "---"
                row.lbl_val.color = (0.45, 0.45, 0.45, 1)
            else:
                val = data[tag]
                row.lbl_val.text = f"{val:.2f}" if isinstance(val, float) else str(val)
                row.lbl_val.color = (0.05, 0.15, 0.45, 1)

    def request_connect(self):
        host = self.ids.inp_host.text.strip()
        try:
            port = int(self.ids.inp_port.text.strip())
            unit_id = int(self.ids.inp_unit_id.text.strip())
            scan_time = float(self.ids.inp_scan_time.text.strip())
        except ValueError:
            self.ids.lbl_conn_feedback.text = "Erro: verifique Porta, Unit ID e Scan Time."
            return

        env_label = self.ids.profile_spinner.text
        app = App.get_running_app()
        app.active_env = env_label

        if self.on_connect_callback:
            self.on_connect_callback(host=host, port=port, unit_id=unit_id, scan_time=scan_time)
            self.ids.lbl_conn_feedback.text = f"Conectando em {host}:{port} (scan {scan_time}s)..."
        else:
            # Comportamento de teste visual antes de integrar o DataManager
            app.is_connected = True
            app.comm_status_text = f"CONECTADO ({host}:{port})"
            self.set_connection_state(True, f"Conectado (modo UI) em {host}:{port} | scan {scan_time}s")

    def request_disconnect(self):
        if self.on_disconnect_callback:
            self.on_disconnect_callback()
        app = App.get_running_app()
        app.is_connected = False
        app.comm_status_text = "DESCONECTADO — DADOS DESATUALIZADOS"
        self.set_connection_state(False, "Desconectado pelo operador.")

    def set_connection_state(self, connected: bool, message: str = ""):
        self.ids.btn_connect.disabled = connected
        self.ids.btn_disconnect.disabled = not connected
        self.ids.inp_host.disabled = connected
        self.ids.inp_port.disabled = connected
        self.ids.inp_unit_id.disabled = connected
        self.ids.profile_spinner.disabled = connected
        if message:
            self.ids.lbl_conn_feedback.text = message