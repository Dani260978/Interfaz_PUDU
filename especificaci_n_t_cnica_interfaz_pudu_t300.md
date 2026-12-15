# Especificación Técnica (Spec-Driven Design): Interfaz de Control PUDU T300

## 1. Descripción General del Proyecto
* **Objetivo:** Desarrollar una aplicación de escritorio sencilla e intuitiva en Python para monitorizar la telemetría básica y controlar la elevación/descenso de la plataforma de un robot móvil autónomo (AMR) **PUDU T300**.
* **Entorno de Desarrollo:** Visual Studio Code (VS Code) con Python 3.x.
* **Protocolo de Comunicación:** Estándar **VDA 5050** (adaptación específica para PUDU T300/T600) sobre **MQTT** con carga útil (*payload*) en formato **JSON**.

---

## 2. Arquitectura y Configuración de Red (MQTT)

### 2.1. Parámetros de Conexión al Broker
* **Dirección IP (`mqtt_host`):** `10.10.70.180`
* **Puerto (`mqtt_port`):** `1883`
* **Transporte (`mqtt_transport`):** `tcp`
* **Autenticación:** Configurable en variables de entorno o cabecera del script (por defecto `pd` / `pd` según `config.ini` de PUDU, o conexión anónima si el broker no lo requiere).
* **Gestión de Hilos:** El cliente MQTT (`paho-mqtt`) ejecutará su bucle de red en segundo plano (`loop_start()`) para evitar bloquear el hilo principal de la interfaz gráfica.

### 2.2. Jerarquía de Topics
Según la configuración por defecto del APK VDA5050 de PUDU (`config.ini`), los topics base son `robot/<topic>` (parametrizables mediante un prefijo en caso de usar la estructura completa `VDA/V2.0.0/T300/001/<topic>`):

| Dirección | Topic | QoS | Propósito |
| :--- | :--- | :--- | :--- |
| **Suscripción** | `robot/state` | `0` | Recepción continua (cada 30 s o por evento) de batería, modo operativo, coordenadas, estado de horquilla y estado de acciones. |
| **Suscripción (Opcional)** | `robot/connection` | `1` | Supervisión del estado de enlace con el robot (`ONLINE`, `OFFLINE`, `CONNECTIONBROKEN`). |
| **Publicación** | `robot/instantActions` | `0` | Envío de comandos inmediatos de elevación (`pick`) y descenso (`drop`) de la plataforma. |

---

## 3. Especificación de la Interfaz Gráfica (GUI)

La interfaz estará desarrollada con **Tkinter** (biblioteca estándar de Python) siguiendo una distribución en cuadrícula de **2 columnas**:

```text
+---------------------------------------+---------------------------------------+
|  [4] COORDENADAS ACTUALES             |  [1] BATERÍA                          |
|  X: 0.00 m | Y: 0.00 m | θ: 0.00 rad  |  89 % (En uso / Cargando)             |
|                                       +---------------------------------------+
|                                       |  [2] ESTADO DEL ROBOT                 |
|                                       |  AUTOMATIC / MANUAL                   |
+-------------------+-------------------+---------------------------------------+
|                   |                   |  [3] ESTADO DE EJECUCIÓN DE ÓRDENES   |
|   [   DESCENSO  ] | [  ELEVACIÓN   ]  |  Última orden: RUNNING / FINISHED     |
|   [      ↓      ] | [      ↑       ]  |  Altura plataforma: 0 mm              |
|                   |                   |  Mensajes / Alertas: Ninguno          |
+-------------------+-------------------+---------------------------------------+
```

### 3.1. Componentes de la Columna Izquierda (Posicionamiento y Control)
1. **Bloque 4 — Coordenadas Actuales (Parte Superior):**
   * Etiqueta dinámica que muestra la posición global en el mapa actual: coordenada $X$ (metros), coordenada $Y$ (metros) y orientación $\theta$ (radianes).
   * Indicador visual de advertencia si el robot reporta que no está localizado (`positionInitialized: false`).
2. **Botón Descenso (Parte Inferior Izquierda):**
   * Botón de gran tamaño con icono de flecha hacia abajo ($\downarrow$) y etiqueta **DESCENSO**.
   * Al pulsarlo, publica una `instantAction` de tipo `drop`.
3. **Botón Elevación (Parte Inferior Derecha):**
   * Botón de gran tamaño con icono de flecha hacia arriba ($\uparrow$) y etiqueta **ELEVACIÓN**.
   * Al pulsarlo, publica una `instantAction` de tipo `pick`.

### 3.2. Componentes de la Columna Derecha (Telemetría y Diagnóstico)
1. **Bloque 1 — Batería (Parte Superior):**
   * Muestra el porcentaje de carga restante (`0%` - `100%`) y el estado de carga (`Cargando` / `Descargando`).
