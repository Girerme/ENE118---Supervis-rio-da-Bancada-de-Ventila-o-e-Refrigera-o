import math

from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.properties import BooleanProperty, NumericProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivymd.uix.screen import MDScreen

from ui.widgets.plant_popups import (
    CompressorControlPopup,
    MotorControlPopup,
    PidControlPopup,
)


class PlantDiagram(FloatLayout):
    """Desenha o esquemático P&ID da bancada (duto, pá FV-01, serpentinas e tubulação) no padrão ISA-101."""

    damper_pct = NumericProperty(50.0)
    fan_running = BooleanProperty(False)
    m3_running = BooleanProperty(False)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(
            pos=self._redraw,
            size=self._redraw,
            damper_pct=self._redraw,
            fan_running=self._redraw,
            m3_running=self._redraw,
        )

    def _px(self, nx: float) -> float:
        return self.x + nx * self.width

    def _py(self, ny: float) -> float:
        return self.y + ny * self.height

    def _redraw(self, *_args):
        self.canvas.before.clear()
        if self.width < 50 or self.height < 50:
            return

        px, py = self._px, self._py
        with self.canvas.before:
            # Fundo neutro do diagrama (ISA-101)
            Color(0.86, 0.86, 0.86, 1)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[6])
            Color(0.65, 0.65, 0.65, 1)
            Line(rounded_rectangle=(self.x, self.y, self.width, self.height, 6), width=1.2)

            # DUTO PRINCIPAL DE VENTILAÇÃO
            duct_x0, duct_x1 = px(0.15), px(0.96)
            duct_y0, duct_y1 = py(0.66), py(0.84)
            Color(0.75, 0.77, 0.79, 1)
            Rectangle(pos=(duct_x0, duct_y0), size=(duct_x1 - duct_x0, duct_y1 - duct_y0))
            Color(0.28, 0.30, 0.33, 1)
            Line(rectangle=(duct_x0, duct_y0, duct_x1 - duct_x0, duct_y1 - duct_y0), width=1.8)

            # Conexão vertical do Motor/Ventilador (M-02) ao duto
            Color(0.32, 0.34, 0.37, 1)
            Line(points=[px(0.18), py(0.64), px(0.18), py(0.66)], width=4.0)

            # Tomadas de sensores acima do duto (PIT-03, FV-01, Saída de Ar)
            Color(0.35, 0.35, 0.35, 1)
            Line(points=[px(0.21), py(0.84), px(0.21), py(0.87)], width=1.5)
            Line(points=[px(0.38), py(0.84), px(0.38), py(0.87)], width=1.5)
            Line(points=[px(0.88), py(0.84), px(0.88), py(0.86)], width=1.5)

            # Pá de fluxo FV-01 giratória dentro do duto (0%=vertical fechada, 100%=horizontal aberta)
            cx, cy = px(0.38), py(0.75)
            half_len = (duct_y1 - duct_y0) * 0.42
            pct = max(0.0, min(100.0, float(self.damper_pct)))
            angle = math.radians(90.0 * (1.0 - pct / 100.0))  # 90°=fechada, 0°=aberta
            dx = half_len * math.cos(angle)
            dy = half_len * math.sin(angle)
            Color(0.15, 0.15, 0.15, 1)
            Line(points=[cx - dx, cy - dy, cx + dx, cy + dy], width=2.8)
            Ellipse(pos=(cx - 4, cy - 4), size=(8, 8))

            # Setas sutis de direção do fluxo de ar
            Color(0.42, 0.45, 0.48, 1)
            for ax in (0.26, 0.45):
                x_arr = px(ax)
                y_arr = py(0.75)
                Line(points=[x_arr - 12, y_arr, x_arr + 12, y_arr], width=1.4)
                Line(points=[x_arr + 6, y_arr + 5, x_arr + 12, y_arr, x_arr + 6, y_arr - 5], width=1.4)

            # EVAPORADOR (SERPENTINA NO DUTO)
            Color(0.24, 0.42, 0.62, 1)  # Azul dessaturado (sucção/fria)
            evap_pts = [
                px(0.51), py(0.45),
                px(0.51), py(0.81),
                px(0.525), py(0.81),
                px(0.525), py(0.69),
                px(0.54), py(0.69),
                px(0.54), py(0.81),
                px(0.555), py(0.81),
                px(0.555), py(0.45),
            ]
            Line(points=evap_pts, width=2.4)

            # LINHA FRIA / SUCÇÃO (CANO AZUL)
            Color(0.24, 0.42, 0.62, 1)
            Line(points=[px(0.51), py(0.45), px(0.06), py(0.45)], width=2.6)
            # Ramos para XV-01 (Scroll) e XV-03 (Hermético)
            Line(points=[px(0.06), py(0.45), px(0.06), py(0.28)], width=2.4)
            Line(points=[px(0.22), py(0.45), px(0.22), py(0.28)], width=2.4)
            # Tomadas PIT-01 e TIT-01
            Line(points=[px(0.325), py(0.45), px(0.325), py(0.49)], width=1.4)
            Line(points=[px(0.445), py(0.45), px(0.445), py(0.49)], width=1.4)

            # LINHA QUENTE / DESCARGA (CANO VERMELHO DESSATURADO)
            Color(0.65, 0.30, 0.28, 1)
            # Saída dos compressores para o condensador
            Line(points=[px(0.12), py(0.28), px(0.12), py(0.32), px(0.48), py(0.32), px(0.48), py(0.25)], width=2.4)
            Line(points=[px(0.28), py(0.28), px(0.28), py(0.32)], width=2.4)
            # Serpentina do Condensador (M-03)
            cond_pts = []
            for idx, ny in enumerate((0.25, 0.21, 0.17, 0.13, 0.09)):
                x_left, x_right = px(0.48), px(0.65)
                if idx % 2 == 0:
                    cond_pts.extend([x_left, py(ny), x_right, py(ny)])
                else:
                    cond_pts.extend([x_right, py(ny), x_left, py(ny)])
            Line(points=cond_pts, width=2.4)

            # LINHA DE LÍQUIDO / EXPANSÃO (RETORNO AO EVAPORADOR)
            Color(0.58, 0.52, 0.30, 1)  # Ocre neutro dessaturado
            Line(
                points=[
                    px(0.65), py(0.09),
                    px(0.68), py(0.09),
                    px(0.68), py(0.23),
                    px(0.73), py(0.23),
                ],
                width=2.2,
            )
            # Reservatório de líquido (esquemático plano)
            Color(0.76, 0.76, 0.76, 1)
            RoundedRectangle(pos=(px(0.73), py(0.16)), size=(px(0.07) - px(0.0), py(0.16) - py(0.0)), radius=[4])
            Color(0.30, 0.30, 0.30, 1)
            Line(rounded_rectangle=(px(0.73), py(0.16), px(0.07) - px(0.0), py(0.16) - py(0.0), 4), width=1.4)

            # Retorno do reservatório pela direita até o evaporador
            Color(0.58, 0.52, 0.30, 1)
            Line(
                points=[
                    px(0.80), py(0.24),
                    px(0.90), py(0.24),
                    px(0.90), py(0.45),
                    px(0.555), py(0.45),
                ],
                width=2.2,
            )


