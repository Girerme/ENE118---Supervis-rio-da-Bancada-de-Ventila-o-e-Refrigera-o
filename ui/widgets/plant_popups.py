from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput


def _styled_label(text: str, bold: bool = False, font_size: str = "12sp", halign: str = "left", color=(0.12, 0.12, 0.12, 1)):
    lbl = Label(
        text=text,
        bold=bold,
        font_size=font_size,
        color=color,
        halign=halign,
        valign="middle",
    )
    lbl.bind(size=lbl.setter("text_size"))
    return lbl


class _BasePlantPopup(Popup):
    """Base neutra ISA-101 para popups de atuação e medição da planta."""

    def __init__(self, on_write, **kwargs):
        super().__init__(**kwargs)
        self._on_write = on_write
        self.auto_dismiss = True

        self.root_box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        with self.root_box.canvas.before:
            Color(0.84, 0.84, 0.84, 1)
            self._bg = Rectangle(pos=self.root_box.pos, size=self.root_box.size)
        self.root_box.bind(pos=self._sync_bg, size=self._sync_bg)
        self.content = self.root_box

        self.lbl_feedback = _styled_label(
            "Pronto para enviar comandos.", bold=True, font_size="11sp", color=(0.08, 0.18, 0.45, 1)
        )
        self.lbl_feedback.size_hint_y = None
        self.lbl_feedback.height = dp(22)

    def _sync_bg(self, *_args):
        self._bg.pos = self.root_box.pos
        self._bg.size = self.root_box.size

    def _write(self, tag: str, value) -> bool:
        if not self._on_write:
            self.lbl_feedback.text = "Callback de escrita não configurado."
            return False
        res = self._on_write(tag, value)
        if isinstance(res, tuple):
            ok, msg = res
            self.lbl_feedback.text = msg
            return ok
        self.lbl_feedback.text = f"Enviado: {tag} = {value}"
        return True

    def update_data(self, data: dict, is_stale: bool = False):
        pass


