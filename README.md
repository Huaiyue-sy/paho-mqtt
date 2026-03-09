# 串口传感器到 MQTT 的数据链路方案

项目中每个 Python 文件的函数块详细说明请见：
- [FUNCTIONS_GUIDE.md](./FUNCTIONS_GUIDE.md)

---

## 1. 目标与数据流

### 1.1 目标

- 从串口实时采集传感器数据
- 以标准 JSON 格式发布到 MQTT
- 在订阅端实时展示并便于后续对接数据库/可视化

### 1.2 数据流

`Sensor -> Serial(COMx) -> Publisher -> MQTT Broker -> Subscriber -> Console`

---

## 2. 消息协议（建议统一）

主题（Topic）：

- `sensors/telemetry`

消息体（JSON）：

```json
{
  "device_id": "sensor-node-001",
  "timestamp": "2026-03-09T12:34:56.789+00:00",
  "data": {
    "temperature": 23.5,
    "humidity": 48
  }
}
```

字段说明：

- `device_id`：设备唯一标识
- `timestamp`：UTC 时间戳（ISO8601）
- `data`：业务传感器指标（键值形式）

---

## 3. 串口输入格式支持

发布端支持两种常见串口行格式：

1. JSON 行：
   `{"temperature":23.5,"humidity":48}`

2. 键值对行：
   `temperature=23.5,humidity=48,pressure=1012`

---

## 4. 环境准备（Windows PowerShell）

```powershell
cd d:\paho
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## 5. 运行方式

### 5.1 启动发布端（串口 -> MQTT）

```powershell
python .\publisher_serial_to_mqtt.py --serial-port COM3 --baudrate 9600 --mqtt-host 127.0.0.1 --mqtt-port 1883 --topic sensors/telemetry --device-id sensor-node-001
```

### 5.2 启动订阅端（MQTT -> 展示）

```powershell
python .\subscriber_mqtt_display.py --mqtt-host 127.0.0.1 --mqtt-port 1883 --topic sensors/telemetry
```

---

## 6. 常见问题排查

1. **串口打开失败**
   - 检查端口号是否正确（设备管理器确认 `COMx`）
   - 检查是否被其它软件占用（串口调试助手等）

2. **MQTT 连接失败**
   - 检查 Broker 是否启动（地址/端口/账号密码）
   - 检查防火墙或网络策略

3. **有串口数据但无发布**
   - 查看串口数据格式是否符合支持格式
   - 观察发布端 `[WARN] 无法解析串口数据` 日志

4. **订阅端无输出**
   - 检查主题是否一致
   - 检查 QoS 与 Broker 权限策略

---

## 7. 可扩展建议

- 增加 TLS（`8883`）与证书校验
- 增加离线缓存与断线重传
- 将订阅端落库（InfluxDB/MySQL）并接入 Grafana
- 为消息增加签名字段或设备鉴权字段
