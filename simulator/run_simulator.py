"""
Inicializa o simulador Modbus TCP local com dinâmica de processo e retornos
de comando para a Bancada de Ventilação e Refrigeração (ENE118 - UFJF).

Uso: python simulator/run_simulator.py
"""

import asyncio
import math
import struct
import time
import traceback
from pathlib import Path

from pymodbus.server import ModbusSimulatorServer

JSON_PATH = Path(__file__).resolve().parent / "setup_ventilacao.json"


def _float_to_regs_little(value: float) -> tuple[int, int]:
    """Converte float32 para dois uint16 em word order 'little' (padrão do CLP)."""
    r0, r1 = struct.unpack(">HH", struct.pack(">f", float(value)))
    return r1, r0


def _regs_to_float_little(r0: int, r1: int) -> float:
    """Converte dois uint16 em word order 'little' para float32."""
    return struct.unpack(">f", struct.pack(">HH", r1, r0))[0]


def _set_bit(word: int, bit: int, active: bool) -> int:
    return (word | (1 << bit)) if active else (word & ~(1 << bit))


class PlantSimulatorEngine:
    """Emula a resposta física e os retornos digitais dos registradores do CLP."""

    def __init__(self, context):
        self.ctx = context
        self.cur_freq = 0.0
        self.cur_mv = 0.0
        self.temp_saida = 24.5
        self.tit01 = 24.0
        self.tit02 = 25.0
        self.pit01 = 60.0
        self.pit02 = 120.0
        self.aq1_on = False
        self.aq2_on = False
        self.umi_on = False
        self.comp_on = False
        self._t0 = time.monotonic()

    def _read_u16(self, addr: int) -> int:
        return int(self.ctx.registers[addr].value) & 0xFFFF

    def _write_u16(self, addr: int, val: int) -> None:
        self.ctx.registers[addr].value = int(val) & 0xFFFF

    def _read_fp(self, addr: int, div: float = 1.0) -> float:
        r0 = self._read_u16(addr)
        r1 = self._read_u16(addr + 1)
        return _regs_to_float_little(r0, r1) / div

    def _write_fp(self, addr: int, value: float, div: float = 1.0) -> None:
        r0, r1 = _float_to_regs_little(float(value) * div)
        self._write_u16(addr, r0)
        self._write_u16(addr + 1, r1)

    def step(self, dt: float) -> None:
        elapsed = time.monotonic() - self._t0
        noise = math.sin(elapsed * 0.9) * 0.15

        # 1. Seleção de driver e comandos de partida do ventilador
        sel_driver = self._read_u16(1324) or 2
        self._write_u16(1216, sel_driver)

        cmd_atv31 = self._read_u16(1312)
        cmd_ats48 = self._read_u16(1316)
        cmd_tesys = self._read_u16(1319)

        if cmd_atv31 == 2:
            cmd_atv31 = 0
            self._write_u16(1312, 0)
        if cmd_ats48 == 2:
            cmd_ats48 = 0
            self._write_u16(1316, 0)
        if cmd_tesys == 2:
            cmd_tesys = 0
            self._write_u16(1319, 0)

        target_freq = 0.0
        if cmd_atv31 == 1:
            target_freq = max(0.0, min(60.0, self._read_u16(1313) / 10.0))
        elif cmd_ats48 == 1 or cmd_tesys == 1:
            target_freq = 60.0

        # Rampa de velocidade do ventilador (20 Hz/s)
        max_step = 20.0 * dt
        if self.cur_freq < target_freq:
            self.cur_freq = min(target_freq, self.cur_freq + max_step)
        elif self.cur_freq > target_freq:
            self.cur_freq = max(target_freq, self.cur_freq - max_step)

        fan_running = self.cur_freq > 1.0
        self._write_u16(888, 1 if (fan_running and cmd_atv31 == 1) else 0)
        self._write_u16(886, 1 if (fan_running and cmd_ats48 == 1) else 0)
        self._write_u16(890, 1 if (fan_running and cmd_tesys == 1) else 0)

        # ve.habilita (1330 bit 3, lógica invertida: 0 = Rodando, 1 = Parado)
        w1330 = _set_bit(self._read_u16(1330), 3, not fan_running)
        self._write_u16(1330, w1330)

        # Rotação, torque e grandezas elétricas do motor
        rpm = max(0.0, (self.cur_freq * 29.5) + (noise * 4.0 if fan_running else 0.0))
        load_ratio = (self.cur_freq / 60.0) ** 2
        torque_ax = (12.5 * load_ratio + abs(noise) * 0.2) if fan_running else 0.0
        torque_rad = (15.0 * load_ratio + abs(noise) * 0.2) if fan_running else 0.0
        corrente = (4.8 * (self.cur_freq / 60.0) + 0.4) if fan_running else 0.0
        potencia = (1550.0 * load_ratio + 80.0) if fan_running else 0.0

        self._write_fp(884, rpm)
        self._write_fp(1422, torque_rad)
        self._write_fp(1424, torque_ax)
        for reg_i in (840, 841, 842, 845):
            self._write_u16(reg_i, int(round(corrente * 10)))
        self._write_u16(855, int(round(potencia)))

        # 2. Malha PID e abertura da Pá FV-01
        sel_pid = self._read_u16(1332)  # 0 = Auto, 1 = Manual
        self._write_u16(722, sel_pid)

        if sel_pid == 1:
            target_mv = max(0.0, min(100.0, self._read_fp(1310)))
            mv_step = 80.0 * dt
            if self.cur_mv < target_mv:
                self.cur_mv = min(target_mv, self.cur_mv + mv_step)
            elif self.cur_mv > target_mv:
                self.cur_mv = max(target_mv, self.cur_mv - mv_step)
        else:
            sp_vazao = max(0.0, min(600.0, self._read_fp(1302)))
            est_vazao = (self.cur_freq / 60.0) * 520.0 * max(0.05, self.cur_mv / 100.0)
            erro = sp_vazao - est_vazao
            self.cur_mv = max(0.0, min(100.0, self.cur_mv + 0.15 * erro * dt))

        self._write_fp(814, self.cur_mv)

        # 3. Vazão, velocidade e pressão na entrada (PIT-03)
        abertura = max(0.05, self.cur_mv / 100.0)
        vazao = ((self.cur_freq / 60.0) * 520.0 * abertura + noise * 3.0) if fan_running else 0.0
        vazao = max(0.0, vazao)
        velocidade = vazao / 36.0
        pit03 = (45.0 * load_ratio * abertura) if fan_running else 0.0

        self._write_fp(714, vazao)
        self._write_fp(712, velocidade)
        self._write_fp(1226, pit03, div=10.0)

        # 4. Pulsos de comando de aquecedores, umidificador e compressor
        w1328 = self._read_u16(1328)
        w1329 = self._read_u16(1329)

        if (w1329 >> 4) & 1:
            self.aq1_on = True
            w1329 = _set_bit(w1329, 4, False)
        if (w1329 >> 5) & 1:
            self.aq1_on = False
            w1329 = _set_bit(w1329, 5, False)

        if (w1329 >> 6) & 1:
            self.aq2_on = True
            w1329 = _set_bit(w1329, 6, False)
        if (w1329 >> 7) & 1:
            self.aq2_on = False
            w1329 = _set_bit(w1329, 7, False)

        if (w1329 >> 2) & 1:
            self.umi_on = True
            w1329 = _set_bit(w1329, 2, False)
        if (w1329 >> 3) & 1:
            self.umi_on = False
            w1329 = _set_bit(w1329, 3, False)

        if (w1328 >> 4) & 1:
            self.comp_on = True
            w1328 = _set_bit(w1328, 4, False)
        if (w1329 >> 0) & 1:
            self.comp_on = False
            w1329 = _set_bit(w1329, 0, False)

        if not fan_running:
            self.aq1_on = False
            self.aq2_on = False
            self.umi_on = False
            self.comp_on = False

        self._write_u16(1328, w1328)
        self._write_u16(1329, w1329)

        # 5. Atualiza palavras de status e alarmes (1230 e 1231)
        comp_type = (w1328 >> 1) & 1  # 0 = Scroll, 1 = Hermético
        baixa_vazao = fan_running and (vazao < 80.0)

        w1230 = self._read_u16(1230)
        w1230 = _set_bit(w1230, 0, not (self.comp_on and comp_type == 0))  # ve.xv_scroll
        w1230 = _set_bit(w1230, 1, not (self.comp_on and comp_type == 1))  # ve.xv_hermetico
        w1230 = _set_bit(w1230, 6, not self.comp_on)                        # ve.status_m3
        self._write_u16(1230, w1230)

        w1231 = self._read_u16(1231)
        w1231 = _set_bit(w1231, 1, not self.umi_on)   # ve.status_umi
        w1231 = _set_bit(w1231, 2, self.aq1_on)       # ve.st_aq1
        w1231 = _set_bit(w1231, 3, self.aq2_on)       # ve.st_aq2
        w1231 = _set_bit(w1231, 4, baixa_vazao)       # ve.baixa_vazao
        w1231 = _set_bit(w1231, 5, not self.comp_on)  # ve.st_compressor
        self._write_u16(1231, w1231)

        self._write_u16(731, 65 if self.comp_on else 0)
        self._write_u16(738, 1450 if self.comp_on else 0)

        # 6. Dinâmica térmica e pressões do circuito de refrigeração
        target_temp = (
            24.5
            + (6.5 if self.aq1_on else 0.0)
            + (6.5 if self.aq2_on else 0.0)
            - (5.0 if self.comp_on else 0.0)
        )
        self.temp_saida += (target_temp - self.temp_saida) * min(1.0, 0.35 * dt)
        self._write_fp(710, self.temp_saida + noise * 0.4)

        target_tit01 = 11.5 if self.comp_on else 24.0
        target_tit02 = 46.0 if self.comp_on else 25.0
        target_pit01 = 42.0 if self.comp_on else 60.0
        target_pit02 = 185.0 if self.comp_on else 120.0

        alpha = min(1.0, 0.4 * dt)
        self.tit01 += (target_tit01 - self.tit01) * alpha
        self.tit02 += (target_tit02 - self.tit02) * alpha
        self.pit01 += (target_pit01 - self.pit01) * alpha
        self.pit02 += (target_pit02 - self.pit02) * alpha

        self._write_fp(1220, self.tit01 + noise * 0.3, div=10.0)
        self._write_fp(1218, self.tit02 + noise * 0.3, div=10.0)
        self._write_fp(1224, self.pit01 + noise * 0.8, div=10.0)
        self._write_fp(1222, self.pit02 + noise * 1.2, div=10.0)