class MotorControlPopup(_BasePlantPopup):
    """Popup completo do Motor/Ventilador (M-02): Comando + Medidor elétrico/térmico."""

    DRIVER_MAP = {"Soft-start": 1, "Inversor": 2, "Direta": 3}
    DRIVER_CMD = {"Soft-start": "ve.ats48", "Inversor": "ve.atv31", "Direta": "ve.tesys"}
    COMUT_MAP = {"Encoder": 0, "Torque Radial": 1, "Torque Axial": 2}

    def __init__(self, on_write, initial_driver: str = "Inversor", **kwargs):
        super().__init__(
            on_write=on_write,
            title="Motor / Ventilador (M-02) — Comando e Medidor",
            size_hint=(None, None),
            size=(dp(700), dp(540)),
            **kwargs,
        )

        # ---- Bloco 1: Seleções ----
        sel_grid = GridLayout(cols=4, spacing=dp(6), size_hint_y=None, height=dp(64))
        sel_grid.add_widget(_styled_label("Ventilador:", bold=True))
        self.sp_fan = Spinner(text="Radial", values=("Radial", "Axial"))
        self.sp_fan.bind(text=lambda _s, t: self._write("ve.sel_tipo_ventilador", 1 if t == "Axial" else 0))
        sel_grid.add_widget(self.sp_fan)

        sel_grid.add_widget(_styled_label("Partida:", bold=True))
        self.sp_driver = Spinner(text=initial_driver, values=("Soft-start", "Inversor", "Direta"))
        self.sp_driver.bind(text=lambda _s, t: self._write("ve.sel_driver", self.DRIVER_MAP[t]))
        sel_grid.add_widget(self.sp_driver)

        sel_grid.add_widget(_styled_label("Motor:", bold=True))
        self.sp_rend = Spinner(text="Alto Rend. (Verde)", values=("Alto Rend. (Verde)", "Convencional (Azul)"))
        self.sp_rend.bind(text=lambda _s, t: self._write("ve.sel_rendimento", 0 if "Alto" in t else 1))
        sel_grid.add_widget(self.sp_rend)

        sel_grid.add_widget(_styled_label("Comutação:", bold=True))
        self.sp_comut = Spinner(text="Encoder", values=("Encoder", "Torque Radial", "Torque Axial"))
        self.sp_comut.bind(text=lambda _s, t: self._write("ve.comutacao", self.COMUT_MAP[t]))
        sel_grid.add_widget(self.sp_comut)
        self.root_box.add_widget(sel_grid)

        # ---- Bloco 2: Frequência e Rampas ----
        param_row = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(62))
        self.inp_freq = TextInput(text="30.0", multiline=False, input_filter="float")
        self.inp_acc = TextInput(text="10.0", multiline=False, input_filter="float")
        self.inp_dcc = TextInput(text="10.0", multiline=False, input_filter="float")
        for label_txt, inp in (
            ("Freq. Inversor (0-60 Hz)", self.inp_freq),
            ("Rampa Acel. (10-60 s)", self.inp_acc),
            ("Rampa Desac. (10-60 s)", self.inp_dcc),
        ):
            col = BoxLayout(orientation="vertical", spacing=dp(2))
            col.add_widget(_styled_label(label_txt, font_size="11sp", bold=True))
            col.add_widget(inp)
            param_row.add_widget(col)

        btn_apply = Button(text="Aplicar\nAjustes", bold=True, size_hint_x=0.65)
        btn_apply.bind(on_release=lambda _b: self._apply_params())
        param_row.add_widget(btn_apply)
        self.root_box.add_widget(param_row)

        # ---- Bloco 3: Botões de Acionamento ----
        cmd_row = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(38))
        for label_txt, action_val in (("Ligar Motor", 1), ("Desligar Motor", 0), ("Reset Falha", 2)):
            btn = Button(text=label_txt, bold=True)
            btn.bind(on_release=lambda _b, a=action_val: self._cmd_driver(a))
            cmd_row.add_widget(btn)
        self.root_box.add_widget(cmd_row)

        # ---- Bloco 4: Medidor Elétrico e Térmico ----
        hdr = _styled_label("MEDIDOR DO MOTOR (LEITURAS EM TEMPO REAL)", bold=True, font_size="12sp")
        hdr.size_hint_y = None
        hdr.height = dp(22)
        self.root_box.add_widget(hdr)

        meter_grid = GridLayout(cols=2, spacing=dp(4))
        self._meter_labels = {}
        fields = [
            ("estado", "Estado: --"),
            ("rotacao", "Rotação / Torque: --"),
            ("tensoes", "Tensões (RS/ST/TR): --"),
            ("correntes", "Correntes (R/S/T/Méd): --"),
            ("potencia", "Potência / FP / Rede: --"),
            ("temps", "Temps (R/S/T/Carc): --"),
        ]
        for key, default_txt in fields:
            lbl = _styled_label(default_txt, font_size="11sp", color=(0.08, 0.18, 0.45, 1))
            self._meter_labels[key] = lbl
            meter_grid.add_widget(lbl)
        self.root_box.add_widget(meter_grid)

        # ---- Rodapé ----
        self.root_box.add_widget(self.lbl_feedback)
        btn_close = Button(text="Fechar", size_hint_y=None, height=dp(34))
        btn_close.bind(on_release=lambda _b: self.dismiss())
        self.root_box.add_widget(btn_close)

    def _cmd_driver(self, action: int):
        tag = self.DRIVER_CMD.get(self.sp_driver.text, "ve.atv31")
        self._write(tag, action)

    def _apply_params(self):
        try:
            freq = max(0.0, min(60.0, float(self.inp_freq.text)))
            acc = max(10.0, min(60.0, float(self.inp_acc.text)))
            dcc = max(10.0, min(60.0, float(self.inp_dcc.text)))
        except ValueError:
            self.lbl_feedback.text = "Informe valores numéricos válidos."
            return

        if self.sp_driver.text == "Soft-start":
            self._write("ve.ats48_acc", acc)
            self._write("ve.ats48_dcc", dcc)
        else:
            self._write("ve.atv31_velocidade", freq)
            self._write("ve.atv31_acc", acc)
            self._write("ve.atv31_dcc", dcc)

    def update_data(self, data: dict, is_stale: bool = False):
        if is_stale:
            for lbl in self._meter_labels.values():
                lbl.text = lbl.text.split(":")[0] + ": ---"
            return

        def g(tag, fmt="{:.1f}"):
            v = data.get(tag)
            return fmt.format(v) if isinstance(v, (int, float)) else "--"

        run_txt = "LIGADO" if data.get("ventilador_running") else "PARADO"
        self._meter_labels["estado"].text = f"Estado: {run_txt} | Baixa Vazão: {'SIM' if data.get('ve.baixa_vazao') else 'NÃO'}"
        self._meter_labels["rotacao"].text = (
            f"Rotação: {g('ve.encoder', '{:.0f}')} RPM | "
            f"Ax: {g('ve.torque_axial1')} | Rad: {g('ve.torque_radial1')} N·m"
        )
        self._meter_labels["tensoes"].text = (
            f"Tensões: {g('ve.tensao_rs')} / {g('ve.tensao_st')} / {g('ve.tensao_tr')} V"
        )
        self._meter_labels["correntes"].text = (
            f"Correntes: {g('ve.corrente_r')} / {g('ve.corrente_s')} / {g('ve.corrente_t')} A "
            f"(Méd {g('ve.corrente_media')})"
        )
        self._meter_labels["potencia"].text = (
            f"Potência: {g('ve.ativa_total', '{:.0f}')} W | FP: {g('ve.fp_total', '{:.2f}')} | "
            f"Rede: {g('ve.frequencia')} Hz"
        )
        self._meter_labels["temps"].text = (
            f"Temps: R={g('ve.temp_r')} S={g('ve.temp_s')} T={g('ve.temp_t')} Carc={g('ve.temp_carc')} °C"
        )


