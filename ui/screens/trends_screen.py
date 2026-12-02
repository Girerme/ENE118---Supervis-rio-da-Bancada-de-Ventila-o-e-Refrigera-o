from collections import deque
from datetime import datetime
import random

from kivy.clock import Clock
from kivy.graphics import Color, Line, Rectangle
from kivy.metrics import dp
from kivy.properties import ListProperty
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivymd.uix.screen import MDScreen


# Metadados das variáveis principais para o gráfico
TREND_VARS = {
    "ve.temperatura (Temp. Saída Ar)": {
        "tag": "ve.temperatura",
        "title": "Temperatura na Saída de Ar",
        "unit": "°C",
        "ymin": 0.0,
        "ymax": 60.0,
        "norm_low": 18.0,
        "norm_high": 35.0,
        "alm_high": 45.0,
    },
    "ve.vazao (Vazão Saída Ar)": {
        "tag": "ve.vazao",
        "title": "Vazão na Saída de Ar",
        "unit": "m³/h",
        "ymin": 0.0,
        "ymax": 700.0,
        "norm_low": 0.0,
        "norm_high": 500.0,
        "alm_high": 650.0,
    },
    "ve.velocidade (Veloc. Saída Ar)": {
        "tag": "ve.velocidade",
        "title": "Velocidade na Saída de Ar",
        "unit": "m/s",
        "ymin": 0.0,
        "ymax": 22.0,
        "norm_low": 0.0,
        "norm_high": 15.0,
        "alm_high": 20.0,
    },
    "ve.pit02 (Pressão Tubo Vermelho)": {
        "tag": "ve.pit02",
        "title": "Pressão PIT-02 (Tubo Vermelho)",
        "unit": "psi",
        "ymin": 0.0,
        "ymax": 400.0,
        "norm_low": 120.0,
        "norm_high": 280.0,
        "alm_high": 340.0,
    },
    "ve.encoder (Rotação Motor)": {
        "tag": "ve.encoder",
        "title": "Rotação do Motor",
        "unit": "RPM",
        "ymin": 0.0,
        "ymax": 1800.0,
        "norm_low": 400.0,
        "norm_high": 1750.0,
        "alm_high": 1790.0,
    },
}


