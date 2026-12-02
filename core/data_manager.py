import threading
import time
from typing import Any, Dict, Optional

from config.settings import CONNECTION_PROFILES, DEFAULT_PROFILE, STALE_DATA_THRESHOLD
from core.modbus_client import ModbusClientService


class DataManager:
    def __init__(self):
        self._lock = threading.Lock()
        self.client = ModbusClientService(
            on_data=self._handle_new_data,
            on_status=self._handle_status,
        )
        self.tags_map = self.client.tags_map

        self._connected: bool = False
        self._status_message: str = "Desconectado"
        self._active_profile: str = DEFAULT_PROFILE
        self._last_update_ts: float = 0.0

        # Valores processados (já com invert_logic aplicada) e comandos solicitados
        self._values: Dict[str, Any] = {}
        self._requested_commands: Dict[str, Dict[str, Any]] = {}

    def start(self) -> None:
        self.client.start()

    def stop(self) -> None:
        self.client.stop()

    def select_profile(self, profile_key: str, scan_time: Optional[float] = None) -> None:
        """Alterna rapidamente entre CLP_LAB e SIMULADOR."""
        if profile_key not in CONNECTION_PROFILES:
            raise ValueError(f"Perfil desconhecido: {profile_key}")
        prof = CONNECTION_PROFILES[profile_key]
        self._active_profile = profile_key
        self.configure_connection(
            host=prof["host"],
            port=prof["port"],
            scan_time=scan_time if scan_time is not None else self.client.scan_time,
        )

    def configure_connection(self, host: str, port: int, scan_time: float) -> None:
        was_running = self._connected
        self.stop()
        self.client.configure(host=host, port=port, scan_time=scan_time)
        if was_running:
            self.start()

    def _handle_status(self, connected: bool, message: str) -> None:
        with self._lock:
            self._connected = connected
            self._status_message = message or ("Conectado" if connected else "Desconectado")

    def _handle_new_data(self, raw_data: Dict[str, Any], timestamp: float) -> None:
        processed: Dict[str, Any] = {}
        for tag_name, raw_val in raw_data.items():
            meta = self.tags_map.get(tag_name, {})
            val = raw_val

            # Corrige lógica invertida (0 = Ligado/Aberta -> 1 = True)
            if meta.get("invert_logic", False) and raw_val in (0, 1):
                val = 1 - int(raw_val)

            processed[tag_name] = val

        with self._lock:
            self._values = processed
            self._last_update_ts = timestamp

    def _evaluate_alarm(self, tag_name: str, value: Any) -> Optional[str]:
        """Retorna None, 'LOW', 'HIGH' ou 'ACTIVE' (para bits de alarme)."""
        if value is None:
            return None

        meta = self.tags_map.get(tag_name, {})
        limits = meta.get("alarm_limits")
        if limits:
            low = limits.get("low")
            high = limits.get("high")
            if low is not None and value < low:
                return "LOW"
            if high is not None and value > high:
                return "HIGH"

        # Bits digitais dedicados a alarme (1 = Alarme ativo)
        alarm_bits = {
            "ve.psl01", "ve.psl02", "ve.psh01", "ve.psh02",
            "ve.nb_umidificador", "ve.baixa_vazao", "ve.alarme_termo",
        }
        if tag_name in alarm_bits and value == 1:
            return "ACTIVE"

        return None

    def is_connected(self) -> bool:
        with self._lock:
            return self._connected

    def is_stale(self) -> bool:
        with self._lock:
            if not self._connected or self._last_update_ts == 0.0:
                return True
            return (time.time() - self._last_update_ts) > STALE_DATA_THRESHOLD

    def get_status(self) -> Dict[str, Any]:
        with self._lock:
            stale = (not self._connected) or (
                self._last_update_ts == 0.0
                or (time.time() - self._last_update_ts) > STALE_DATA_THRESHOLD
            )
            return {
                "connected": self._connected,
                "stale": stale,
                "message": self._status_message,
                "profile": self._active_profile,
                "host": self.client.host,
                "port": self.client.port,
                "scan_time": self.client.scan_time,
                "last_update": self._last_update_ts,
            }

    def get_snapshot(self) -> Dict[str, Dict[str, Any]]:
        """
        Retorna dicionário pronto para a UI ISA-101 e para o histórico ORM:
        {
            "ve.temperatura": {
                "value": 24.5, "unit": "°C", "alarm": None,
                "stale": False, "priority": True, "normal_range": [18.0, 35.0],
                "description": "..."
            }, ...
        }
        """
        with self._lock:
            stale = (not self._connected) or (
                self._last_update_ts == 0.0
                or (time.time() - self._last_update_ts) > STALE_DATA_THRESHOLD
            )
            snapshot: Dict[str, Dict[str, Any]] = {}
            for tag_name, meta in self.tags_map.items():
                if meta["access"] not in ("R", "RW"):
                    continue
                val = self._values.get(tag_name)
                snapshot[tag_name] = {
                    "value": val,
                    "unit": meta.get("unit", ""),
                    "alarm": self._evaluate_alarm(tag_name, val),
                    "stale": stale,
                    "priority": meta.get("priority", False),
                    "normal_range": meta.get("normal_range"),
                    "alarm_limits": meta.get("alarm_limits"),
                    "description": meta.get("description", tag_name),
                }
            return snapshot

    def write_tag(self, tag_name: str, value: Any) -> bool:
        """Registra o comando solicitado e envia ao CLP/Simulador."""
        if not self.is_connected():
            return False

        ok = self.client.write_tag(tag_name, value)
        with self._lock:
            self._requested_commands[tag_name] = {
                "value": value,
                "timestamp": time.time(),
                "sent_ok": ok,
            }
        return ok

    def get_requested_commands(self) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            return dict(self._requested_commands)


if __name__ == "__main__":
    dm = DataManager()
    dm.start()
    try:
        time.sleep(2.5)
        snap = dm.get_snapshot()
        print("Status:", dm.get_status())
        print("Temp:", snap["ve.temperatura"])
        print("Compressor (já corrigido -> 0=Desligado):", snap["ve.st_compressor"]["value"])
        print("Escrita ve.sp_termo = 23:", dm.write_tag("ve.sp_termo", 23))
        print("Comandos solicitados:", dm.get_requested_commands())
    finally:
        dm.stop()