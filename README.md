## Simulador Modbus TCP Local

O simulador emula os registradores `4X` e `FP` da Bancada de Ventilação e Refrigeração em `127.0.0.1:5020` utilizando `pymodbus.simulator`.

* **Versão do PyModbus utilizada:** `3.16.2` (instalada com `pip install "pymodbus[simulator]"`)
* **Arquivo de configuração:** `simulator/setup_ventilacao.json`

### Como executar o simulador
Com o ambiente virtual ativado:
```powershell
python simulator/run_simulator.py# ENE118---Supervis-rio-da-Bancada-de-Ventila-o-e-Refrigera-o