# Mapa de Tags — Bancada de Ventilação e Refrigeração (ENE118)

Documentação das tags mapeadas em `config/tags_map.json` para comunicação Modbus TCP com o CLP da bancada (`10.15.30.183:502`) e com o simulador local (`127.0.0.1:5020`).

## Regras de Conversão e Segurança
* **Tipos:** `4X` = Holding Register (16 bits, `uint16`); `FP` = Ponto Flutuante (32 bits, 2 registradores consecutivos).
* **Escala (`Div`):** na leitura, o valor bruto é dividido por `Div`; na escrita, é multiplicado por `Div`.
* **Bitmasks (`1230`, `1231`, `1328`, `1329`, `1330`):** escritas utilizam **read-modify-write** para alterar apenas o bit desejado sem sobrescrever outros comandos.
* **Lógica Invertida:** tags marcadas com **Sim** retornam `0 = Ligado/Aberta` e `1 = Desligado/Fechada` no CLP; o `DataManager` inverte automaticamente para `1 = Ativo` e `0 = Inativo`.
* **Tags excluídas:** `ve.xv05_abre` (`1330.0`) e `ve.xv05_fecha` (`1330.1`) foram omitidas por constarem como *sem efeito* na documentação da bancada.

---

## 1. Variáveis Prioritárias (Tela Principal — ISA-101)

| Tag | Endereço | Tipo | Div | Unidade | Faixa Normal | Alarmes (Low / High) | Descrição |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `ve.temperatura` | 710 | FP | 1 | °C | 18.0 – 35.0 | 10.0 / 45.0 | Temperatura na Saída de Ar |
| `ve.velocidade` | 712 | FP | 1 | m/s | 0.0 – 15.0 | — / 20.0 | Velocidade de Saída de Ar |
| `ve.vazao` | 714 | FP | 1 | m³/h | 0.0 – 500.0 | — / 650.0 | Vazão na Saída de Ar |
| `ve.pit03` | 1226 | FP | 10 | mmH2O | 0.0 – 50.0 | — / 80.0 | Pressão PIT-03 (Entrada de Ar) |
| `ve.tit01` | 1220 | FP | 10 | °C | 0.0 – 25.0 | -5.0 / 40.0 | Temperatura TIT-01 (Cano Azul) |
| `ve.tit02` | 1218 | FP | 10 | °C | 20.0 – 60.0 | — / 80.0 | Temperatura TIT-02 (Cano Vermelho) |
| `ve.pit01` | 1224 | FP | 10 | psi | 20.0 – 100.0 | 10.0 / 150.0 | Pressão PIT-01 (Cano Azul) |
| `ve.pit02` | 1222 | FP | 10 | psi | 100.0 – 250.0 | 50.0 / 320.0 | Pressão PIT-02 (Cano Vermelho) |
| `ve.encoder` | 884 | FP | 1 | RPM | 0.0 – 1800.0 | — / 2000.0 | Rotação do Motor |
| `ve.torque_radial1` | 1422 | FP | 1 | N.m | 0.0 – 15.0 | — / 25.0 | Torque Ventilador Radial |
| `ve.torque_axial1` | 1424 | FP | 1 | N.m | 0.0 – 15.0 | — / 25.0 | Torque Ventilador Axial |

---

## 2. Demais Grandezas Analógicas (Motor, Compressor e PID)

