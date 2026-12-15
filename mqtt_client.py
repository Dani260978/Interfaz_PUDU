"""Asynchronous thread-safe MQTT client for PUDU T300 using VDA5050 JSON contracts."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import threading
from typing import Any, Callable
import uuid

import paho.mqtt.client as mqtt

import config

StateCallback = Callable[[dict[str, Any]], None]
ConnectionCallback = Callable[[bool, str | None, str], None]
ErrorCallback = Callable[[str], None]


def format_utc_timestamp(dt: datetime | None = None) -> str:
    """Return an ISO 8601 UTC timestamp formatted as YYYY-MM-DDTHH:mm:ss.fffZ."""
    current = dt or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    else:
        current = current.astimezone(timezone.utc)
    millis = current.microsecond // 1000
    return f"{current.strftime('%Y-%m-%dT%H:%M:%S')}.{millis:03d}Z"


class PuduMqttClient:
    """Manages background MQTT connectivity, VDA5050 command publishing, and telemetry parsing."""

    def __init__(
        self,
        on_state: StateCallback | None = None,
        on_connection: ConnectionCallback | None = None,
        on_error: ErrorCallback | None = None,
        host: str = config.BROKER_IP,
        port: int = config.BROKER_PORT,
        transport: str = config.MQTT_TRANSPORT,
        username: str = config.MQTT_USER,
        password: str = config.MQTT_PASS,
    ) -> None:
        """Initialize the MQTT client without starting the network connection yet."""
        self.host = host
        self.port = port
        self.transport = transport
        self.username = username
        self.password = password

        self._on_state = on_state
        self._on_connection = on_connection
        self._on_error = on_error

        self._header_id = 0
        self._header_lock = threading.Lock()
        self._connected = False
        self._started = False
        self._closing = False

        client_id = f"pudu-t300-ui-{uuid.uuid4().hex[:8]}"
        if hasattr(mqtt, "CallbackAPIVersion"):
            self._client = mqtt.Client(
                callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                client_id=client_id,
                transport=self.transport,
            )
        else:
            self._client = mqtt.Client(client_id=client_id, transport=self.transport)

        if self.username:
            self._client.username_pw_set(self.username, self.password or None)

        self._client.reconnect_delay_set(min_delay=1, max_delay=10)
        self._client.on_connect = self._handle_connect
        self._client.on_disconnect = self._handle_disconnect
        self._client.on_message = self._handle_message

    @property
    def is_connected(self) -> bool:
        """Return True when the client has an active connection to the MQTT broker."""
        return self._connected

    def next_header_id(self) -> int:
        """Return a thread-safe incrementing headerId for VDA5050 messages."""
        with self._header_lock:
            self._header_id += 1
            return self._header_id

    def build_instant_action_payload(
        self,
        action_type: str,
        action_description: str,
    ) -> tuple[dict[str, Any], str]:
        """Build a VDA5050/PUDU instantAction JSON payload and return (payload, action_id)."""
        action_id = str(uuid.uuid4())
        payload: dict[str, Any] = {
            "headerId": self.next_header_id(),
            "timestamp": format_utc_timestamp(),
            "version": config.VDA_VERSION,
            "manufacturer": config.MANUFACTURER,
            "serialNumber": config.SERIAL_NUMBER,
            "actions": [
                {
                    "actionType": action_type,
                    "actionId": action_id,
                    "actionDescription": action_description,
                    "blockingType": config.ACTION_BLOCKING_TYPE,
                    "actionParameters": [],
                }
            ],
        }
        return payload, action_id

    def connect(self) -> None:
        """Initiate non-blocking connection to the MQTT broker and start the background loop."""
        if self._started:
            return
        self._closing = False
        self._started = True
        try:
            self._client.connect_async(
                self.host,
                self.port,
                keepalive=config.MQTT_KEEPALIVE,
            )
            self._client.loop_start()
        except Exception as exc:
            self._started = False
            self._connected = False
            if self._on_connection:
                self._on_connection(False, None, f"Error iniciando conexión: {exc}")
            if self._on_error:
                self._on_error(f"No se pudo iniciar la conexión MQTT: {exc}")

    def disconnect(self) -> None:
        """Stop the background network loop and disconnect cleanly without triggering UI callbacks."""
        if not self._started:
            return
        self._closing = True
        self._started = False
        self._on_state = None
        self._on_connection = None
        self._on_error = None
        try:
            self._client.disconnect()
        except Exception:
            pass
        try:
            self._client.loop_stop()
        except Exception:
            pass
        self._connected = False

    def send_instant_action(
        self,
        action_type: str,
        action_description: str,
    ) -> tuple[bool, str, str | None]:
        """Publish a pick or drop instantAction to robot/instantActions."""
        payload, action_id = self.build_instant_action_payload(
            action_type=action_type,
            action_description=action_description,
        )
        if not self._connected:
            return (
                False,
                action_id,
                f"Sin conexión con el broker {self.host}:{self.port}. Comando '{action_type}' no enviado.",
            )

        try:
            raw_payload = json.dumps(payload, ensure_ascii=False)
            msg_info = self._client.publish(
                config.TOPIC_INSTANT_ACTIONS,
                payload=raw_payload,
                qos=config.QOS_INSTANT_ACTIONS,
            )
            if msg_info.rc != mqtt.MQTT_ERR_SUCCESS:
                return (
                    False,
                    action_id,
                    f"Fallo al publicar en {config.TOPIC_INSTANT_ACTIONS} (rc={msg_info.rc}).",
                )
            return True, action_id, None
        except Exception as exc:
            return False, action_id, f"Excepción al publicar acción '{action_type}': {exc}"

    def _handle_connect(self, client: mqtt.Client, userdata: Any, flags: Any, reason_code: Any, properties: Any = None) -> None:
        """Subscribe to state and connection topics upon broker connection."""
        failed = getattr(reason_code, "is_failure", False)
        if not isinstance(failed, bool):
            failed = reason_code != 0

        if failed:
            self._connected = False
            if self._on_connection:
                self._on_connection(False, None, f"Conexión rechazada ({reason_code})")
            return

        self._connected = True
        client.subscribe(
            [
                (config.TOPIC_STATE, config.QOS_STATE),
                (config.TOPIC_VISUALIZATION, config.QOS_VISUALIZATION),
                (config.TOPIC_CONNECTION, config.QOS_CONNECTION),
            ]
        )
        if self._on_connection:
            self._on_connection(True, None, f"Conectado a {self.host}:{self.port}")

    def _handle_disconnect(
        self,
        client: mqtt.Client,
        userdata: Any,
        disconnect_flags: Any,
        reason_code: Any = None,
        properties: Any = None,
    ) -> None:
        """Notify connection loss; paho-mqtt handles automatic reconnection."""
        self._connected = False
        if self._closing:
            return
        if self._on_connection:
            detail = f"Desconectado de {self.host}:{self.port} (reintentando...)"
            self._on_connection(False, "OFFLINE", detail)

    def _handle_message(self, client: mqtt.Client, userdata: Any, message: mqtt.MQTTMessage) -> None:
        """Decode incoming MQTT JSON messages safely and forward them to callbacks."""
        try:
            text = message.payload.decode("utf-8", errors="replace").strip()
        except Exception as exc:
            if self._on_error:
                self._on_error(f"Error decodificando payload de {message.topic}: {exc}")
            return

        if message.topic in (config.TOPIC_STATE, config.TOPIC_VISUALIZATION):
            try:
                data = json.loads(text)
            except json.JSONDecodeError as exc:
                if self._on_error:
                    self._on_error(f"JSON inválido en {message.topic}: {exc}")
                return

            if not isinstance(data, dict):
                if self._on_error:
                    self._on_error(f"Formato inesperado en {message.topic}: se esperaba objeto JSON.")
                return

            if self._on_state:
                self._on_state(data)
            return

        if message.topic == config.TOPIC_CONNECTION:
            link_state: str | None = None
            try:
                conn_data = json.loads(text)
                if isinstance(conn_data, dict):
                    raw_state = conn_data.get("connectionState")
                    link_state = str(raw_state).upper() if raw_state is not None else None
                elif isinstance(conn_data, str):
                    link_state = conn_data.upper()
            except json.JSONDecodeError:
                if text:
                    link_state = text.upper()

            if self._on_connection:
                detail = f"Enlace robot: {link_state}" if link_state else f"Conectado a {self.host}:{self.port}"
                self._on_connection(self._connected, link_state, detail)
