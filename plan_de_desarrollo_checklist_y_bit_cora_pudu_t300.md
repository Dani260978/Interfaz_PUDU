# Plan de Desarrollo, Checklist y Bitácora: Interfaz PUDU T300

## 1. Procedimiento para continuar en VS Code con Antigravity

Para trabajar de forma ordenada y que el agente (Antigravity) genere el código sin desviarse de tus requisitos, sigue estos pasos al abrir VS Code:

1. **Estructura de la carpeta del proyecto:**
   Crea una carpeta limpia (por ejemplo, `interfaz_pudu_t300`) y guarda dentro los tres documentos de referencia:
   * `SPEC_PUDU_T300.md` (Especificación técnica y JSONs)
   * `ARQUITECTURA_PUDU_T300.mmd` (Diagrama de flujo)
   * `PLAN_Y_BITACORA_PUDU_T300.md` (Este documento)
2. **Preparar el entorno Python:**
   Abre la terminal integrada de VS Code (`Ctrl + ñ` o `Ctrl + ` `) e instala la única librería externa necesaria:
   ```bash
   pip install paho-mqtt
   ```
3. **Prompt inicial recomendado para Antigravity:**
   Cuando abras el chat de Antigravity en VS Code, pídele que lea los archivos de la carpeta con una instrucción como esta:
   > *"Lee `SPEC_PUDU_T300.md`, `ARQUITECTURA_PUDU_T300.mmd` y `PLAN_Y_BITACORA_PUDU_T300.md`. Implementa la aplicación en `main.py` siguiendo estrictamente la Fase 1 y Fase 2 del plan, respetando la distribución visual de 2 columnas, el broker `10.10.70.180:1883` y los contratos JSON VDA5050 de PUDU. Al terminar, actualiza el checklist en `PLAN_Y_BITACORA_PUDU_T300.md`."*

---

## 2. Plan de Programación (Arquitectura del Código `main.py`)

El código debe estructurarse de forma modular y limpia en un único archivo principal (`main.py`) dividido en 4 bloques lógicos:

* **Bloque A — Configuración Centralizada:**
  * Constantes en cabecera fáciles de ajustar en el aula: `BROKER_IP = "10.10.70.180"`, `BROKER_PORT = 1883`, `MQTT_USER`, `MQTT_PASS`, `TOPIC_PREFIX = "robot"`, `MANUFACTURER = "T300"`, `SERIAL_NUMBER = "001"`.
* **Bloque B — Gestor de Comunicaciones MQTT (`PuduMqttClient`):**
  * Inicialización de `paho-mqtt` con soporte para credenciales opcionales.
  * Suscripción automática al conectar (`on_connect`) a `robot/state` (QoS 0) y `robot/connection` (QoS 1).
  * Método `enviar_accion_instantanea(action_type, description)` que construye el JSON VDA5050 con `headerId` autoincremental, `timestamp` UTC ISO 8601 y `actionId` UUID único, publicando en `robot/instantActions`.
  * Callback `on_message` que decodifica el JSON entrante de forma segura (`try/except`) y lo pasa a la interfaz mediante `root.after(0, ...)`.
* **Bloque C — Interfaz Gráfica (`PuduGuiApp` con Tkinter):**
  * **Columna Izquierda:**
    * *Marco Superior (Bloque 4):* Etiquetas para `X (m)`, `Y (m)`, `Theta (rad)` y estado de localización (`positionInitialized`).
    * *Marco Inferior:* Dos botones grandes lado a lado: **DESCENSO ($\downarrow$)** a la izquierda (`drop`) y **ELEVACIÓN ($\uparrow$)** a la derecha (`pick`).
  * **Columna Derecha:**
    * *Marco Superior (Bloque 1):* Porcentaje de batería (`%`) e indicador de carga (`charging`).
    * *Marco Medio (Bloque 2):* Indicador visual de modo (`operatingMode`: verde en `AUTOMATIC`, ámbar/azul en `MANUAL`).
    * *Marco Inferior (Bloque 3):* Visor amplio con el estado de la última orden (`WAITING`, `RUNNING`, `FINISHED`, `FAILED`), altura de plataforma (`forkHeight`) y log de errores/alertas.
* **Bloque D — Lógica de Validación y Seguridad:**
  * Registro del `actionId` de la última orden enviada para rastrearlo dentro del array `instantActionStates` recibido en `robot/state`.
  * Captura y traducción legible de errores del array `errors[]` (especialmente `90026` modo manual, `90031` plataforma ya subida, `90016` cargando).

---

## 3. Checklist de Ejecución y Pruebas

### Fase 1: Preparación del Entorno
- [x] Definir requisitos visuales según boceto en papel (Descenso izquierda, Elevación derecha, telemetría a la derecha).
- [x] Analizar manuales VDA 5050 v3.0.0 y guía de implementación PUDU T300.
- [x] Redactar especificación técnica (`SPEC_PUDU_T300.md`).
- [x] Generar diagrama de arquitectura (`ARQUITECTURA_PUDU_T300.mmd`).
- [x] Crear carpeta de proyecto en VS Code y guardar los documentos `.md` y `.mmd`. (`ARQUITECTURA_PUDU_T300.mmd` creado en la carpeta del proyecto)
- [x] Verificar instalación de Python y ejecutar `pip install paho-mqtt`.

### Fase 2: Implementación del Código (`config.py`, `mqtt_client.py`, `ui.py`, `main.py`)
- [x] Crear archivo `config.py` y `main.py` con las constantes de configuración (`10.10.70.180:1883`).
- [x] Implementar clase/módulo cliente MQTT en hilo secundario (`loop_start`).
- [x] Implementar constructor de payload JSON VDA5050 para `pick` y `drop`.
- [x] Construir la ventana Tkinter con cuadrícula de 2 columnas (Bloques 1, 2, 3 y 4 + 2 botones).
- [x] Conectar recepción de `robot/state` con actualización *thread-safe* (`root.after`).
- [x] Implementar rastreo de `actionStatus` y visualización de errores en el Bloque 3.

### Fase 3: Pruebas de Integración y Campo (Con PUDU T300)
- [x] **Prueba 1 (Conexión):** Arrancar `main.py` y confirmar conexión exitosa con el broker `10.10.70.180:1883` sin errores en consola.
- [x] **Prueba 2 (Telemetría pasiva):** Verificar que la batería, el modo (`MANUAL`/`AUTOMATIC`) y las coordenadas $(X, Y, \theta)$ se actualizan al recibir mensajes del PUDU T300. *(Verificado en vivo: `4.17 m, 1.17 m, -3.12 rad`, `85 % (Descargando)`, `MANUAL`, `130 mm`)*
- [ ] **Prueba 3 (Elevación):** Con el robot en modo `AUTOMATIC` (y sin carga/obstáculos), pulsar **ELEVACIÓN** (`pick`) y comprobar que sube la plataforma y el Bloque 3 pasa de `RUNNING` a `FINISHED`.
- [ ] **Prueba 4 (Descenso):** Pulsar **DESCENSO** (`drop`) y comprobar que baja la plataforma a reposo y el Bloque 3 reporta `FINISHED`.
- [ ] **Prueba 5 (Control de errores):** Probar a pulsar un botón estando el robot en `MANUAL` y verificar que la interfaz muestra el aviso/error `90026` sin colgarse.

---

## 4. Bitácora del Proyecto

| Fecha / Hora | Fase / Hito | Descripción de lo realizado y decisiones tomadas | Estado / Notas |
| :--- | :--- | :--- | :--- |
| **15/12/2026** | Definición inicial | Revisión del boceto manual de interfaz. Se acuerda distribución en 2 columnas: Izquierda (Coordenadas arriba; Descenso a la izq. y Elevación a la der. abajo) y Derecha (Batería arriba, Estado Manual/Auto en medio, Estado de órdenes abajo). | Completado |
| **15/12/2026** | Mapeo del PUDU | Pausa operativa para realizar el mapeo físico del robot PUDU T300 en el entorno de examen. | Completado |
| **15/12/2026** | Análisis Protocolo | Revisión del estándar VDA 5050 y manual PUDU T300. Se identifica uso de `instantActions` (`pick` / `drop`) en topic `robot/instantActions` y telemetría en `robot/state` (`agvPosition`, `batteryState`, `operatingMode`, `instantActionStates`, `forkState`). | Completado |
| **15/12/2026** | Documentación Spec | Creación de `SPEC_PUDU_T300.md`, `ARQUITECTURA_PUDU_T300.mmd` y `PLAN_Y_BITACORA_PUDU_T300.md` para transición a VS Code con Antigravity. | Completado |
| **15/12/2026 17:51** | Desarrollo modular Python | Implementación completa en estructura modular (`config.py`, `mqtt_client.py`, `ui.py`, `main.py`) siguiendo la especificación VDA 5050/PUDU, layout de 2 columnas en Tkinter, `paho-mqtt` (`loop_start()`) con `root.after(0, ...)`, `headerId` incremental y timestamp ISO 8601 UTC (`YYYY-MM-DDTHH:mm:ss.fffZ`). Instalado `paho-mqtt 2.2.0` y verificados sintaxis, payloads JSON y actualización de GUI en pruebas locales simuladas. | Completado (pendiente pruebas con robot real) |
| **15/12/2026 18:22** | Alineación de topics y pruebas 1-2 | Creación de `ARQUITECTURA_PUDU_T300.mmd`, ajuste de `TOPIC_PREFIX` en `config.py` a `VDA/V2.0.0/T300/001/robot` y suscripción a `visualization` en `mqtt_client.py` para coordenadas en tiempo real. Verificadas Prueba 1 (conexión) y Prueba 2 (telemetría en vivo: `85 %`, `MANUAL`, `130 mm`, `X=4.17 m, Y=1.17 m, θ=-3.12 rad`). | Pruebas 1-2 completadas; pendientes 3-5 con robot |
| **15/12/2026 18:32** | Mejora bloqueo en MANUAL | Deshabilitación visual (color gris, `state="disabled"`) y funcional de los botones DESCENSO y ELEVACIÓN cuando el robot no está en `AUTOMATIC` (incluyendo `MANUAL`), activándose en color únicamente al recibir `operatingMode == "AUTOMATIC"`. | Completado |
| *[Pendiente]* | Validación en robot | Pruebas reales de subida/bajada y lectura de telemetría contra el broker `10.10.70.180:1883`. | Pendiente |