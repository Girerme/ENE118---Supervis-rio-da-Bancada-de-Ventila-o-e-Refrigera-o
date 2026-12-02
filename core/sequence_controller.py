import threading
import time
from typing import Callable, Dict, Optional, Tuple

from core.data_manager import DataManager
class SequenceController:
    def __init__(
        self,
        data_manager: DataManager,
        on_log: Optional[Callable[[str], None]] = None,
    ):
        self.dm = data_manager
        self.on_log = on_log

        self._lock = threading.Lock()
        self._busy: bool = False
        self._cancel_event = threading.Event()
        self._last_message: str = "Aguardando comando."

    @property
    def is_busy(self) -> bool:
        with self._lock:
            return self._busy

    @property
    def last_message(self) -> str:
        with self._lock:
            return self._last_message

    def _log(self, msg: str) -> None:
        with self._lock:
            self._last_message = msg
        if self.on_log:
            self.on_log(msg)

    def _get_val(self, snapshot: Dict, tag: str, default=None):
        entry = snapshot.get(tag)
        return entry["value"] if entry is not None else default
    # Intertravamentos / Permissivas individuais
    def check_permissive(self, action: str) -> Tuple[bool, str]:
        """
        Verifica se uma ação individual pode ser executada com segurança.
        Ações suportadas: 'compressor', 'aquecedor', 'umidificador', 'ventilador'.
        """
        status = self.dm.get_status()
        if not status["connected"] or status["stale"]:
            return False, "Bloqueado: supervisório offline ou com dados desatualizados."

        snap = self.dm.get_snapshot()
        baixa_vazao = self._get_val(snap, "ve.baixa_vazao", 0) == 1
        motor_rodando = self._get_val(snap, "ve.habilita", 0) == 1

        if action == "ventilador":
            return True, "Permissiva OK para ventilador."

        if action == "aquecedor":
            if not motor_rodando:
                return False, "Bloqueado: ligue o ventilador antes dos aquecedores."
            if baixa_vazao:
                return False, "Bloqueado: alarme de baixa vazão de ar (ve.baixa_vazao) ativo."
            return True, "Permissiva OK para aquecedores."

        if action == "umidificador":
            if not motor_rodando:
                return False, "Bloqueado: ligue o ventilador antes do umidificador."
            if baixa_vazao:
                return False, "Bloqueado: alarme de baixa vazão de ar ativo."
            if self._get_val(snap, "ve.nb_umidificador", 0) == 1:
                return False, "Bloqueado: nível baixo de água no umidificador (ve.nb_umidificador)."
            return True, "Permissiva OK para umidificador."

        if action == "compressor":
            if not motor_rodando:
                return False, "Bloqueado: ligue o ventilador antes do compressor."
            if baixa_vazao:
                return False, "Bloqueado: alarme de baixa vazão de ar ativo."
            alarmes_pressao = ("ve.psl01", "ve.psl02", "ve.psh01", "ve.psh02")
            for tag in alarmes_pressao:
                if self._get_val(snap, tag, 0) == 1:
                    return False, f"Bloqueado: alarme de pressão ativo ({tag})."
            return True, "Permissiva OK para compressor."

        return True, "Permissiva OK."

    def safe_write(self, tag_name: str, value, permissive_group: Optional[str] = None) -> Tuple[bool, str]:
        """Escreve uma tag validando conexão e permissiva (quando aplicável)."""
        if permissive_group:
            ok, reason = self.check_permissive(permissive_group)
            if not ok:
                self._log(reason)
                return False, reason

        sent = self.dm.write_tag(tag_name, value)
        msg = f"Comando enviado: {tag_name} = {value}" if sent else f"Falha ao enviar {tag_name}."
        self._log(msg)
        return sent, msg
    # Sequências Coordenadas (Partida Segura / Parada Segura)
    def start_safe_startup(
        self,
        driver: int = 2,
        freq_hz: float = 35.0,
        fv01_pct: float = 100.0,
    ) -> Tuple[bool, str]:
        """
        Partida Segura em thread:
        1. Seleciona modo manual na pá FV-01 e abre para fv01_pct (%).
        2. Seleciona driver (1=Soft, 2=Inversor, 3=Direta).
        3. Se Inversor, ajusta frequência inicial e liga o motor.
        """
        if not self.dm.is_connected():
            return False, "Supervisório desconectado."
        if self.is_busy:
            return False, "Já existe uma sequência em andamento."

        self._cancel_event.clear()
        thread = threading.Thread(
            target=self._run_safe_startup,
            args=(driver, freq_hz, fv01_pct),
            daemon=True,
        )
        thread.start()
        return True, "Partida Segura iniciada."

    def _run_safe_startup(self, driver: int, freq_hz: float, fv01_pct: float) -> None:
        with self._lock:
            self._busy = True
        try:
            self._log("Partida Segura [1/4]: abrindo pá FV-01 em modo manual...")
            self.dm.write_tag("ve.sel_pid", 1)  # 1 = Manual
            self.dm.write_tag("ve.mv_escreve", fv01_pct)
            if self._cancel_event.wait(0.8):
                self._log("Partida Segura cancelada.")
                return

            self._log(f"Partida Segura [2/4]: selecionando partida (driver={driver})...")
            self.dm.write_tag("ve.sel_driver", driver)
            if self._cancel_event.wait(0.8):
                self._log("Partida Segura cancelada.")
                return

            if driver == 2:  # Inversor ATV31
                self._log(f"Partida Segura [3/4]: ajustando inversor para {freq_hz} Hz...")
                self.dm.write_tag("ve.atv31_velocidade", freq_hz)
                self._cancel_event.wait(0.5)
                self._log("Partida Segura [4/4]: ligando inversor (ve.atv31 = 1)...")
                self.dm.write_tag("ve.atv31", 1)
            elif driver == 1:  # Soft-start ATS48
                self._log("Partida Segura [3/4]: ligando soft-start (ve.ats48 = 1)...")
                self.dm.write_tag("ve.ats48", 1)
            elif driver == 3:  # Partida Direta TeSys
                self._log("Partida Segura [3/4]: ligando partida direta (ve.tesys = 1)...")
                self.dm.write_tag("ve.tesys", 1)

            self._log("Partida Segura concluída. Aguarde estabilização da vazão para cargas térmicas.")
        finally:
            with self._lock:
                self._busy = False

    def start_safe_shutdown(self) -> Tuple[bool, str]:
        """
        Parada Segura em thread:
        1. Desliga cargas térmicas e umidificador (aquecedores, compressor, umidificador).
        2. Aguarda breve resfriamento/alívio.
        3. Desliga o ventilador (inversor, soft-start e partida direta) e zera velocidade.
        """
        if not self.dm.is_connected():
            return False, "Supervisório desconectado."
        if self.is_busy:
            return False, "Já existe uma sequência em andamento."

        self._cancel_event.clear()
        thread = threading.Thread(target=self._run_safe_shutdown, daemon=True)
        thread.start()
        return True, "Parada Segura iniciada."

    def _run_safe_shutdown(self) -> None:
        with self._lock:
            self._busy = True
        try:
            self._log("Parada Segura [1/3]: desligando aquecedores, umidificador e compressor...")
            self.dm.write_tag("ve.liga_aq1", 0)
            self.dm.write_tag("ve.desliga_aq1", 1)
            self.dm.write_tag("ve.liga_aq2", 0)
            self.dm.write_tag("ve.desliga_aq2", 1)
            self.dm.write_tag("ve.liga_umi", 0)
            self.dm.write_tag("ve.desliga_umi", 1)
            self.dm.write_tag("ve.liga_compressor", 0)
            self.dm.write_tag("ve.desliga_compressor", 1)

            self._log("Parada Segura [2/3]: aguardando alívio térmico com ventilação...")
            if self._cancel_event.wait(2.0):
                self._log("Parada Segura cancelada.")
                return

            self._log("Parada Segura [3/3]: desligando acionamentos do ventilador...")
            self.dm.write_tag("ve.atv31", 0)
            self.dm.write_tag("ve.atv31_velocidade", 0.0)
            self.dm.write_tag("ve.ats48", 0)
            self.dm.write_tag("ve.tesys", 0)

            self._log("Parada Segura concluída.")
        finally:
            with self._lock:
                self._busy = False

    def cancel(self) -> None:
        self._cancel_event.set()


if __name__ == "__main__":
    dm = DataManager()
    dm.start()
    ctrl = SequenceController(dm, on_log=lambda m: print("[SEQ]", m))
    try:
        time.sleep(2.0)
        print("Teste permissiva aquecedor (motor parado):", ctrl.check_permissive("aquecedor"))
        ctrl.start_safe_startup(driver=2, freq_hz=40.0, fv01_pct=80.0)
        time.sleep(3.5)
        ctrl.start_safe_shutdown()
        time.sleep(3.5)
    finally:
        dm.stop()