class SensorBox(BoxLayout):
    """Caixa compacta de leitura analógica ISA-101 sobre o sinótico."""

    title = StringProperty("TAG")
    value_text = StringProperty("---")
    is_stale = BooleanProperty(True)


class ValveBadge(BoxLayout):
    """Indicador ISA-101 de estado de válvula (ABERTA = claro, FECHADA = escuro)."""

    title = StringProperty("XV")
    is_open = BooleanProperty(False)
    is_stale = BooleanProperty(True)


class EquipControlTile(BoxLayout):
    """Bloco compacto ISA-101 de equipamento com botão Ligar/Desligar integrado."""

    title = StringProperty("EQ")
    is_running = BooleanProperty(False)
    is_stale = BooleanProperty(True)
    alarm_priority = NumericProperty(0)
    is_selected = BooleanProperty(True)


class PlantScreen(MDScreen):
    """Tela 1: Mapa Sinótico da Planta (P&ID ISA-101) com botões inline e popups."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.on_write_tag_callback = None
        self.on_sequence_callback = None
        self._last_data: dict = {}
        self._last_stale: bool = True
        self._active_popup = None
        self._selected_comp_type = 0  # 0=Scroll, 1=Hermético

    def _emit_write(self, tag: str, value):
        if self.on_write_tag_callback:
            return self.on_write_tag_callback(tag, value)
        return False, "Backend não conectado."

    # BOTÕES INLINE NA PLANTA
    def toggle_fan(self):
        running = bool(self._last_data.get("ventilador_running", False))
        # Usa o driver indicado pelo CLP (1=Soft, 2=Inversor, 3=Direta) ou Inversor por padrão
        drv = self._last_data.get("ve.indica_driver", 2)
        tag = {1: "ve.ats48", 2: "ve.atv31", 3: "ve.tesys"}.get(drv, "ve.atv31")
        self._emit_write(tag, 0 if running else 1)

    def toggle_heater(self, idx: int):
        key = f"aq{idx}_running"
        running = bool(self._last_data.get(key, False))
        if running:
            self._emit_write(f"ve.liga_aq{idx}", 0)
            self._emit_write(f"ve.desliga_aq{idx}", 1)
        else:
            self._emit_write(f"ve.desliga_aq{idx}", 0)
            self._emit_write(f"ve.liga_aq{idx}", 1)

    def toggle_humidifier(self):
        running = bool(self._last_data.get("umi_running", False))
        if running:
            self._emit_write("ve.liga_umi", 0)
            self._emit_write("ve.desliga_umi", 1)
        else:
            self._emit_write("ve.desliga_umi", 0)
            self._emit_write("ve.liga_umi", 1)

    def toggle_compressor(self, comp_type: int):
        """comp_type: 0 = Scroll, 1 = Hermético."""
        current_type = int(self._last_data.get("ve.sel_tipo_compressor", self._selected_comp_type))
        if current_type != comp_type:
            self._selected_comp_type = comp_type
            self._emit_write("ve.sel_tipo_compressor", comp_type)
            return

        running = bool(self._last_data.get("compressor_running", False))
        if running:
            self._emit_write("ve.liga_compressor", 0)
            self._emit_write("ve.desliga_compressor", 1)
        else:
            self._emit_write("ve.desliga_compressor", 0)
            self._emit_write("ve.liga_compressor", 1)

    def run_sequence(self, mode: str):
        if self.on_sequence_callback:
            self.on_sequence_callback(mode)

    def set_sequence_status(self, message: str):
        if "lbl_plant_seq" in self.ids:
            self.ids.lbl_plant_seq.text = message

    # POPUPS DE CONFIGURAÇÃO
    def _open_popup(self, popup):
        if self._active_popup:
            self._active_popup.dismiss()
        self._active_popup = popup
        popup.bind(on_dismiss=self._clear_popup)
        popup.update_data(self._last_data, is_stale=self._last_stale)
        popup.open()

    def _clear_popup(self, *_args):
        self._active_popup = None

    def open_motor_popup(self):
        drv_num = self._last_data.get("ve.indica_driver", 2)
        drv_name = {1: "Soft-start", 2: "Inversor", 3: "Direta"}.get(drv_num, "Inversor")
        self._open_popup(MotorControlPopup(on_write=self._emit_write, initial_driver=drv_name))

    def open_pid_popup(self):
        self._open_popup(PidControlPopup(on_write=self._emit_write))

    def open_compressor_popup(self, comp_type: int = 0):
        self._selected_comp_type = comp_type
        self._open_popup(CompressorControlPopup(on_write=self._emit_write, initial_type=comp_type))

    # ==================== ATUALIZAÇÃO PERIÓDICA ====================
    def update_data(self, data: dict, is_stale: bool = False):
        self._last_data = data
        self._last_stale = is_stale

        def fmt(tag: str, unit: str, dec: int = 1) -> str:
            if is_stale or tag not in data:
                return "---"
            return f"{float(data[tag]):.{dec}f} {unit}"

        # Sensores analógicos na planta
        self.ids.sens_pit03.is_stale = is_stale
        self.ids.sens_pit03.value_text = fmt("ve.pit03", "mmH2O", 1)

        self.ids.sens_pit01.is_stale = is_stale
        self.ids.sens_pit01.value_text = fmt("ve.pit01", "psi", 1)

        self.ids.sens_tit01.is_stale = is_stale
        self.ids.sens_tit01.value_text = fmt("ve.tit01", "°C", 1)

        self.ids.sens_pit02.is_stale = is_stale
        self.ids.sens_pit02.value_text = fmt("ve.pit02", "psi", 1)

        self.ids.sens_tit02.is_stale = is_stale
        self.ids.sens_tit02.value_text = fmt("ve.tit02", "°C", 1)

        # Saída de ar (topo direito)
        self.ids.lbl_exit_vazao.text = f"Vazão: {fmt('ve.vazao', 'm³/h', 1)}"
        self.ids.lbl_exit_vel.text = f"Veloc.: {fmt('ve.velocidade', 'm/s', 2)}"
        self.ids.lbl_exit_temp.text = f"Temp.: {fmt('ve.temperatura', '°C', 1)}"

        # Pá FV-01
        mv = data.get("ve.mv_le")
        if not is_stale and isinstance(mv, (int, float)):
            self.ids.diagram.damper_pct = float(mv)
            self.ids.lbl_fv01_val.text = f"FV-01: {mv:.0f} %"
        else:
            self.ids.lbl_fv01_val.text = "FV-01: ---"

        # Motor / Ventilador (M-02)
        fan_on = bool(data.get("ventilador_running", False))
        self.ids.diagram.fan_running = fan_on and not is_stale
        self.ids.tile_motor.is_stale = is_stale
        self.ids.tile_motor.is_running = fan_on
        self.ids.tile_motor.alarm_priority = int(data.get("ventilador_alarm", 0)) if not is_stale else 0
        self.ids.lbl_motor_metrics.text = (
            f"{fmt('ve.encoder', 'RPM', 0)} | {fmt('ve.torque_radial1', 'N·m', 1)}"
        )

        # Aquecedores e Umidificador
        for tid, rkey, akey in (
            ("tile_aq1", "aq1_running", "aq1_alarm"),
            ("tile_aq2", "aq2_running", "aq2_alarm"),
            ("tile_umi", "umi_running", "umi_alarm"),
        ):
            t = self.ids[tid]
            t.is_stale = is_stale
            t.is_running = bool(data.get(rkey, False))
            t.alarm_priority = int(data.get(akey, 0)) if not is_stale else 0

        # Válvulas XV-01/02 (Scroll) e XV-03/04 (Hermético)
        xv_scroll_open = bool(data.get("ve.xv_scroll", 0))
        xv_herm_open = bool(data.get("ve.xv_hermetico", 0))
        self.ids.valve_scroll.is_stale = is_stale
        self.ids.valve_scroll.is_open = xv_scroll_open
        self.ids.valve_herm.is_stale = is_stale
        self.ids.valve_herm.is_open = xv_herm_open

        # Compressores Scroll e Hermético (exibe estado apenas no selecionado em 1328.1)
        comp_on = bool(data.get("compressor_running", False))
        comp_type = int(data.get("ve.sel_tipo_compressor", self._selected_comp_type))
        scroll_sel = (comp_type == 0)
        herm_sel = (comp_type == 1)

        self.ids.tile_scroll.is_stale = is_stale
        self.ids.tile_scroll.is_selected = scroll_sel
        self.ids.tile_scroll.is_running = comp_on and scroll_sel
        self.ids.tile_scroll.alarm_priority = (1 if (not is_stale and scroll_sel and (data.get("ve.psl01") == 1 or data.get("ve.psh01") == 1)) else 0)
        self.ids.lbl_scroll_hz.text = fmt("ve.velocidade_scroll", "Hz", 0) if (not is_stale and scroll_sel) else ""

        self.ids.tile_herm.is_stale = is_stale
        self.ids.tile_herm.is_selected = herm_sel
        self.ids.tile_herm.is_running = comp_on and herm_sel
        self.ids.tile_herm.alarm_priority = (1 if (not is_stale and herm_sel and (data.get("ve.psl02") == 1 or data.get("ve.psh02") == 1)) else 0)

        # Condensador M-03
        m3_on = bool(data.get("condensador_running", False))
        self.ids.diagram.m3_running = m3_on and not is_stale
        self.ids.tile_m03.is_stale = is_stale
        self.ids.tile_m03.is_running = m3_on
        self.ids.tile_m03.alarm_priority = int(data.get("condensador_alarm", 0)) if not is_stale else 0

        # Atualiza popup aberto, se houver
        if self._active_popup:
            self._active_popup.update_data(data, is_stale=is_stale)