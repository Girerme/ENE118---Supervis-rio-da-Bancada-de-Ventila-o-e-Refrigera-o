from datetime import datetime
from pathlib import Path

from kivy.clock import Clock
from kivy.lang import Builder
from kivy.properties import BooleanProperty, StringProperty
from kivymd.app import MDApp

from core.data_manager import DataManager
from core.sequence_controller import SequenceController


class SupervisorioApp(MDApp):
    active_env = StringProperty("SIMULADOR LOCAL")
    is_connected = BooleanProperty(False)
    comm_status_text = StringProperty("DESCONECTADO — DADOS DESATUALIZADOS")
    last_update_str = StringProperty("--:--:--")

    # Mapeamento de permissivas para comandos individuais de acionamento
    PERMISSIVE_BY_TAG = {
        "ve.liga_aq1": "aquecedor",
        "ve.liga_aq2": "aquecedor",
        "ve.liga_umi": "umidificador",
        "ve.liga_compressor": "compressor",
    }

    def build(self):
        self.title = "Supervisório ENE118 - Ventilação e Refrigeração"
        self.theme_cls.theme_style = "Light"
        self.theme_cls.primary_palette = "Slategray"

        self.data_manager = DataManager()
        self.sequence_controller = SequenceController(
            self.data_manager,
            on_log=self._on_sequence_log,
        )
        self._last_sample_ts = 0.0
        self._last_history_ts = 0.0
        self._last_connected_ui = None

        kv_dir = Path(__file__).parent / "kv"
        Builder.load_file(str(kv_dir / "plant_screen.kv"))
        Builder.load_file(str(kv_dir / "overview_screen.kv"))
        Builder.load_file(str(kv_dir / "trends_screen.kv"))
        Builder.load_file(str(kv_dir / "history_screen.kv"))
        Builder.load_file(str(kv_dir / "config_screen.kv"))
        Builder.load_file(str(kv_dir / "control_screen.kv"))
        return Builder.load_file(str(kv_dir / "main_layout.kv"))

    def on_start(self):
        sm = self.root.ids.screen_manager
        self._plant = sm.get_screen("plant")
        self._overview = sm.get_screen("overview")
        self._control = sm.get_screen("control")
        self._trends = sm.get_screen("trends")
        self._history = sm.get_screen("history")
        self._config = sm.get_screen("config")

        # Liga callbacks das telas ao backend
        self._plant.on_write_tag_callback = self._handle_write_tag
        self._plant.on_sequence_callback = self._handle_sequence
        self._config.on_connect_callback = self._handle_connect
        self._config.on_disconnect_callback = self._handle_disconnect
        self._control.on_write_tag_callback = self._handle_write_tag
        self._control.on_sequence_callback = self._handle_sequence

        Clock.schedule_interval(self._update_clock, 1.0)
        Clock.schedule_interval(self._poll_ui, 0.5)

    def on_stop(self):
        self.sequence_controller.cancel()
        self.data_manager.stop()

    def _update_clock(self, _dt):
        self.last_update_str = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

    def switch_screen(self, screen_name: str):
        self.root.ids.screen_manager.current = screen_name

    # ==================== CALLBACKS DE CONEXÃO ====================
    def _handle_connect(self, host: str, port: int, unit_id: int, scan_time: float):
        self.data_manager.stop()
        self.data_manager.client.configure(host=host, port=port, scan_time=scan_time)
        self._last_sample_ts = 0.0
        self.data_manager.start()

    def _handle_disconnect(self):
        self.sequence_controller.cancel()
        self.data_manager.stop()
        self._last_connected_ui = False
        self.is_connected = False
        self.comm_status_text = "DESCONECTADO — DADOS DESATUALIZADOS"
        self._config.set_connection_state(False, "Desconectado pelo operador.")

    # ==================== CALLBACKS DE ATUAÇÃO ====================
    def _handle_write_tag(self, tag: str, value):
        permissive = self.PERMISSIVE_BY_TAG.get(tag) if value else None
        ok, msg = self.sequence_controller.safe_write(tag, value, permissive_group=permissive)
        if not ok:
            self._control.ids.lbl_seq_status.text = msg
            self._plant.set_sequence_status(msg)
        return ok, msg

    def _handle_sequence(self, mode: str):
        if mode == "start":
            driver = self._control.DRIVER_MAP.get(self._control.ids.sp_driver.text, 2)
            try:
                freq = float(self._control.ids.inp_freq.text)
            except ValueError:
                freq = 35.0
            try:
                fv01 = float(self._control.ids.inp_mv.text)
            except ValueError:
                fv01 = 100.0
            ok, msg = self.sequence_controller.start_safe_startup(
                driver=driver, freq_hz=freq, fv01_pct=fv01
            )
        else:
            ok, msg = self.sequence_controller.start_safe_shutdown()

        if not ok:
            self._control.ids.lbl_seq_status.text = msg
            self._plant.set_sequence_status(msg)

    def _on_sequence_log(self, message: str):
        def _apply(_dt):
            self._control.ids.lbl_seq_status.text = message
            self._plant.set_sequence_status(message)
        Clock.schedule_once(_apply)

    # ==================== ATUALIZAÇÃO PERIÓDICA DA UI + ORM ====================
    def _build_flat_data(self, snapshot: dict) -> dict:
        """Converte o snapshot do DataManager para o formato esperado pelas telas."""
        flat = {
            tag: info["value"]
            for tag, info in snapshot.items()
            if info.get("value") is not None
        }

        # Estados dos equipamentos (invert_logic já foi corrigido no DataManager: 1 = ligado)
        flat["ventilador_running"] = bool(
            flat.get("ve.habilita")
            or flat.get("ve.status_ats48")
            or flat.get("ve.status_atv31")
            or flat.get("ve.status_tesys")
        )
        flat["compressor_running"] = bool(flat.get("ve.st_compressor", 0))
        flat["condensador_running"] = bool(flat.get("ve.status_m3", 0))
        flat["aq1_running"] = bool(flat.get("ve.st_aq1", 0))
        flat["aq2_running"] = bool(flat.get("ve.st_aq2", 0))
        flat["umi_running"] = bool(flat.get("ve.status_umi", 0))

        # Alarmes redundantes nos cards de equipamentos
        flat["ventilador_alarm"] = 2 if flat.get("ve.baixa_vazao") == 1 else 0
        comp_pressure_alarm = any(
            flat.get(t) == 1 for t in ("ve.psl01", "ve.psl02", "ve.psh01", "ve.psh02")
        )
        flat["compressor_alarm"] = 1 if comp_pressure_alarm else 0
        flat["condensador_alarm"] = 2 if flat.get("ve.alarme_termo") == 1 else 0
        flat["umi_alarm"] = 2 if flat.get("ve.nb_umidificador") == 1 else 0
        flat["aq1_alarm"] = 0
        flat["aq2_alarm"] = 0

        return flat

    def _poll_ui(self, _dt):
        status = self.data_manager.get_status()
        connected = status["connected"]
        stale = status["stale"]

        # Atualiza barra superior e estado dos botões na tela de conexão
        self.is_connected = connected and not stale
        if connected and not stale:
            self.comm_status_text = f"CONECTADO ({status['host']}:{status['port']})"
        elif connected and stale:
            self.comm_status_text = "AGUARDANDO LEITURA — DADOS DESATUALIZADOS"
        else:
            self.comm_status_text = "FALHA / DESCONECTADO — DADOS DESATUALIZADOS"

        if self._last_connected_ui != connected:
            self._last_connected_ui = connected
            self._config.set_connection_state(connected, status["message"])

        snapshot = self.data_manager.get_snapshot()
        flat = self._build_flat_data(snapshot)

        # Propaga os dados para as telas
        self._plant.update_data(flat, is_stale=stale)
        self._overview.update_data(flat, is_stale=stale)
        self._config.update_data(flat, is_stale=stale)
        self._control.update_data(flat, is_stale=stale)

        # Só envia para Tendências e Histórico ORM quando chegar uma amostra nova e válida
        sample_ts = status["last_update"]
        if not stale and sample_ts > self._last_sample_ts:
            self._last_sample_ts = sample_ts
            self._trends.push_sample(flat)

            # Grava variáveis prioritárias no SQLite a cada 2 segundos
            if (sample_ts - self._last_history_ts) >= 2.0:
                self._last_history_ts = sample_ts
                readings = [
                    {"tag": tag, "value": info["value"], "unit": info["unit"]}
                    for tag, info in snapshot.items()
                    if info.get("priority") and info.get("value") is not None
                ]
                self._history.repo.save_batch(readings)