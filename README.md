# Supervisório da Bancada de Ventilação e Refrigeração (ENE118)

Sistema supervisório desenvolvido em Python para monitoramento e controle da **Bancada de Ventilação e Refrigeração** via protocolo **Modbus TCP**, como projeto da disciplina **ENE118 — Informática Industrial (UFJF)**.

---

## 📋 Visão Geral

O projeto segue uma arquitetura em camadas que desacopla a interface gráfica da comunicação industrial, garantindo segurança operacional, estabilidade da interface e compatibilidade tanto com o **CLP real do laboratório** quanto com o **simulador local**.

### Principais Funcionalidades
* **Comunicação Modbus TCP assíncrona:** *polling* em *thread* dedicada para evitar travamentos na interface gráfica.
* **Suporte a registradores `4X` e `FP`:** decodificação de inteiros com fator de escala (`div`) e ponto flutuante de 32 bits com ordenação **`little-endian`** (`FLOAT_WORD_ORDER = "little"`), compatível com o CLP da bancada.
* **Escrita segura em *Bitmasks*:** operação *Read-Modify-Write* em registradores compartilhados (ex.: `1328` e `1329`) para alterar apenas o bit desejado sem afetar outros equipamentos.
* **Gerenciamento *Thread-safe* e ISA-101:** proteção de dados com `threading.Lock`, separação entre comando enviado e retorno real do CLP, avaliação de alarmes e detecção de dados vencidos (`stale > 3s`).
* **Intertravamentos e Sequências Automáticas:** validação de permissivas de segurança e rotinas de **Partida Segura** e **Parada Segura** em *thread* separada.
* **Simulador Local:** emulação dos registradores da bancada para desenvolvimento e testes fora do laboratório.

---

## 🏗️ Arquitetura do Projeto

```text
├── config/
│   ├── settings.py            # Perfis de conexão (CLP / Simulador) e FLOAT_WORD_ORDER
│   └── tags_map.json          # Mapa de tags (endereços, tipos 4X/FP, bits, divisores e alarmes)
├── core/
│   ├── modbus_client.py       # Cliente Modbus TCP, leitura em thread e escrita Read-Modify-Write
│   ├── data_manager.py        # Camada thread-safe, alarmes, lógica invertida e controle de stale
│   └── sequence_controller.py # Permissivas de segurança, Partida Segura e Parada Segura
├── simulator/
│   ├── run_simulator.py       # Servidor Modbus TCP local (pymodbus.simulator)
│   └── setup_ventilacao.json  # Registradores da bancada adaptados para little-endian
├── database/
│   └── historico.db           # Armazenamento local de histórico
└── main.py                    # Aplicação principal (Interface gráfica KivyMD)
```

---

## ⚙️ Pré-requisitos e Instalação

1. **Clone o repositório:**
   ```bash
   git clone [https://github.com/Girerme/ENE118---Supervis-rio-da-Bancada-de-Ventila-o-e-Refrigera-o.git](https://github.com/Girerme/ENE118---Supervis-rio-da-Bancada-de-Ventila-o-e-Refrigera-o.git)
   cd ENE118---Supervis-rio-da-Bancada-de-Ventila-o-e-Refrigera-o
   ```

2. **Crie e ative o ambiente virtual:**
   ```bash
   python -m venv .env
   # Windows (PowerShell/CMD):
   .env\Scripts\activate
   # Linux/macOS:
   source .env/bin/activate
   ```

3. **Instale as dependências:**
   ```bash
   pip install "pymodbus[simulator]==3.16.2" kivy kivymd
   ```
   *(Caso exista um arquivo `requirements.txt` atualizado, você pode usar `pip install -r requirements.txt`.)*

---

## 🚀 Como Executar

### 1. Usando o Simulador Modbus TCP Local
O simulador emula os registradores `4X` e `FP` da bancada em `127.0.0.1:5020` utilizando `pymodbus.simulator` (`3.16.2`) e o arquivo `simulator/setup_ventilacao.json` (adaptado para formato *little-endian*).

Em um terminal (com o `.env` ativado), inicie o simulador:
```bash
python simulator/run_simulator.py
```

Em um **segundo terminal** (com o `.env` ativado), execute o supervisório:
```bash
python main.py
```

### 2. Teste Rápido do Backend (via Terminal)
Com o simulador rodando, é possível validar a comunicação e a leitura de tags diretamente pelo `DataManager`:
```bash
python -m core.data_manager
```

### 3. Conexão com o CLP Real (Laboratório)
Na aba **Conexão** da interface (ou em `config/settings.py`), selecione o perfil do CLP do laboratório:
* **Simulador Local:** `127.0.0.1` | Porta `5020`
* **CLP Bancada:** `10.15.30.183` | Porta `502`

---

## 👥 Equipe

* **Guilherme de Almeida Paula** — Frontend, Interface Gráfica (KivyMD) e Integração Visual
* **Henrique Brandão Bairral Muniz** — Backend, Comunicação Modbus TCP, Simulador e Controle de Sequências