class TrendCanvas(Widget):
    """Gráfico de tendência em tempo real no padrão ISA-101."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.points_data = []  # lista de (timestamp_str, valor)
        self.meta = list(TREND_VARS.values())[0]
        self.bind(pos=self.redraw, size=self.redraw)

    def set_series(self, meta: dict, points: list):
        self.meta = meta
        self.points_data = points
        self.redraw()

    def _val_to_y(self, val: float, y0: float, h: float) -> float:
        ymin, ymax = self.meta["ymin"], self.meta["ymax"]
        ratio = max(0.0, min(1.0, (val - ymin) / max(ymax - ymin, 1e-6)))
        return y0 + ratio * h

    def redraw(self, *_args):
        self.canvas.clear()
        self.clear_widgets()
        if self.width <= 40 or self.height <= 40:
            return

        pad_l, pad_r, pad_b, pad_t = dp(55), dp(20), dp(32), dp(16)
        x0 = self.x + pad_l
        y0 = self.y + pad_b
        w = self.width - pad_l - pad_r
        h = self.height - pad_b - pad_t
        if w <= 0 or h <= 0:
            return

        y_nl = self._val_to_y(self.meta["norm_low"], y0, h)
        y_nh = self._val_to_y(self.meta["norm_high"], y0, h)
        y_ah = self._val_to_y(self.meta["alm_high"], y0, h)

        with self.canvas:
            # Fundo do gráfico
            Color(0.97, 0.97, 0.97, 1)
            Rectangle(pos=(x0, y0), size=(w, h))

            # Faixa desejável de operação (azul claro ISA-101)
            Color(0.78, 0.90, 0.94, 0.75)
            Rectangle(pos=(x0, y_nl), size=(w, max(0, y_nh - y_nl)))

            # Grade horizontal (4 divisões)
            Color(0.78, 0.78, 0.78, 1)
            for i in range(1, 4):
                gy = y0 + (h * i / 4.0)
                Line(points=[x0, gy, x0 + w, gy], width=1)

            # Linha limite de alarme alto (tracejada / destaque discreto)
            Color(0.85, 0.25, 0.15, 0.85)
            Line(points=[x0, y_ah, x0 + w, y_ah], width=1.2, dash_length=6, dash_offset=4)

            # Moldura dos eixos
            Color(0.25, 0.25, 0.25, 1)
            Line(rectangle=(x0, y0, w, h), width=1.2)

            # Curva de tendência (azul escuro ISA-101)
            if len(self.points_data) >= 2:
                coords = []
                n = len(self.points_data)
                for idx, (_, val) in enumerate(self.points_data):
                    px = x0 + (w * idx / max(n - 1, 1))
                    py = self._val_to_y(val, y0, h)
                    coords.extend([px, py])
                Color(0.08, 0.18, 0.55, 1)
                Line(points=coords, width=2.0)

        # Rótulos do eixo Y (mín, meio, máx)
        ymin, ymax = self.meta["ymin"], self.meta["ymax"]
        for frac in (0.0, 0.5, 1.0):
            val = ymin + (ymax - ymin) * frac
            lbl = Label(
                text=f"{val:.0f}",
                font_size="11sp",
                color=(0.2, 0.2, 0.2, 1),
                size_hint=(None, None),
                size=(dp(48), dp(18)),
                pos=(self.x + dp(2), y0 + h * frac - dp(9)),
                halign="right",
                valign="middle",
            )
            lbl.bind(size=lbl.setter("text_size"))
            self.add_widget(lbl)

        # Rótulos do eixo X (tempo inicial e tempo atual)
        if self.points_data:
            t_start = self.points_data[0][0]
            t_end = self.points_data[-1][0]
            self.add_widget(
                Label(
                    text=t_start,
                    font_size="11sp",
                    color=(0.2, 0.2, 0.2, 1),
                    size_hint=(None, None),
                    size=(dp(70), dp(20)),
                    pos=(x0, self.y + dp(6)),
                )
            )
            self.add_widget(
                Label(
                    text=t_end,
                    font_size="11sp",
                    color=(0.2, 0.2, 0.2, 1),
                    size_hint=(None, None),
                    size=(dp(70), dp(20)),
                    pos=(x0 + w - dp(70), self.y + dp(6)),
                )
            )


class TrendsScreen(MDScreen):
    """Tela 3: Tendências em tempo real com buffer circular por variável."""

    available_vars = ListProperty(list(TREND_VARS.keys()))

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.selected_key = self.available_vars[0]
        self.buffers = {meta["tag"]: deque(maxlen=60) for meta in TREND_VARS.values()}
        self._canvas = TrendCanvas()
        self._mock_event = None

    def on_kv_post(self, _base_widget):
        self.ids.plot_container.add_widget(self._canvas)
        self._refresh_plot()

    def on_select_variable(self, key: str):
        if key in TREND_VARS:
            self.selected_key = key
            self._refresh_plot()

    def push_sample(self, data: dict):
        """Chamado pelo DataManager a cada ciclo de leitura."""
        now_str = datetime.now().strftime("%H:%M:%S")
        for meta in TREND_VARS.values():
            tag = meta["tag"]
            if tag in data:
                self.buffers[tag].append((now_str, float(data[tag])))
        self._refresh_plot()

    def clear_plot(self):
        tag = TREND_VARS[self.selected_key]["tag"]
        self.buffers[tag].clear()
        self._refresh_plot()

    def _refresh_plot(self):
        meta = TREND_VARS[self.selected_key]
        pts = list(self.buffers[meta["tag"]])
        self.ids.lbl_trend_title.text = f"{meta['title']} ({meta['unit']})"
        if pts:
            self.ids.lbl_trend_current.text = f"Atual: {pts[-1][1]:.1f} {meta['unit']}"
        else:
            self.ids.lbl_trend_current.text = "Atual: --"
        self._canvas.set_series(meta, pts)

    # ==================== MOCK PARA TESTE VISUAL ====================
    def toggle_mock_stream(self):
        if self._mock_event:
            self._mock_event.cancel()
            self._mock_event = None
            self.ids.btn_mock_trend.text = "Iniciar Simulação"
        else:
            self._mock_event = Clock.schedule_interval(self._emit_mock, 0.5)
            self.ids.btn_mock_trend.text = "Parar Simulação"

    def _emit_mock(self, _dt):
        self.push_sample(
            {
                "ve.temperatura": random.uniform(22.0, 38.0),
                "ve.vazao": random.uniform(250.0, 520.0),
                "ve.velocidade": random.uniform(6.0, 14.0),
                "ve.pit02": random.uniform(180.0, 260.0),
                "ve.encoder": random.uniform(1100.0, 1500.0),
            }
        )