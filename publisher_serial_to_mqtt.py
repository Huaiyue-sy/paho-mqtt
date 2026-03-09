import argparse
import json
import time
from datetime import datetime, timezone

import serial   # 用于串口通信
import paho.mqtt.client as mqtt  # 用于 MQTT 协议通信


def parse_sensor_line(line: str):
    """
    解析从串口读取的传感器数据行。
    
    支持两种常见串口数据格式：
    1) JSON 格式: {"temperature": 23.5, "humidity": 48}
    2) 键值对 (KV) 格式: temperature=23.5,humidity=48,pressure=1012
    
    参数:
        line: 包含传感器原始数据的字符串
        
    返回:
        成功时返回解析后的字典，失败或空行返回 None
    """
    line = line.strip()
    if not line:
        return None

    # 第一步：尝试作为 JSON 格式解析
    try:
        obj = json.loads(line)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        # 如果不是有效的 JSON，则继续尝试其他格式
        pass

    # 第二步：尝试作为 key=value 形式（KV 格式）解析
    data = {}
    parts = [p.strip() for p in line.split(",") if p.strip()]
    for part in parts:
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        k = k.strip()
        v = v.strip()
        
        # 尝试将字符串值转换为数字（float 或 int）
        try:
            if "." in v:
                data[k] = float(v)
            else:
                data[k] = int(v)
        except ValueError:
            # 转换失败则保留为原始字符串
            data[k] = v

    return data if data else None


def build_payload(sensor_data: dict, device_id: str):
    """
    构建符合协议的 MQTT 消息体（Payload）。
    
    参数:
        sensor_data: 传感器数据字典
        device_id: 设备唯一标识符
        
    返回:
        包含设备 ID、时间戳和数据的完整字典
    """
    return {
        "device_id": device_id,
        "timestamp": datetime.now(timezone.utc).isoformat(), # 使用 UTC 时间的 ISO 8601 格式
        "data": sensor_data,
    }


def main():
    """
    主函数：初始化配置、建立连接、读取串口并发布数据。
    """
    parser = argparse.ArgumentParser(description="串口传感器数据发布到 MQTT 代理服务器")
    parser.add_argument("--serial-port", required=True, help="串口设备路径，如 /dev/ttyUSB0 或 COM3")
    parser.add_argument("--baudrate", type=int, default=9600, help="串口波特率，默认为 9600")
    parser.add_argument("--mqtt-host", default="127.0.0.1", help="MQTT 代理服务器域名或 IP")
    parser.add_argument("--mqtt-port", type=int, default=1883, help="MQTT 代理服务器端口，默认为 1883")
    parser.add_argument("--topic", default="sensors/telemetry", help="发布数据的主题")
    parser.add_argument("--device-id", default="sensor-node-001", help="当前设备的唯一标识 ID")
    parser.add_argument("--username", default=None, help="MQTT 认证用户名（可选）")
    parser.add_argument("--password", default=None, help="MQTT 认证密码（可选）")
    parser.add_argument("--qos", type=int, default=1, choices=[0, 1, 2], help="MQTT 服务质量等级 (0, 1, 2)")
    args = parser.parse_args()

    # 初始化 MQTT 客户端（使用版本 2 的 API）
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"pub-{args.device_id}")
    if args.username:
        client.username_pw_set(args.username, args.password)

    # 定义连接成功的回调函数
    def on_connect(c, userdata, flags, reason_code, properties):
        print(f"[MQTT] 已连接成功: reason_code={reason_code}")

    # 定义连接断开的回调函数
    def on_disconnect(c, userdata, disconnect_flags, reason_code, properties):
        print(f"[MQTT] 已从服务器断开: reason_code={reason_code}")

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect

    print(f"[INFO] 正在连接 MQTT 服务器: {args.mqtt_host}:{args.mqtt_port}")
    client.connect(args.mqtt_host, args.mqtt_port, keepalive=60)
    
    # 启动后台循环，处理 MQTT 网络事务
    client.loop_start()

    print(f"[INFO] 正在打开串口: {args.serial_port}，波特率: {args.baudrate}")
    ser = serial.Serial(args.serial_port, args.baudrate, timeout=1)

    try:
        while True:
            # 从串口读取一行数据并解码
            raw = ser.readline().decode("utf-8", errors="ignore").strip()
            if not raw:
                # 串口无数据时继续循环
                continue

            # 解析数据
            sensor_data = parse_sensor_line(raw)
            if sensor_data is None:
                print(f"[WARN] 无法解析收到的串口原始数据: {raw}")
                continue

            # 构建并格式化消息 Payload
            payload = build_payload(sensor_data, args.device_id)
            payload_str = json.dumps(payload, ensure_ascii=False)

            # 向指定主题发布消息
            result = client.publish(args.topic, payload=payload_str, qos=args.qos, retain=False)
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                print(f"[PUB] 成功发布主题={args.topic} 数据={payload_str}")
            else:
                print(f"[ERR] 发布消息失败，错误码 rc={result.rc}")

            # 稍微休眠，避免占用过高 CPU 资源
            time.sleep(0.05)

    except KeyboardInterrupt:
        print("\n[INFO] 用户检测到键盘中断（Ctrl+C），正在安全退出...")
    finally:
        # 资源清理：关闭串口和 MQTT 连接
        if 'ser' in locals() and ser.is_open:
            ser.close()
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
