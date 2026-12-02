from kivymd.uix.screen import MDScreen


class OverviewScreen(MDScreen):
    """Tela 1 (ISA-101 Nível 1-2): Visão geral da bancada de Ventilação e Refrigeração."""

    # Mapeamento: tag do CLP -> id do AnalogBar no .kv
    ANALOG_TAG_MAP = {
        "ve.temperatura": "bar_temp_saida",
        "ve.velocidade": "bar_vel_ar",
        "ve.vazao": "bar_vazao_ar",
        "ve.pit03": "bar_pit03",
        "ve.tit01": "bar_tit01",
        "ve.tit02": "bar_tit02",
        "ve.pit01": "bar_pit01",
        "ve.pit02": "bar_pit02",
        "ve.encoder": "bar_encoder",
        "ve.torque_axial1": "bar_torque",
    }

    def update_data(self, data: dict, is_stale: bool = False):
        """Atualiza todos os widgets da tela a partir do dicionário do DataManager."""
        # Atualiza barras analógicas
        for tag, widget_id in self.ANALOG_TAG_MAP.items():
            bar = self.ids.get(widget_id)
            if not bar:
                continue
            bar.is_stale = is_stale
            if not is_stale and tag in data:
                bar.value = float(data[tag])

        # Atualiza cards de equipamentos (já considerando lógica invertida tratada no DataManager)
        eq_map = {
            "eq_ventilador": ("ventilador_running", "ventilador_alarm"),
            "eq_compressor": ("compressor_running", "compressor_alarm"),
            "eq_condensador": ("condensador_running", "condensador_alarm"),
            "eq_aq1": ("aq1_running", "aq1_alarm"),
            "eq_aq2": ("aq2_running", "aq2_alarm"),
            "eq_umidificador": ("umi_running", "umi_alarm"),
        }
        for widget_id, (run_key, alm_key) in eq_map.items():
            card = self.ids.get(widget_id)
            if not card:
                continue
            card.is_stale = is_stale
            if not is_stale:
                card.is_running = bool(data.get(run_key, False))
                card.alarm_priority = int(data.get(alm_key, 0))