| Tag | Endereço | Tipo | Div | Unidade | Faixa Normal | Alarmes (Low / High) | Descrição |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `ve.temp_r` | 700 | FP | 10 | °C | 20.0 – 70.0 | — / 90.0 | Temperatura Enrolamento R Motor |
| `ve.temp_s` | 702 | FP | 10 | °C | 20.0 – 70.0 | — / 90.0 | Temperatura Enrolamento S Motor |
| `ve.temp_t` | 704 | FP | 10 | °C | 20.0 – 70.0 | — / 90.0 | Temperatura Enrolamento T Motor |
| `ve.temp_carc` | 706 | FP | 10 | °C | 20.0 – 60.0 | — / 80.0 | Temperatura Carcaça Motor |
| `ve.corrente_r` | 840 | 4X | 10 | A | 0.0 – 10.0 | — / 12.0 | Corrente Fase R Motor |
| `ve.corrente_s` | 841 | 4X | 10 | A | 0.0 – 10.0 | — / 12.0 | Corrente Fase S Motor |
| `ve.corrente_t` | 842 | 4X | 10 | A | 0.0 – 10.0 | — / 12.0 | Corrente Fase T Motor |
| `ve.corrente_media` | 845 | 4X | 10 | A | 0.0 – 10.0 | — / 12.0 | Corrente Média Motor |
| `ve.tensao_rs` | 847 | 4X | 10 | V | 200.0 – 240.0 | 190.0 / 250.0 | Tensão RS Motor |
| `ve.tensao_st` | 848 | 4X | 10 | V | 200.0 – 240.0 | 190.0 / 250.0 | Tensão ST Motor |
| `ve.tensao_tr` | 849 | 4X | 10 | V | 200.0 – 240.0 | 190.0 / 250.0 | Tensão TR Motor |
| `ve.ativa_total` | 855 | 4X | 1 | W | 0.0 – 3000.0 | — / 3500.0 | Potência Ativa Total Motor |
| `ve.fp_total` | 871 | 4X | 1000 | — | 0.8 – 1.0 | 0.7 / — | Fator de Potência Total Motor |
| `ve.frequencia` | 830 | 4X | 100 | Hz | 59.5 – 60.5 | 58.0 / 62.0 | Frequência da Rede |
| `ve.corrente_media_co` | 731 | 4X | 10 | A | 0.0 – 12.0 | — / 15.0 | Corrente Média Compressor |
| `ve.ativa_total_co` | 738 | 4X | 1 | W | 0.0 – 3500.0 | — / 4000.0 | Potência Ativa Total Compressor |
| `ve.mv_le` | 814 | FP | 1 | % | 0.0 – 100.0 | — / — | Variável Manipulada (MV) em Automático |

---

## 3. Estados e Alarmes Digitais (Leitura)

| Tag | Endereço | Bit | Lógica Invertida | Descrição |
| :--- | :---: | :---: | :---: | :--- |
| `ve.indica_driver` | 1216 | — | Não | Partida Selecionada (1=Soft, 2=Inversor, 3=Direta) |
| `ve.status_ats48` | 886 | — | Não | Status Soft-start (1=Ligada, 0=Desligada) |
| `ve.status_atv31` | 888 | — | Não | Status Inversor (1=Ligado, 0=Desligado) |
| `ve.status_tesys` | 890 | — | Não | Status Partida Direta (1=Ligada, 0=Desligada) |
| `ve.status_pid` | 722 | — | Não | Status PID (0=Automático, 1=Manual) |
| `ve.xv_scroll` | 1230 | 0 | **Sim** | Válvula XV-01/XV-02 Scroll (0=Aberta, 1=Fechada) |
| `ve.xv_hermetico` | 1230 | 1 | **Sim** | Válvula XV-03/XV-04 Hermético (0=Aberta, 1=Fechada) |
| `ve.psl01` | 1230 | 2 | Não | Alarme Pressão Baixa Scroll |
| `ve.psl02` | 1230 | 3 | Não | Alarme Pressão Baixa Hermético |
| `ve.psh01` | 1230 | 4 | Não | Alarme Pressão Alta Scroll |
| `ve.psh02` | 1230 | 5 | Não | Alarme Pressão Alta Hermético |
| `ve.status_m3` | 1230 | 6 | **Sim** | Ventilador Condensador M-03 (0=Ligado, 1=Desligado) |
| `ve.nb_umidificador` | 1231 | 0 | Não | Alarme Nível Baixo Água Umidificador (1=Baixo) |
| `ve.status_umi` | 1231 | 1 | **Sim** | Status Umidificador (0=Ligado, 1=Desligado) |
| `ve.st_aq1` | 1231 | 2 | Não | Status Aquecedor 01 (1=Ligado, 0=Desligado) |
| `ve.st_aq2` | 1231 | 3 | Não | Status Aquecedor 02 (1=Ligado, 0=Desligado) |
| `ve.baixa_vazao` | 1231 | 4 | Não | Alarme Baixa Pressão/Vazão de Ar (1=Ativo) |
| `ve.st_compressor` | 1231 | 5 | **Sim** | Status Compressor Selecionado (0=Ligado, 1=Desligado) |
| `ve.alarme_termo` | 1231 | 6 | Não | Alarme Temperatura Baixa Termostato (1=Ativo) |
| `ve.xv5` | 1328 | 7 | **Sim** | Status Válvula XV-05 (0=Aberta, 1=Fechada) |
| `ve.habilita` | 1330 | 3 | **Sim** | Indica Motor (0=Rodando, 1=Parado) |