async def _simulation_loop(simulator: ModbusSimulatorServer, interval: float = 0.25) -> None:
    try:
        engine = PlantSimulatorEngine(simulator.datastore_context)
        last_ts = time.monotonic()
        while True:
            await asyncio.sleep(interval)
            now = time.monotonic()
            dt = max(0.05, now - last_ts)
            last_ts = now
            engine.step(dt)
    except asyncio.CancelledError:
        pass
    except Exception:
        print("[ERRO NA MALHA DO SIMULADOR]")
        traceback.print_exc()


async def _run() -> None:
    simulator = ModbusSimulatorServer(
        modbus_server="server",
        modbus_device="device",
        http_host="localhost",
        http_port=8080,
        json_file=str(JSON_PATH),
    )
    print(f"Iniciando simulador Modbus TCP em 127.0.0.1:5020 usando {JSON_PATH.name}...")
    print("Malha dinâmica de retornos ativa (Pressione Ctrl+C para encerrar).")

    sim_task = asyncio.create_task(_simulation_loop(simulator))
    try:
        await simulator.run_forever()
    finally:
        sim_task.cancel()


def main() -> None:
    try:
        asyncio.run(_run())
    except KeyboardInterrupt:
        print("\nSimulador encerrado.")


if __name__ == "__main__":
    main()