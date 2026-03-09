import argparse
import json
import time
from datetime import datetime, timezone

import serial
import paho.mqtt.client as mqtt


def parse_sensor_line(line: str):
    """
    支持两种常见串口数据格式：
    1) JSON: {"temperature": 23.5, "humidity": 48}
    2) KV:   temperature=23.5,humidity=48,pressure=1012
    """
    line = line.strip()
    if not line:
        return None

    # 尝试 JSON
    try:
        obj = json.loads(line)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass

    # 尝试 key=value 形式
    data = {}
    parts = [p.strip() for p in line.split(",") if p.strip()]
    for part in parts:
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        k = k.strip()
        v = v.strip()
        # 尝试转数字
        try:
            if "." in v:
                data[k] = float(v)
            else:
                data[k] = int(v)
        except ValueError:
            data[k] = v

    return data if data else None


def build_payload(sensor_data: dict, device_id: str):
    return {
        "device_id": device_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data": sensor_data,
    }


def main():
    parser = argparse.ArgumentParser(description="串口传感器数据发布到 MQTT")
    parser.add_argument("--serial-port", required=True, help="串口号，如 COM3")
    parser.add_argument("--baudrate", type=int, default=9600, help="波特率，默认 9600")
    parser.add_argument("--mqtt-host", default="127.0.0.1", help="MQTT 服务器地址")
    parser.add_argument("--mqtt-port", type=int, default=1883, help="MQTT 端口")
    parser.add_argument("--topic", default="sensors/telemetry", help="发布主题")
    parser.add_argument("--device-id", default="sensor-node-001", help="设备 ID")
    parser.add_argument("--username", default=None, help="MQTT 用户名（可选）")
    parser.add_argument("--password", default=None, help="MQTT 密码（可选）")
    parser.add_argument("--qos", type=int, default=1, choices=[0, 1, 2], help="MQTT QoS")
    args = parser.parse_args()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"pub-{args.device_id}")
    if args.username:
        client.username_pw_set(args.username, args.password)

    def on_connect(c, userdata, flags, reason_code, properties):
        print(f"[MQTT] 已连接: reason_code={reason_code}")

    def on_disconnect(c, userdata, disconnect_flags, reason_code, properties):
        print(f"[MQTT] 连接断开: reason_code={reason_code}")

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect

    print(f"[INFO] 连接 MQTT: {args.mqtt_host}:{args.mqtt_port}")
    client.connect(args.mqtt_host, args.mqtt_port, keepalive=60)
    client.loop_start()

    print(f"[INFO] 打开串口: {args.serial_port} @ {args.baudrate}")
    ser = serial.Serial(args.serial_port, args.baudrate, timeout=1)

    try:
        while True:
            raw = ser.readline().decode("utf-8", errors="ignore").strip()
            if not raw:
                continue

            sensor_data = parse_sensor_line(raw)
            if sensor_data is None:
                print(f"[WARN] 无法解析串口数据: {raw}")
                continue

            payload = build_payload(sensor_data, args.device_id)
            payload_str = json.dumps(payload, ensure_ascii=False)

            result = client.publish(args.topic, payload=payload_str, qos=args.qos, retain=False)
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                print(f"[PUB] topic={args.topic} payload={payload_str}")
            else:
                print(f"[ERR] 发布失败 rc={result.rc}")

            time.sleep(0.05)

    except KeyboardInterrupt:
        print("\n[INFO] 用户中断，正在退出...")
    finally:
        ser.close()
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
