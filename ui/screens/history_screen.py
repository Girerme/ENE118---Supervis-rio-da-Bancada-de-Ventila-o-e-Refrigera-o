from datetime import datetime, timedelta
import random

from kivy.properties import ListProperty
from kivymd.uix.screen import MDScreen

from database.repository import HistoryRepository
from ui.screens.trends_screen import TREND_VARS, TrendCanvas

DATE_FMT = "%d/%m/%Y %H:%M"

# Índice auxiliar por nome da tag (ex.: "ve.temperatura" -> metadados)
META_BY_TAG = {meta["tag"]: meta for meta in TREND_VARS.values()}


class HistoryScreen(MDScreen):
    """Tela 4: Consulta e visualização do histórico salvo via ORM (SQLite)."""

    available_tags = ListProperty(list(META_BY_TAG.keys()))

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.repo = HistoryRepository()
        self._canvas = TrendCanvas()

    def on_kv_post(self, _base_widget):
        self.ids.history_plot_container.add_widget(self._canvas)
        self.apply_preset_minutes(60)
        self.refresh_tag_list()

    def refresh_tag_list(self):
        """Atualiza o spinner com as tags já presentes no banco + tags padrão."""
        db_tags = self.repo.list_tags()
        merged = list(dict.fromkeys(list(META_BY_TAG.keys()) + db_tags))
        self.available_tags = merged
        if self.ids.hist_var_spinner.text not in merged and merged:
            self.ids.hist_var_spinner.text = merged[0]

    def apply_preset_minutes(self, minutes: int):
        now = datetime.now()
        start = now - timedelta(minutes=minutes)
        self.ids.inp_start.text = start.strftime(DATE_FMT)
        self.ids.inp_end.text = now.strftime(DATE_FMT)

    def _parse_dt(self, text: str) -> datetime | None:
        text = text.strip()
        if not text:
            return None
        return datetime.strptime(text, DATE_FMT)

    def run_query(self):
        tag = self.ids.hist_var_spinner.text.strip()
        try:
            start_dt = self._parse_dt(self.ids.inp_start.text)
            end_dt = self._parse_dt(self.ids.inp_end.text)
        except ValueError:
            self.ids.lbl_hist_status.text = "Formato de data inválido. Use DD/MM/AAAA HH:MM."
            return

        rows = self.repo.query(tag=tag, start_dt=start_dt, end_dt=end_dt, limit=1000)
        if not rows:
            self.ids.lbl_hist_status.text = f"Nenhum registro encontrado para '{tag}' no intervalo."
            self.ids.lbl_hist_stats.text = "Registros: 0 | Mín: -- | Média: -- | Máx: --"
            meta = META_BY_TAG.get(tag, self._fallback_meta(tag, "", [0.0, 100.0]))
            self._canvas.set_series(meta, [])
            return

        values = [r.value for r in rows]
        unit = rows[0].unit or META_BY_TAG.get(tag, {}).get("unit", "")
        vmin, vmax, vavg = min(values), max(values), sum(values) / len(values)

        self.ids.lbl_hist_status.text = f"Variável: {tag} ({unit}) — consulta concluída."
        self.ids.lbl_hist_stats.text = (
            f"Registros: {len(rows)} | Mín: {vmin:.1f} {unit} | "
            f"Média: {vavg:.1f} {unit} | Máx: {vmax:.1f} {unit}"
        )

        meta = META_BY_TAG.get(tag, self._fallback_meta(tag, unit, values))
        pts = [(r.timestamp.strftime("%H:%M:%S"), r.value) for r in rows]
        self._canvas.set_series(meta, pts)

    def _fallback_meta(self, tag: str, unit: str, values: list[float]) -> dict:
        lo, hi = min(values), max(values)
        span = max(hi - lo, 1.0)
        return {
            "tag": tag,
            "title": tag,
            "unit": unit,
            "ymin": lo - span * 0.15,
            "ymax": hi + span * 0.15,
            "norm_low": lo,
            "norm_high": hi,
            "alm_high": hi + span * 0.1,
        }

    # ==================== MOCK PARA TESTE DO ORM ====================
    def seed_mock_history(self):
        """Insere 30 amostras sintéticas nos últimos 15 minutos para testar o histórico."""
        now = datetime.now()
        for i in range(30):
            ts = now - timedelta(seconds=(30 - i) * 30)
            self.repo.save_batch(
                [
                    {"tag": "ve.temperatura", "value": 24.0 + random.uniform(-2.0, 6.0), "unit": "°C"},
                    {"tag": "ve.vazao", "value": 350.0 + random.uniform(-40.0, 80.0), "unit": "m³/h"},
                    {"tag": "ve.velocidade", "value": 9.0 + random.uniform(-1.5, 2.5), "unit": "m/s"},
                    {"tag": "ve.pit02", "value": 210.0 + random.uniform(-20.0, 35.0), "unit": "psi"},
                    {"tag": "ve.encoder", "value": 1350.0 + random.uniform(-80.0, 100.0), "unit": "RPM"},
                ],
                timestamp=ts,
            )
        self.refresh_tag_list()
        self.apply_preset_minutes(15)
        self.run_query()