---

## 4. Comandos e Parâmetros (Escrita)

| Tag | Endereço | Tipo | Div | Bit | Acesso | Descrição |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `ve.sel_driver` | 1324 | 4X | 1 | — | W | Seleciona Partida (1=Soft, 2=Inversor, 3=Direta) |
| `ve.atv31` | 1312 | 4X | 1 | — | W | Comando Inversor (1=Liga, 0=Desliga, 2=Reset) |
| `ve.atv31_velocidade` | 1313 | 4X | 10 | — | W | Frequência Inversor (0 a 60 Hz) |
| `ve.atv31_acc` | 1314 | 4X | 10 | — | W | Rampa Aceleração Inversor (10 a 60 s) |
| `ve.atv31_dcc` | 1315 | 4X | 10 | — | W | Rampa Desaceleração Inversor (10 a 60 s) |
| `ve.ats48` | 1316 | 4X | 1 | — | W | Comando Soft-start (1=Liga, 0=Desliga, 2=Reset) |
| `ve.ats48_acc` | 1317 | 4X | 1 | — | W | Rampa Aceleração Soft-start (10 a 60 s) |
| `ve.ats48_dcc` | 1318 | 4X | 1 | — | W | Rampa Desaceleração Soft-start (10 a 60 s) |
| `ve.tesys` | 1319 | 4X | 1 | — | W | Comando Partida Direta (1=Liga, 0=Desliga, 2=Reset) |
| `ve.sel_pid` | 1332 | 4X | 1 | — | W | Seleciona Modo PID (0=Auto, 1=Manual) |
| `ve.sp_pid` | 1302 | FP | 1 | — | W | Set Point Vazão PID (m³/h) |
| `ve.p` | 1304 | FP | 1 | — | W | Ganho Proporcional PID |
| `ve.i` | 1306 | FP | 1 | — | W | Ganho Integral PID |
| `ve.d` | 1308 | FP | 1 | — | W | Ganho Derivativo PID |
| `ve.mv_escreve` | 1310 | FP | 1 | — | W | Variável Manipulada Pá FV-01 (%) |
| `ve.sp_termo` | 1338 | 4X | 1 | — | W | Set Point Termostato (18 a 30 °C) |
| `ve.velocidade_scroll` | 1236 | 4X | 1 | — | RW | Velocidade Compressor Scroll (0 a 60 Hz) |
| `ve.comutacao` | 1420 | 4X | 1 | — | W | Comutação (0=Encoder, 1=Torque Radial, 2=Torque Axial) |
| `ve.valv_inversor__pid` | 1328 | 4X | 1 | 0 | W | Atuador PID (0=Válvula, 1=Inversor) |
| `ve.sel_tipo_compressor` | 1328 | 4X | 1 | 1 | W | Tipo Compressor (0=Scroll, 1=Hermético) |
| `ve.sel_tipo_ventilador` | 1328 | 4X | 1 | 2 | W | Tipo Ventilador (0=Radial, 1=Axial) |
| `ve.man_auto_scroll` | 1328 | 4X | 1 | 3 | W | Modo Compressor Scroll (0=Auto, 1=Manual) |
| `ve.liga_compressor` | 1328 | 4X | 1 | 4 | W | Liga Compressor Selecionado |
| `ve.sel_rendimento` | 1328 | 4X | 1 | 5 | W | Tipo Motor (0=Verde/Alto, 1=Azul/Convencional) |
| `ve.desliga_compressor` | 1329 | 4X | 1 | 0 | W | Desliga Compressor Selecionado |
| `ve.liga_umi` | 1329 | 4X | 1 | 2 | W | Liga Umidificador |
| `ve.desliga_umi` | 1329 | 4X | 1 | 3 | W | Desliga Umidificador |
| `ve.liga_aq1` | 1329 | 4X | 1 | 4 | W | Liga Aquecedor 01 |
| `ve.desliga_aq1` | 1329 | 4X | 1 | 5 | W | Desliga Aquecedor 01 |
| `ve.liga_aq2` | 1329 | 4X | 1 | 6 | W | Liga Aquecedor 02 |
| `ve.desliga_aq2` | 1329 | 4X | 1 | 7 | W | Desliga Aquecedor 02 |