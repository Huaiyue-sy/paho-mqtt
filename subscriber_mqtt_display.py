import argparse
import json
from datetime import datetime

import paho.mqtt.client as mqtt


def format_message(payload: dict) -> str:
    device_id = payload.get("device_id", "unknown-device")
    timestamp = payload.get("timestamp", "")
    data = payload.get("data", {})

    # 时间格式友好显示
    local_time = timestamp
    try:
        dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        local_time = dt.astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    except Exception:
        pass

    metrics = ", ".join([f"{k}={v}" for k, v in data.items()]) if isinstance(data, dict) else str(data)
    return f"设备={device_id} | 时间={local_time} | 数据: {metrics}"


def main():
    parser = argparse.ArgumentParser(description="订阅 MQTT 传感器数据并展示")
    parser.add_argument("--mqtt-host", default="127.0.0.1", help="MQTT 服务器地址")
    parser.add_argument("--mqtt-port", type=int, default=1883, help="MQTT 端口")
    parser.add_argument("--topic", default="sensors/telemetry", help="订阅主题")
    parser.add_argument("--username", default=None, help="MQTT 用户名（可选）")
    parser.add_argument("--password", default=None, help="MQTT 密码（可选）")
    parser.add_argument("--qos", type=int, default=1, choices=[0, 1, 2], help="MQTT QoS")
    args = parser.parse_args()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="sub-dashboard-001")
    if args.username:
        client.username_pw_set(args.username, args.password)

    def on_connect(c, userdata, flags, reason_code, properties):
        print(f"[MQTT] 已连接: reason_code={reason_code}")
        c.subscribe(args.topic, qos=args.qos)
        print(f"[SUB] 已订阅主题: {args.topic}")

    def on_message(c, userdata, msg):
        raw = msg.payload.decode("utf-8", errors="ignore")
        try:
            payload = json.loads(raw)
            print("[DATA]", format_message(payload))
        except json.JSONDecodeError:
            print(f"[RAW ] topic={msg.topic} payload={raw}")

    def on_disconnect(c, userdata, disconnect_flags, reason_code, properties):
        print(f"[MQTT] 连接断开: reason_code={reason_code}")

    client.on_connect = on_connect
    client.on_message = on_message
    client.on_disconnect = on_disconnect

    print(f"[INFO] 连接 MQTT: {args.mqtt_host}:{args.mqtt_port}")
    client.connect(args.mqtt_host, args.mqtt_port, keepalive=60)

    try:
        client.loop_forever()
    except KeyboardInterrupt:
        print("\n[INFO] 用户中断，正在退出...")
    finally:
        client.disconnect()


if __name__ == "__main__":
    main()
