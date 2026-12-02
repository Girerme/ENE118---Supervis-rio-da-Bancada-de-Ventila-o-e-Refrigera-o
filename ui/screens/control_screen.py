from kivymd.uix.screen import MDScreen


class ControlScreen(MDScreen):
    """Tela 2 (ISA-101 Nível 2-3): Atuação dos subsistemas e sequência coordenada."""

    DRIVER_MAP = {"Soft-start": 1, "Inversor": 2, "Direta": 3}
    DRIVER_CMD_TAG = {"Soft-start": "ve.ats48", "Inversor": "ve.atv31", "Direta": "ve.tesys"}

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Callbacks plugados pelo DataManager / SequenceController na integração
        self.on_write_tag_callback = None
        self.on_sequence_callback = None
        self._last_fan_cmd = "--"
        self._last_sub_cmd = "--"

    def _emit_write(self, tag: str, value):
        if self.on_write_tag_callback:
            self.on_write_tag_callback(tag, value)

    # ==================== PAINEL 1: VENTILAÇÃO ====================
    def select_fan_type(self, label: str):
        val = 1 if label == "Axial" else 0
        self._emit_write("ve.sel_tipo_ventilador", val)
        self._last_fan_cmd = f"Ventilador={label}"
        self._refresh_fan_feedback()

    def select_driver(self, label: str):
        val = self.DRIVER_MAP.get(label, 2)
        self._emit_write("ve.sel_driver", val)
        self._last_fan_cmd = f"Partida={label}"
        self._refresh_fan_feedback()

    def cmd_fan(self, action: int):
        driver = self.ids.sp_driver.text
        tag = self.DRIVER_CMD_TAG.get(driver, "ve.atv31")
        action_name = {1: "LIGAR", 0: "DESLIGAR", 2: "RESET"}.get(action, str(action))
        self._emit_write(tag, action)
        self._last_fan_cmd = f"{action_name} ({driver})"
        self._refresh_fan_feedback()

    def apply_fan_params(self):
        try:
            freq = max(0.0, min(60.0, float(self.ids.inp_freq.text)))
            acc = max(10.0, min(60.0, float(self.ids.inp_acc.text)))
            dcc = max(10.0, min(60.0, float(self.ids.inp_dcc.text)))
        except ValueError:
            self.ids.lbl_fan_feedback.text = "Erro: informe valores numéricos válidos para frequência e rampas."
            return

        driver = self.ids.sp_driver.text
        if driver == "Soft-start":
            self._emit_write("ve.ats48_acc", acc)
            self._emit_write("ve.ats48_dcc", dcc)
        else:
            self._emit_write("ve.atv31_velocidade", freq)
            self._emit_write("ve.atv31_acc", acc)
            self._emit_write("ve.atv31_dcc", dcc)

        self._last_fan_cmd = f"Freq={freq:.1f}Hz, Acc={acc:.0f}s, Dcc={dcc:.0f}s"
        self._refresh_fan_feedback()

    def _refresh_fan_feedback(self, clp_state: str = "Aguardando retorno"):
        self.ids.lbl_fan_feedback.text = f"Comando: {self._last_fan_cmd}  |  Retorno CLP: {clp_state}"

    # ==================== PAINEL 2: REFRIGERAÇÃO / AQUECIMENTO / FLUXO ====================
    def select_compressor(self, label: str):
        val = 0 if label == "Scroll" else 1
        self._emit_write("ve.sel_tipo_compressor", val)
        self._last_sub_cmd = f"Compressor={label}"
        self._refresh_sub_feedback()

    def cmd_compressor(self, turn_on: bool):
        tag = "ve.liga_compressor" if turn_on else "ve.desliga_compressor"
        self._emit_write(tag, 1)
        self._last_sub_cmd = "LIGAR Compressor" if turn_on else "DESLIGAR Compressor"
        self._refresh_sub_feedback()

    def set_scroll_speed(self):
        try:
            hz = max(0, min(60, int(self.ids.inp_scroll_hz.text)))
        except ValueError:
            return
        self._emit_write("ve.velocidade_scroll", hz)
        self._last_sub_cmd = f"Scroll={hz} Hz"
        self._refresh_sub_feedback()

    def set_thermostat(self):
        try:
            sp = max(18, min(30, int(self.ids.inp_sp_termo.text)))
        except ValueError:
            return
        self._emit_write("ve.sp_termo", sp)
        self._last_sub_cmd = f"Termostato={sp} °C"
        self._refresh_sub_feedback()

    def cmd_heater(self, idx: int, turn_on: bool):
        tag = f"ve.{'liga' if turn_on else 'desliga'}_aq{idx}"
        self._emit_write(tag, 1)
        self._last_sub_cmd = f"{'LIGAR' if turn_on else 'DESLIGAR'} AQ-0{idx}"
        self._refresh_sub_feedback()

    def cmd_humidifier(self, turn_on: bool):
        tag = "ve.liga_umi" if turn_on else "ve.desliga_umi"
        self._emit_write(tag, 1)
        self._last_sub_cmd = "LIGAR Umidificador" if turn_on else "DESLIGAR Umidificador"
        self._refresh_sub_feedback()

    def select_pid_mode(self, label: str):
        val = 0 if label == "Automático" else 1
        self._emit_write("ve.sel_pid", val)
        self._last_sub_cmd = f"PID={label}"
        self._refresh_sub_feedback()

    def apply_damper_mv(self):
        try:
            mv = max(0.0, min(100.0, float(self.ids.inp_mv.text)))
        except ValueError:
            return
        self._emit_write("ve.mv_escreve", mv)
        self._last_sub_cmd = f"Pá FV-01={mv:.1f}%"
        self._refresh_sub_feedback()

    def _refresh_sub_feedback(self, clp_state: str = "Aguardando retorno"):
        self.ids.lbl_sub_feedback.text = f"Comando: {self._last_sub_cmd}  |  Retorno CLP: {clp_state}"

    # ==================== PAINEL 3: SEQUÊNCIA COORDENADA ====================
    def run_sequence(self, mode: str):
        if self.on_sequence_callback:
            self.on_sequence_callback(mode)
        label = "PARTIDA COORDENADA" if mode == "start" else "PARADA SEGURA"
        self.ids.lbl_seq_status.text = f"Sequência: {label} solicitada."

    def update_data(self, data: dict, is_stale: bool = False):
        """Atualiza os retornos confirmados do CLP e o checklist de permissões."""
        if is_stale:
            self._refresh_fan_feedback("DESATUALIZADO")
            self._refresh_sub_feedback("DESATUALIZADO")
            self.ids.lbl_permissives.text = (
                "Permissões: [Comunicação: FALHA]  [Ventilador Ativo: --]  [Nível Umidificador: --]"
            )
            return

        fan_on = bool(data.get("ventilador_running", False))
        comp_on = bool(data.get("compressor_running", False))
        aq1_on = bool(data.get("aq1_running", False))
        aq2_on = bool(data.get("aq2_running", False))
        umi_on = bool(data.get("umi_running", False))
        umi_low = bool(data.get("ve.nb_umidificador", False))

        self._refresh_fan_feedback("LIGADO" if fan_on else "PARADO")
        self._refresh_sub_feedback(
            f"Comp={'LIGADO' if comp_on else 'PARADO'} | "
            f"AQ1={'ON' if aq1_on else 'OFF'} | AQ2={'ON' if aq2_on else 'OFF'} | "
            f"Umid={'ON' if umi_on else 'OFF'}"
        )
        self.ids.lbl_permissives.text = (
            f"Permissões: [Comunicação: OK]  "
            f"[Ventilador Ativo: {'OK' if fan_on else 'PARADO'}]  "
            f"[Nível Umidificador: {'BAIXO' if umi_low else 'OK'}]"
        )