2. **Bloque 2 — Estado del Robot (Parte Media):**
   * Muestra el modo operativo actual (`operatingMode`) con código de color claro (ej. Verde para `AUTOMATIC`, Naranja/Azul para `MANUAL` o `INTERVENED`).
3. **Bloque 3 — Estado de Ejecución de Órdenes (Parte Inferior):**
   * Panel informativo amplio que muestra:
     * El estado de la última orden enviada (`WAITING`, `INITIALIZING`, `RUNNING`, `FINISHED`, `FAILED`).
     * La altura actual de la plataforma (`forkHeight`).
     * Alertas o códigos de error activos reportados por el robot.

---

## 4. Contratos de Mensajes JSON (PUDU T300)

### 4.1. Comandos de Control (`Publish -> robot/instantActions`)

#### A. Elevación de Plataforma (`pick`)
```json
{
  "headerId": 1,
  "timestamp": "2026-12-15T16:35:00.000Z",
  "version": "v1",
  "manufacturer": "T300",
  "serialNumber": "001",
  "actions": [
    {
      "actionType": "pick",
      "actionId": "uuid-unico-generado",
      "actionDescription": "Lift",
      "blockingType": "HARD",
      "actionParameters": []
    }
  ]
}
```

#### B. Descenso de Plataforma (`drop`)
```json
{
  "headerId": 2,
  "timestamp": "2026-12-15T16:35:10.000Z",
  "version": "v1",
  "manufacturer": "T300",
  "serialNumber": "001",
  "actions": [
    {
      "actionType": "drop",
      "actionId": "uuid-unico-generado",
      "actionDescription": "DropOff",
      "blockingType": "HARD",
      "actionParameters": []
    }
  ]
}
```

### 4.2. Mapeo de Telemetría (`Subscribe <- robot/state`)

```json
{
  "agvPosition": {
    "x": 0.0008,
    "y": -0.1640,
    "theta": -0.0039,
    "mapId": "0#0#VDAtest",
    "positionInitialized": true
  },
  "batteryState": {
    "batteryCharge": 41,
    "charging": true
  },
  "forkState": {
    "forkHeight": 0
  },
  "operatingMode": "MANUAL",
  "instantActionStates": [
    {
      "actionId": "uuid-unico-generado",
      "actionType": "pick",
      "actionStatus": "FINISHED"
    }
  ],
  "errors": []
}
```

| Widget GUI | Campo JSON en `robot/state` | Lógica de Visualización |
| :--- | :--- | :--- |
| **1. Batería** | `batteryState.batteryCharge`<br>`batteryState.charging` | Mostrar `{batteryCharge}%` + etiqueta `(Cargando)` si `charging == true`. |
| **2. Estado del Robot** | `operatingMode` | Valores: `AUTOMATIC`, `MANUAL`, `SEMIAUTOMATIC`, `INTERVENED`, `STARTUP`, `SERVICE`, `TEACH_IN`. |
| **3. Ejecución de Órdenes** | `instantActionStates[]`<br>`actionStates[]`<br>`forkState.forkHeight`<br>`errors[]` | Filtrar por el `actionId` de la última acción enviada para mostrar `actionStatus`. Mostrar `forkHeight` y listar `errorType` / `errorDescription` si `errors` no está vacío. |
| **4. Coordenadas Actuales** | `agvPosition.x`<br>`agvPosition.y`<br>`agvPosition.theta` | Formatear a 2 decimales (`X: {x:.2f} m`, `Y: {y:.2f} m`, `θ: {theta:.2f} rad`). |

---

## 5. Requisitos No Funcionales y Manejo de Errores

1. **Seguridad de Hilos (Thread-Safety):** Las callbacks de `paho-mqtt` (`on_connect`, `on_message`, `on_disconnect`) nunca modificarán directamente los elementos de `Tkinter`. Todas las actualizaciones visuales se delegarán al hilo principal mediante `root.after(0, callback)`.
2. **Gestión de Errores Específicos PUDU T300:**
   * **`90026` (Mode not support control error):** Ocurre si se envían comandos mientras el robot está en `MANUAL`. La interfaz informará al usuario de que debe cambiar el robot a modo `AUTOMATIC`.
   * **`90031` (Lift is already pick):** Ocurre si se solicita `pick` cuando la plataforma ya está arriba. Se mostrará en el Bloque 3 sin bloquear la aplicación.
   * **`90016` (Cannot be executed while charging):** Informa si el robot rechaza mover la plataforma por estar acoplado al cargador.
3. **Resiliencia de Red:** Si se pierde conexión con `10.10.70.180:1883`, la interfaz mostrará un estado de desconexión y `paho-mqtt` gestionará la reconexión automática en segundo plano.