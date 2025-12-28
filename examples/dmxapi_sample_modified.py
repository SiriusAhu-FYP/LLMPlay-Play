import base64
import json
import time
import os
import io
import requests
from PIL import Image

import os
# ============================================================================
# 配置区域 (按需修改)
# ============================================================================
# 重要：不要在此处硬编码API密钥！
# 推荐方式：从环境变量读取
API_KEY = os.getenv("DMXAPI_API_KEY", "${DMXAPI_API_KEY}") 
BASE_URL = "https://www.dmxapi.cn/v1"
MODEL_NAME = "gpt-5.2"

# 极速图片处理配置
MAX_DIMENSION = 1536      # 略微降低最大分辨率（AI 依然看得清）
TARGET_QUALITY = 60       # 直接设定一个较低但够用的质量，避免循环尝试
RESIZE_FILTER = Image.Resampling.BILINEAR # 速度最快的缩放算法

# ============================================================================
# 极速图片处理器
# ============================================================================
def process_image_fast(image_path):
    if not os.path.exists(image_path):
        raise FileNotFoundError(f"未找到图片: {image_path}")

    t_start = time.time()
    
    with Image.open(image_path) as img:
        # 1. 强制转 RGB (最快速度处理格式兼容)
        if img.mode != 'RGB':
            img = img.convert('RGB')
        
        width, height = img.size
        
        # 2. 快速缩放 (仅当图片过大时)
        if max(width, height) > MAX_DIMENSION:
            ratio = MAX_DIMENSION / max(width, height)
            new_size = (int(width * ratio), int(height * ratio))
            # BILINEAR 比 LANCZOS 快很多，且对于 AI 识别来说足够清晰
            img = img.resize(new_size, resample=RESIZE_FILTER)
        
        # 3. 直接保存为 JPEG，不进行循环试探，一步到位
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=TARGET_QUALITY, optimize=True)
        
        # 4. 转 Base64
        img_str = base64.b64encode(buffer.getvalue()).decode('utf-8')
        
        t_end = time.time()
        print(f"⚡ 图片处理耗时: {(t_end - t_start) * 1000:.1f}ms | 大小: {len(img_str)/1024:.1f}KB")
        return f"data:image/jpeg;base64,{img_str}"

# ============================================================================
# 流式聊天主逻辑
# ============================================================================
def chat_stream(image_path):
    # 1. 准备图片
    try:
        base64_image = process_image_fast(image_path)
    except Exception as e:
        print(f"图片处理失败: {e}")
        return

    # 2. 准备请求数据
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {API_KEY}"
    }

    payload = {
        "model": MODEL_NAME,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "请详细描述这张图片的内容，给出下一步建议。"},
                    {"type": "image_url", "image_url": {"url": base64_image}}
                ]
            }
        ],
        "temperature": 0.5,
        "stream": True  # <--- 关键！开启流式传输
    }

    print("-" * 50)
    print("🚀 正在请求 API (流式模式)...")
    
    t0 = time.time()
    first_token_received = False

    try:
        # 3. 发起请求 (stream=True)
        with requests.post(f"{BASE_URL}/chat/completions", headers=headers, json=payload, stream=True) as response:
            if response.status_code != 200:
                print(f"\n❌ 请求错误: {response.status_code}")
                print(response.text)
                return

            print("🤖 AI 回复: ", end="", flush=True)

            # 4. 实时解析流式数据
            for line in response.iter_lines():
                if line:
                    decoded_line = line.decode('utf-8')
                    if decoded_line.startswith("data: "):
                        json_str = decoded_line[6:] # 去掉 'data: ' 前缀
                        
                        if json_str == "[DONE]":
                            break
                        
                        try:
                            chunk = json.loads(json_str)
                            # 提取内容增量
                            content = chunk['choices'][0]['delta'].get('content', '')
                            
                            if content:
                                # 收到第一个字时，计算首字延迟
                                if not first_token_received:
                                    t1 = time.time()
                                    print(f"\n[首字延迟: {(t1 - t0):.2f}s]\n", end="")
                                    first_token_received = True
                                
                                # 实时打印，不换行，flush=True 强制刷新缓冲区
                                print(content, end="", flush=True)
                                
                        except json.JSONDecodeError:
                            continue
                            
    except Exception as e:
        print(f"\n\n❌ 连接中断: {e}")

    print("\n" + "-" * 50)

# ============================================================================
# 入口
# ============================================================================
if __name__ == "__main__":
    # 生成测试图（如果不存在）
    img_name = "test_image.png"
    if not os.path.exists(img_name):
        from PIL import ImageDraw
        img = Image.new('RGB', (3000, 3000), color='blue')
        ImageDraw.Draw(img).text((50,50), "Fast Test", fill=(255,255,255))
        img.save(img_name)

    chat_stream(img_name)