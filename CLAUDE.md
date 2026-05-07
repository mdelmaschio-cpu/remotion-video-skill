# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Repository Is

This is a **Claude Code Skill** for creating programmatic videos using the [Remotion](https://remotion.dev) framework. The repository contains skill documentation and templates — it is not itself a Remotion project. When the skill is triggered, Claude generates a new Remotion project in the user's working directory.

**Skill trigger keywords** (from `SKILL.md`): "用代码做视频", "编程视频", "React 视频", "Remotion", "/remotion-video"

## Repository Structure

```
remotion-video-skill/
├── SKILL.md                          # Core skill instructions for Claude (42KB)
├── templates/audioConfig.ts          # Template for scene timing config
└── scripts/
    ├── generate_audio_minimax.py     # MiniMax TTS generation (paid, recommended)
    └── generate_audio_edge.py        # Edge TTS generation (free fallback)
```

`SKILL.md` is the authoritative source of truth for all Remotion patterns, gotchas, and architectural decisions. Read it before making changes.

## Installing the Skill

```bash
cp -r remotion-video-skill ~/.claude/skills/remotion-video
```

## Generated Project Commands

When this skill creates a Remotion project, the standard commands inside that project are:

```bash
npm run dev          # Start Remotion Studio (hot-reload preview)
npx remotion render MyVideo out/video.mp4   # Render to MP4
npx remotion render --codec=h264 --crf=18 MyVideo out/video.mp4  # High quality

# TTS audio generation (run inside the video project)
python scripts/generate_audio_minimax.py    # MiniMax (needs env vars)
python scripts/generate_audio_edge.py       # Edge TTS (free, no config)
```

**Prerequisites for generated projects**: Node.js 18+, Python 3.8+, ffmpeg/ffprobe

## Generated Project Architecture

### Core Pattern: Audio-Driven Scene Architecture

```
Script text → TTS generation → audioConfig.ts → Scene components → Video render
```

`audioConfig.ts` is the **single source of truth** for audio-visual synchronization:
- Each scene's `durationInFrames` is derived from the TTS audio duration × 30fps
- `TOTAL_FRAMES` drives the `<Composition>` duration in `Root.tsx`
- `getSceneStart(i)` computes cumulative frame offset for each scene

### Key File Roles in Generated Projects

| File | Role |
|------|------|
| `src/Root.tsx` | Registers `<Composition>` with `durationInFrames={TOTAL_FRAMES}` |
| `src/audioConfig.ts` | Scene metadata, frame counts, start offsets — auto-updated by TTS scripts |
| `src/scenes/` | One component per scene; `useCurrentFrame()` resets to 0 within each `<Sequence>` |
| `public/audio/` | MP3 files named `{scene-id}.mp3` |
| `scripts/generate_audio_minimax.py` | Copies of the template script, scene text filled in |

### TTS Selection Logic

```
1. Check MINIMAX_API_KEY + MINIMAX_VOICE_ID env vars
2. If set → use MiniMax (api.minimax.io for international, api.minimaxi.com for China)
3. If not set → fall back to Edge TTS (zh-CN-YunyangNeural default)
```

MiniMax generates audio from `api.minimax.io/v1/t2a_v2` and returns hex-encoded audio in `result["data"]["audio"]`. Edge TTS uses the `edge_tts` Python package asynchronously.

Both scripts call `ffprobe` to measure exact audio duration and compute frame counts.

## Critical Gotchas (from SKILL.md)

### Python Generating TypeScript

Never use `\n` inside an f-string when writing TypeScript files — it produces a literal `\n` string:

```python
# ❌ Produces literal \n characters in the .ts file
content = f'[{",\\n".join(items)}]'

# ✅ Join outside the f-string first
scenes_content = ",\n".join(items)
content = f'''[
{scenes_content}
]'''
```

### 3D Camera — No Interpolation Loops

```python
# ❌ Never converges → perpetual jitter
camera.position.z += (target - camera.position.z) * 0.05

# ✅ Use spring() or set directly
camera.position.set(x, y, z)
camera.lookAt(0, 0, 0)
```

### Grid/Image Coordinate Mapping

`row` → y-axis (must be flipped), `col` → x-axis. Getting this backwards rotates displayed images 90°:

```tsx
// ✅ Correct mapping
const x = (col - size/2 + 0.5) * cellSize;
const y = ((size - 1 - row) - size/2 + 0.5) * cellSize;
```

### Progress Variables Must Be Clamped

```tsx
// ❌ Can reach 5000%+ when scene outlasts expected duration
const progress = frame > start ? (frame - start) / duration : 0;

// ✅ Always clamp
const progress = frame > start ? Math.min(1, (frame - start) / duration) : 0;
```

### WebGL Context Limit with 3D Scenes

Multiple simultaneous `<ThreeCanvas>` instances exceed browser WebGL limits. Use conditional rendering so only one 3D scene exists at a time:

```tsx
{sceneIndex === 0 && <Scene01 />}
{sceneIndex === 1 && <Scene02 />}
```

For rendering, set `gl: "angle"` in `remotion.config.ts` or pass `--gl=angle` to the CLI.

### MiniMax API Domain

`api.minimax.chat` is **wrong** and returns "invalid api key". Use:
- International: `api.minimax.io`
- China: `api.minimaxi.com`

### `useCurrentFrame()` Inside `<Sequence>`

Frame resets to 0 at the start of each `<Sequence>`. Scene components animate from frame 0, not the global timeline position.

## MiniMax TTS Script Behavior

The script (`scripts/generate_audio_minimax.py`) supports **resumable generation**: it checks for existing non-empty `.mp3` files and skips them. After all scenes complete, it writes a new `src/audioConfig.ts` using the actual measured durations. Run it in the foreground — background execution hides progress output.

Required env vars: `MINIMAX_API_KEY`, `MINIMAX_VOICE_ID`
