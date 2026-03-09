import argparse
import json
from datetime import datetime

import paho.mqtt.client as mqtt # 导入 MQTT 客户端库


def format_message(payload: dict) -> str:
    """
    格式化从 MQTT 接收到的 JSON 消息内容，生成友好的显示文本。

    参数:
        payload: 包含 device_id, timestamp, data 的字典
        
    返回:
        格式化后的状态字符串
    """
    device_id = payload.get("device_id", "未知设备")
    timestamp = payload.get("timestamp", "")
    data = payload.get("data", {})

    # 将 ISO 8601 格式的时间字符串转换为本地可读的展示格式
    local_time = timestamp
    try:
        # z 是 UTC，替换为 +00:00 以便 isoformat 解析
        dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        # 转换为本地时区时间并格式化
        local_time = dt.astimezone().strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        # 解析时间失败则原样显示
        pass

    # 将传感器数据字典展平为 k=v 展示字符串
    metrics = ", ".join([f"{k}={v}" for k, v in data.items()]) if isinstance(data, dict) else str(data)
    
    return f"设备: {device_id} | 时间: {local_time} | 数据内容: {metrics}"


def main():
    """
    订阅者主函数：连接代理服务器并持续监听指定主题的消息。
    """
    parser = argparse.ArgumentParser(description="MQTT 传感器数据订阅展示端")
    parser.add_argument("--mqtt-host", default="127.0.0.1", help="MQTT 代理服务器域名或 IP")
    parser.add_argument("--mqtt-port", type=int, default=1883, help="MQTT 服务器服务端口")
    parser.add_argument("--topic", default="sensors/telemetry", help="要订阅的传感器数据主题")
    parser.add_argument("--username", default=None, help="MQTT 认证用户名（可选）")
    parser.add_argument("--password", default=None, help="MQTT 认证密码（可选）")
    parser.add_argument("--qos", type=int, default=1, choices=[0, 1, 2], help="订阅时请求的 QoS 等级")
    args = parser.parse_args()

    # 初始化 MQTT 客户端（API 版本 2），设置固定的 Client ID 避免重复连接
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="sub-dashboard-viewer")
    if args.username:
        client.username_pw_set(args.username, args.password)

    # 当成功连接到 MQTT 服务器时的回调函数
    def on_connect(c, userdata, flags, reason_code, properties):
        print(f"[MQTT] 连接服务器成功: {reason_code}")
        # 连接后立即订阅主题
        c.subscribe(args.topic, qos=args.qos)
        print(f"[SUB ] 正在监听主题: {args.topic}")

    # 当收到来自服务器的消息时的回调函数
    def on_message(c, userdata, msg):
        # 解码收到的负载内容
        raw = msg.payload.decode("utf-8", errors="ignore")
        try:
            # 尝试作为 JSON 数据解析
            payload = json.loads(raw)
            print(f"[数据] {format_message(payload)}")
        except json.JSONDecodeError:
            # 如果不是 JSON 格式，则打印原始信息
            print(f"[原始] 主题={msg.topic} 负载={raw}")

    # 当连接断开时的回调函数
    def on_disconnect(c, userdata, disconnect_flags, reason_code, properties):
        print(f"[MQTT] 连接已尝试断开或丢失，状态码: {reason_code}")

    # 配置回调函数
    client.on_connect = on_connect
    client.on_message = on_message
    client.on_disconnect = on_disconnect

    print(f"[INFO] 正在尝试连接至 MQTT 服务器: {args.mqtt_host}:{args.mqtt_port}")
    client.connect(args.mqtt_host, args.mqtt_port, keepalive=60)

    # 阻塞式运行循环，直到通过 Ctrl+C 手动停止
    try:
        client.loop_forever()
    except KeyboardInterrupt:
        print("\n[INFO] 已接收到停止指令（Ctrl+C），正在关闭连接并退出程序...")
    finally:
        client.disconnect()


if __name__ == "__main__":
    main()
