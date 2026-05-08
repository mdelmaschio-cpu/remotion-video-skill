#!/usr/bin/env python3
"""
Edge TTS 音频生成脚本（支持断点续作）

特性：
- 免费、无需 API Key
- 支持多种中文语音
- 检测已存在的音频文件，自动跳过
- 自动更新 Remotion 配置文件

用法：
    python scripts/generate_audio_edge.py

依赖：
    pip install edge-tts
"""

import asyncio
import subprocess
from pathlib import Path

try:
    import edge_tts
except ImportError:
    print("❌ 请先安装 edge-tts: pip install edge-tts")
    exit(1)

# 场景配置
SCENES = [
    {"id": "01-intro", "title": "开场", "text": "欢迎观看本期视频..."},
    {"id": "02-main", "title": "主体", "text": "今天我们来讲..."},
]

# 推荐语音
# zh-CN-YunyangNeural - 云扬（专业播音腔，推荐）
# zh-CN-XiaoxiaoNeural - 晓晓（温暖自然）
# zh-CN-YunxiNeural - 云希（阳光少年）
VOICE = "zh-CN-YunyangNeural"

OUTPUT_DIR = Path(__file__).parent.parent / "public" / "audio"
CONFIG_FILE = Path(__file__).parent.parent / "src" / "audioConfig.ts"


def get_audio_duration(file_path: Path) -> float:
    """用 ffprobe 获取音频时长"""
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(file_path)],
        capture_output=True, text=True
    )
    return float(result.stdout.strip()) if result.stdout.strip() else 0


async def generate_audio(scene: dict, output_dir: Path) -> dict:
    """生成单个场景的音频"""
    output_file = output_dir / f"{scene['id']}.mp3"
    communicate = edge_tts.Communicate(scene["text"], VOICE)
    await communicate.save(str(output_file))

    duration = get_audio_duration(output_file)
    frames = round(duration * 30)  # 30fps
    return {"id": scene["id"], "title": scene["title"], "file": f"{scene['id']}.mp3", "duration": duration, "frames": frames}


def update_config(results):
    """更新 audioConfig.ts - 注意：必须用真正的换行符，不能用字符串 \\n"""
    scenes_lines = []
    for r in results:
        scene_block = f'''  {{
    id: "{r['id']}",
    title: "{r['title']}",
    durationInFrames: {r['frames']},
    audioFile: "{r['file']}",
  }}'''
        scenes_lines.append(scene_block)

    scenes_content = ",\n".join(scenes_lines)

    content = f'''// 场景配置（Edge TTS 生成）
// 自动生成，请勿手动修改

export interface SceneConfig {{
  id: string;
  title: string;
  durationInFrames: number;
  audioFile: string;
}}

export const SCENES: SceneConfig[] = [
{scenes_content},
];

// 计算场景起始帧
export function getSceneStart(sceneIndex: number): number {{
  return SCENES.slice(0, sceneIndex).reduce((sum, s) => sum + s.durationInFrames, 0);
}}

// 总帧数（加上片头片尾缓冲）
export const TOTAL_FRAMES = SCENES.reduce((sum, s) => sum + s.durationInFrames, 0) + 60;

// 帧率
export const FPS = 30;
'''
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(content)


async def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"🎙️  Edge TTS (Voice: {VOICE})")
    print(f"📁 输出目录: {OUTPUT_DIR}")
    print("=" * 60)

    results = []
    skipped = 0
    generated = 0

    for i, scene in enumerate(SCENES, 1):
        output_file = OUTPUT_DIR / f"{scene['id']}.mp3"
        prefix = f"[{i}/{len(SCENES)}] {scene['id']}"

        # 断点续作：检查文件是否已存在
        if output_file.exists() and output_file.stat().st_size > 0:
            duration = get_audio_duration(output_file)
            frames = round(duration * 30)
            results.append({"id": scene["id"], "title": scene["title"], "file": f"{scene['id']}.mp3", "duration": duration, "frames": frames})
            print(f"{prefix}: ⏭️  已存在，跳过 ({duration:.2f}s)")
            skipped += 1
            continue

        print(f"{prefix}: 生成中...", end=" ", flush=True)
        try:
            result = await generate_audio(scene, OUTPUT_DIR)
            results.append(result)
            print(f"✅ {result['duration']:.2f}s ({result['frames']} frames)")
            generated += 1
        except Exception as e:
            print(f"❌ {e}")
            print("\n⚠️  生成中断，已完成的音频已保存，可重新运行继续")
            return

    print("=" * 60)
    print(f"✅ 完成: {generated} 新生成, {skipped} 跳过")

    # 更新 audioConfig.ts
    update_config(results)
    print(f"📝 audioConfig.ts 已更新")


if __name__ == "__main__":
    asyncio.run(main())