class PidControlPopup(_BasePlantPopup):
    """Popup de controle da Pá FV-01 e malha PID de vazão."""

    def __init__(self, on_write, **kwargs):
        super().__init__(
            on_write=on_write,
            title="Controle de Fluxo (FV-01) e Malha PID",
            size_hint=(None, None),
            size=(dp(560), dp(420)),
            **kwargs,
        )

        self.lbl_live = _styled_label("Leitura: MV = -- % | Vazão = -- m³/h | Modo = --", bold=True, color=(0.08, 0.18, 0.45, 1))
        self.lbl_live.size_hint_y = None
        self.lbl_live.height = dp(24)
        self.root_box.add_widget(self.lbl_live)

        # Modo e Atuador PID
        top_grid = GridLayout(cols=4, spacing=dp(6), size_hint_y=None, height=dp(36))
        top_grid.add_widget(_styled_label("Modo PID:", bold=True))
        self.sp_mode = Spinner(text="Manual", values=("Manual", "Automático"))
        self.sp_mode.bind(text=lambda _s, t: self._write("ve.sel_pid", 0 if t == "Automático" else 1))
        top_grid.add_widget(self.sp_mode)

        top_grid.add_widget(_styled_label("Atuador PID:", bold=True))
        self.sp_act = Spinner(text="Válvula FV-01", values=("Válvula FV-01", "Inversor"))
        self.sp_act.bind(text=lambda _s, t: self._write("ve.valv_inversor__pid", 0 if "Válvula" in t else 1))
        top_grid.add_widget(self.sp_act)
        self.root_box.add_widget(top_grid)

        # Abertura manual FV-01
        mv_row = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(36))
        mv_row.add_widget(_styled_label("Abertura Manual FV-01 (0-100%):", bold=True))
        self.inp_mv = TextInput(text="50.0", multiline=False, input_filter="float", size_hint_x=0.35)
        mv_row.add_widget(self.inp_mv)
        btn_mv = Button(text="Aplicar MV", bold=True, size_hint_x=0.35)
        btn_mv.bind(on_release=lambda _b: self._apply_mv())
        mv_row.add_widget(btn_mv)
        self.root_box.add_widget(mv_row)

        # Parâmetros PID (SP, P, I, D)
        pid_grid = GridLayout(cols=4, spacing=dp(6), size_hint_y=None, height=dp(62))
        self.inp_sp = TextInput(text="250.0", multiline=False, input_filter="float")
        self.inp_p = TextInput(text="1.0", multiline=False, input_filter="float")
        self.inp_i = TextInput(text="0.5", multiline=False, input_filter="float")
        self.inp_d = TextInput(text="0.0", multiline=False, input_filter="float")
        for lbl_t, inp in (("SP Vazão (m³/h)", self.inp_sp), ("Ganho P", self.inp_p), ("Ganho I", self.inp_i), ("Ganho D", self.inp_d)):
            col = BoxLayout(orientation="vertical", spacing=dp(2))
            col.add_widget(_styled_label(lbl_t, font_size="11sp", bold=True))
            col.add_widget(inp)
            pid_grid.add_widget(col)
        self.root_box.add_widget(pid_grid)

        btn_pid = Button(text="Aplicar Parâmetros PID (SP / P / I / D)", bold=True, size_hint_y=None, height=dp(36))
        btn_pid.bind(on_release=lambda _b: self._apply_pid())
        self.root_box.add_widget(btn_pid)

        self.root_box.add_widget(self.lbl_feedback)
        btn_close = Button(text="Fechar", size_hint_y=None, height=dp(34))
        btn_close.bind(on_release=lambda _b: self.dismiss())
        self.root_box.add_widget(btn_close)

    def _apply_mv(self):
        try:
            mv = max(0.0, min(100.0, float(self.inp_mv.text)))
        except ValueError:
            self.lbl_feedback.text = "Valor inválido para MV."
            return
        self._write("ve.mv_escreve", mv)

    def _apply_pid(self):
        try:
            sp = float(self.inp_sp.text)
            p = float(self.inp_p.text)
            i = float(self.inp_i.text)
            d = float(self.inp_d.text)
        except ValueError:
            self.lbl_feedback.text = "Valores inválidos para PID."
            return
        self._write("ve.sp_pid", sp)
        self._write("ve.p", p)
        self._write("ve.i", i)
        self._write("ve.d", d)

    def update_data(self, data: dict, is_stale: bool = False):
        if is_stale:
            self.lbl_live.text = "Leitura: DESATUALIZADA"
            return
        mv = data.get("ve.mv_le")
        vaz = data.get("ve.vazao")
        st = data.get("ve.status_pid")
        modo = "Auto" if st == 0 else ("Manual" if st == 1 else "--")
        mv_s = f"{mv:.1f}%" if isinstance(mv, (int, float)) else "--"
        vaz_s = f"{vaz:.1f} m³/h" if isinstance(vaz, (int, float)) else "--"
        self.lbl_live.text = f"Leitura: MV = {mv_s} | Vazão = {vaz_s} | Modo CLP = {modo}"


