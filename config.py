"""Centralized configuration for the PUDU T300 VDA5050/MQTT control interface."""

import os

# --- MQTT Broker Connection ---
BROKER_IP: str = os.getenv("PUDU_MQTT_HOST", "10.10.70.180")
BROKER_PORT: int = int(os.getenv("PUDU_MQTT_PORT", "1883"))
MQTT_TRANSPORT: str = os.getenv("PUDU_MQTT_TRANSPORT", "tcp")
MQTT_USER: str = os.getenv("PUDU_MQTT_USER", "pd")
MQTT_PASS: str = os.getenv("PUDU_MQTT_PASS", "pd")
MQTT_KEEPALIVE: int = 60

# --- MQTT Topics & QoS (PUDU VDA5050) ---
TOPIC_PREFIX: str = os.getenv("PUDU_TOPIC_PREFIX", "VDA/V2.0.0/T300/001/robot").strip("/")
TOPIC_STATE: str = f"{TOPIC_PREFIX}/state"
TOPIC_VISUALIZATION: str = f"{TOPIC_PREFIX}/visualization"
TOPIC_CONNECTION: str = f"{TOPIC_PREFIX}/connection"
TOPIC_INSTANT_ACTIONS: str = f"{TOPIC_PREFIX}/instantActions"

QOS_STATE: int = 0
QOS_VISUALIZATION: int = 0
QOS_CONNECTION: int = 1
QOS_INSTANT_ACTIONS: int = 0

# --- VDA5050 / PUDU T300 Identity ---
VDA_VERSION: str = "v1"
MANUFACTURER: str = "T300"
SERIAL_NUMBER: str = os.getenv("PUDU_SERIAL_NUMBER", "001")

# --- Instant Actions ---
ACTION_PICK_TYPE: str = "pick"
ACTION_PICK_DESC: str = "Lift"
ACTION_DROP_TYPE: str = "drop"
ACTION_DROP_DESC: str = "DropOff"
ACTION_BLOCKING_TYPE: str = "HARD"

# --- PUDU T300 Known Error Codes ---
PUDU_ERROR_MESSAGES: dict[str, str] = {
    "90026": "Modo no compatible (90026): El robot está en modo MANUAL. Cambie a AUTOMATIC para controlar la plataforma.",
    "90031": "Plataforma ya elevada (90031): La horquilla ya se encuentra en posición superior (pick).",
    "90016": "Operación bloqueada durante carga (90016): No se puede mover la plataforma mientras el robot está acoplado al cargador.",
}

# --- UI Colors & Operating Mode Styles ---
OPERATING_MODE_STYLES: dict[str, tuple[str, str]] = {
    "AUTOMATIC": ("#16a34a", "#ffffff"),
    "MANUAL": ("#d97706", "#ffffff"),
    "SEMIAUTOMATIC": ("#2563eb", "#ffffff"),
    "INTERVENED": ("#ea580c", "#ffffff"),
    "STARTUP": ("#475569", "#ffffff"),
    "SERVICE": ("#7c3aed", "#ffffff"),
    "TEACH_IN": ("#0891b2", "#ffffff"),
}

ACTION_STATUS_COLORS: dict[str, str] = {
    "WAITING": "#f59e0b",
    "INITIALIZING": "#38bdf8",
    "RUNNING": "#3b82f6",
    "FINISHED": "#22c55e",
    "FAILED": "#ef4444",
}