class CompressorControlPopup(_BasePlantPopup):
    """Popup de configuração e medições dos Compressores (Scroll / Hermético)."""

    def __init__(self, on_write, initial_type: int = 0, **kwargs):
        super().__init__(
            on_write=on_write,
            title="Refrigeração — Configuração dos Compressores",
            size_hint=(None, None),
            size=(dp(560), dp(430)),
            **kwargs,
        )

        # Seleção do compressor e modo Scroll
        top_grid = GridLayout(cols=4, spacing=dp(6), size_hint_y=None, height=dp(36))
        top_grid.add_widget(_styled_label("Compressor:", bold=True))
        self.sp_comp = Spinner(text="Scroll" if initial_type == 0 else "Hermético", values=("Scroll", "Hermético"))
        self.sp_comp.bind(text=lambda _s, t: self._write("ve.sel_tipo_compressor", 0 if t == "Scroll" else 1))
        top_grid.add_widget(self.sp_comp)

        top_grid.add_widget(_styled_label("Modo Scroll:", bold=True))
        self.sp_scroll_mode = Spinner(text="Manual", values=("Automático", "Manual"))
        self.sp_scroll_mode.bind(text=lambda _s, t: self._write("ve.man_auto_scroll", 0 if t == "Automático" else 1))
        top_grid.add_widget(self.sp_scroll_mode)
        self.root_box.add_widget(top_grid)

        # Velocidade Scroll e Setpoint Termostato
        set_grid = GridLayout(cols=3, spacing=dp(8), size_hint_y=None, height=dp(78))
        set_grid.add_widget(_styled_label("Veloc. Scroll (0-60 Hz):", bold=True))
        self.inp_scroll = TextInput(text="40", multiline=False, input_filter="int")
        set_grid.add_widget(self.inp_scroll)
        btn_hz = Button(text="Aplicar Hz", bold=True)
        btn_hz.bind(on_release=lambda _b: self._set_scroll())
        set_grid.add_widget(btn_hz)

        set_grid.add_widget(_styled_label("Setpoint Termostato (18-30 °C):", bold=True))
        self.inp_termo = TextInput(text="22", multiline=False, input_filter="int")
        set_grid.add_widget(self.inp_termo)
        btn_termo = Button(text="Aplicar °C", bold=True)
        btn_termo.bind(on_release=lambda _b: self._set_termo())
        set_grid.add_widget(btn_termo)
        self.root_box.add_widget(set_grid)

        # Comandos diretos
        cmd_row = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(38))
        btn_on = Button(text="Ligar Compressor Selecionado", bold=True)
        btn_on.bind(on_release=lambda _b: self._cmd_comp(True))
        btn_off = Button(text="Desligar Compressor", bold=True)
        btn_off.bind(on_release=lambda _b: self._cmd_comp(False))
        cmd_row.add_widget(btn_on)
        cmd_row.add_widget(btn_off)
        self.root_box.add_widget(cmd_row)

        # Leituras e alarmes
        self.lbl_elec = _styled_label("Elétrica: Corrente = -- A | Potência = -- W", font_size="12sp", color=(0.08, 0.18, 0.45, 1))
        self.lbl_elec.size_hint_y = None
        self.lbl_elec.height = dp(24)
        self.root_box.add_widget(self.lbl_elec)

        self.lbl_alarms = _styled_label("Alarmes: PSL01=-- | PSH01=-- | PSL02=-- | PSH02=-- | Termo=--", font_size="11sp", bold=True)
        self.lbl_alarms.size_hint_y = None
        self.lbl_alarms.height = dp(24)
        self.root_box.add_widget(self.lbl_alarms)

        self.root_box.add_widget(self.lbl_feedback)
        btn_close = Button(text="Fechar", size_hint_y=None, height=dp(34))
        btn_close.bind(on_release=lambda _b: self.dismiss())
        self.root_box.add_widget(btn_close)

    def _set_scroll(self):
        try:
            hz = max(0, min(60, int(self.inp_scroll.text)))
        except ValueError:
            self.lbl_feedback.text = "Valor inválido."
            return
        self._write("ve.velocidade_scroll", hz)

    def _set_termo(self):
        try:
            sp = max(18, min(30, int(self.inp_termo.text)))
        except ValueError:
            self.lbl_feedback.text = "Valor inválido."
            return
        self._write("ve.sp_termo", sp)

    def _cmd_comp(self, turn_on: bool):
        self._write("ve.sel_tipo_compressor", 0 if self.sp_comp.text == "Scroll" else 1)
        if turn_on:
            self._write("ve.desliga_compressor", 0)
            self._write("ve.liga_compressor", 1)
        else:
            self._write("ve.liga_compressor", 0)
            self._write("ve.desliga_compressor", 1)

    def update_data(self, data: dict, is_stale: bool = False):
        if is_stale:
            self.lbl_elec.text = "Elétrica: DESATUALIZADA"
            return
        curr = data.get("ve.corrente_media_co")
        pwr = data.get("ve.ativa_total_co")
        c_s = f"{curr:.2f} A" if isinstance(curr, (int, float)) else "--"
        p_s = f"{pwr:.0f} W" if isinstance(pwr, (int, float)) else "--"
        self.lbl_elec.text = f"Elétrica Comp.: Corrente = {c_s} | Potência = {p_s}"

        def flag(tag):
            return "ATIVO" if data.get(tag) == 1 else "OK"

        self.lbl_alarms.text = (
            f"Alarmes: PSL01={flag('ve.psl01')} | PSH01={flag('ve.psh01')} | "
            f"PSL02={flag('ve.psl02')} | PSH02={flag('ve.psh02')} | Termo={flag('ve.alarme_termo')}"
        )