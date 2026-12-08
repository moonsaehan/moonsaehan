"""만약 태양이 갑자기 사라진다면? - 시간 순서 스토리형 유튜브 쇼츠.

영상: NASA 퍼블릭 도메인 클립(../space_facts/CREDITS.md와 동일한 원본), 음악/효과음: 직접 합성.
실행: python3 make_short.py <클립폴더>  ->  out/sun_disappears.mp4
"""
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
FONT = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"
SEG, OUTRO = 6.0, 3.5

# dim=(시작 밝기, 끝 밝기, 변화 시작 초, 변화 끝 초), tint=RGB 곱, temp=(시작°C, 끝°C)
SCENES = [
    dict(file="sun.mp4", start=24.0, clock=None,
         head="만약 태양이", big="지금 사라진다면?", sub=None, dim=(1, 0, 4.3, 5.6)),
    dict(file="earth.mp4", start=1680.0, clock="0초 ~ 8분 20초",
         head="처음 8분 동안은", big="아무도\n눈치채지 못한다", sub="햇빛도 중력도 지구까지 오는 데 8분 20초"),
    dict(file="earth.mp4", start=1688.0, clock="8분 20초",
         head="그리고 갑자기", big="온 세상이\n밤이 된다", sub="지구 어디서나 하늘이 깜깜해짐", dim=(1, 0.07, 0.4, 1.4)),
    dict(file="moon.mp4", start=0.0, fit=True, clock="8분 20초",
         head="같은 순간", big="달도\n사라진다", sub="달빛은 햇빛이 반사된 빛이라서", dim=(1, 0, 2.0, 3.0)),
    dict(file="earth.mp4", start=300.0, speed=2.0, clock="8분 20초",
         head="붙잡던 중력이 사라져", big="지구가 궤도를\n벗어난다", sub="우주를 향해 일직선으로 날아감",
         dim=(0.35, 0.35, 0, 1), tint=(0.6, 0.75, 1.15)),
    dict(file="earth.mp4", start=2400.0, clock="1주일 뒤",
         head="지구 평균 기온", big="영하 18도", sub="광합성이 멈춰 식물이 시들기 시작 (과학자 추정)",
         dim=(0.3, 0.3, 0, 1), tint=(0.55, 0.75, 1.25), temp=(15, -18)),
    dict(file="earth.mp4", start=2500.0, clock="1년 뒤",
         head="영하 73도까지 떨어지고", big="바다 표면이\n꽁꽁 언다", sub="두꺼운 얼음 아래 깊은 바다는 오래 버팀",
         dim=(0.22, 0.22, 0, 1), tint=(0.5, 0.7, 1.3), temp=(-18, -73)),
    dict(file="earth.mp4", start=2600.0, clock="그 후",
         head="하지만 끝은 아니다", big="깊은 바닷속 생물은\n살아남는다", sub="태양 대신 지구 내부의 열로 사는 미생물",
         dim=(0.18, 0.18, 0, 1), tint=(1.3, 0.7, 0.45)),
]
TOTAL = SEG * len(SCENES) + OUTRO

_fonts = {}


def font(size):
    if size not in _fonts:
        _fonts[size] = ImageFont.truetype(FONT, size)
    return _fonts[size]


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def pop(t):
    t = max(0.0, min(1.0, t))
    return 1 + 0.25 * math.sin(t * math.pi) * (1 - t)


def text_center(d, cx, cy, txt, size, fill, stroke=8, spacing=16):
    while True:  # 화면 폭을 넘으면 자동 축소
        f = font(size)
        b = d.multiline_textbbox((0, 0), txt, font=f, spacing=spacing, align="center", stroke_width=stroke)
        w, h = b[2] - b[0], b[3] - b[1]
        if w <= W - 100 or size <= 20:
            break
        size -= 2
    d.multiline_text((cx - w / 2 - b[0], cy - h / 2 - b[1]), txt, font=f, fill=fill, spacing=spacing,
                     align="center", stroke_width=stroke, stroke_fill=(0, 0, 0))


def read_clip(path, start, speed, seconds, fit=False):
    if fit:
        size = f"scale={int(W * 1.5)}:-2,crop={W}:ih,pad={W}:{H}:0:(oh-ih)/2-200"
    else:
        size = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
    vf = f"setpts=PTS/{speed},fps={FPS},{size},format=rgb24"
    cmd = ["ffmpeg", "-loglevel", "error", "-stream_loop", "-1", "-ss", str(start), "-i", path,
           "-t", str(seconds), "-vf", vf, "-an", "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (W * H * 3)
    return np.frombuffer(raw, np.uint8)[: n * W * H * 3].reshape(n, H, W, 3)


_g = np.ones((H, 1, 1), np.float32)
_g[:700, 0, 0] = np.linspace(0.35, 1, 700)
_g[1200:, 0, 0] = np.linspace(1, 0.3, H - 1200)
SHADE = _g


def scene_frame(frame, sc, idx, t):
    a0, a1, t0, t1 = sc.get("dim", (1, 1, 0, 1))
    k = a0 + (a1 - a0) * max(0.0, min(1.0, (t - t0) / max(1e-6, t1 - t0)))
    arr = frame.astype(np.float32) * SHADE * k
    if "tint" in sc:
        gray = arr.mean(axis=2, keepdims=True)
        arr = (0.4 * arr + 0.6 * gray) * np.array(sc["tint"], np.float32)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    zoom = 1 + 0.05 * (t / SEG)
    cw, ch = W / zoom, H / zoom
    img = img.crop(((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2)).resize((W, H))
    d = ImageDraw.Draw(img)

    # 상단 타이틀 + 진행바
    d.rounded_rectangle((60, 150, W - 60, 320), radius=40, fill=(255, 214, 0))
    text_center(d, W / 2, 235, "만약 태양이 사라진다면?", 74, (20, 10, 40), stroke=0)
    p = (idx * SEG + t) / TOTAL
    d.rounded_rectangle((60, 350, W - 60, 368), radius=9, fill=(90, 90, 110))
    d.rounded_rectangle((60, 350, 60 + (W - 120) * p, 368), radius=9, fill=(255, 80, 120))

    # 경과 시간 배지
    if sc["clock"]:
        s = pop(t / 0.5)
        f = font(int(64 * s))
        b = d.textbbox((0, 0), sc["clock"], font=f)
        bw = b[2] - b[0] + 80
        d.rounded_rectangle((W / 2 - bw / 2, 450, W / 2 + bw / 2, 560), radius=55, fill=(255, 60, 80))
        text_center(d, W / 2, 505, sc["clock"], int(64 * s), (255, 255, 255), stroke=0)

    # 온도계 연출
    if "temp" in sc:
        a, b2 = sc["temp"]
        cur = a + (b2 - a) * ease_out((t - 0.3) / 2.5)
        text_center(d, W / 2, 860, f"{cur:+.0f}°C".replace("+", ""), 210, (140, 210, 255), stroke=12)
        frac = (cur + 80) / 100
        d.rounded_rectangle((240, 1010, W - 240, 1050), radius=20, fill=(40, 40, 60))
        d.rounded_rectangle((240, 1010, 240 + (W - 480) * max(0.02, frac), 1050), radius=20,
                            fill=(140, 210, 255))

    a = ease_out(t / 0.4)
    text_center(d, W / 2, 1290 + (1 - a) * 60, sc["head"], 66, (255, 255, 255), stroke=8)
    if t > 0.5:
        s2 = pop((t - 0.5) / 0.6)
        text_center(d, W / 2, 1480, sc["big"], int(104 * s2), (255, 214, 0), stroke=12)
    if sc["sub"] and t > 2.0:
        a3 = ease_out((t - 2.0) / 0.5)
        text_center(d, W / 2, 1700 + (1 - a3) * 40, sc["sub"], 48, (230, 230, 255), stroke=6)
    text_center(d, W / 2, 1860, "Footage: NASA (Public Domain)", 26, (200, 200, 200), stroke=3)
    return img


def outro(t):
    img = Image.new("RGB", (W, H), (5, 5, 12))
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(3)
    for _ in range(150):  # 별
        x, y, r = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(1, 3)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(200, 200, 230))
    s = pop(t / 0.6)
    text_center(d, W / 2, 780, "다음 '만약에'는\n뭐가 궁금해?", int(100 * s), (255, 255, 255), stroke=12)
    if t > 0.6:
        s2 = pop((t - 0.6) / 0.6)
        text_center(d, W / 2, 1040, "댓글로 알려줘!", int(90 * s2), (255, 214, 0), stroke=10)
    if t > 1.4:
        a = ease_out((t - 1.4) / 0.5)
        d.rounded_rectangle((180, 1250, W - 180, 1410), radius=80, fill=(int(255 * a), int(40 * a), int(60 * a)))
        text_center(d, W / 2, 1330, "구독하고 다음 편 보기", 62, (255, 255, 255), stroke=0)
    return img


# ---------------- 오디오: 긴장감 드론 + 시계 초침 + 소멸 임팩트 ----------------
SR = 44100


def build_audio(path):
    n = int(SR * TOTAL)
    tt = np.arange(n) / SR
    # 낮은 드론(시간이 지날수록 낮아지고 차가워짐)
    base = 55 * (1 - 0.25 * tt / TOTAL)
    phase = 2 * np.pi * np.cumsum(base) / SR
    buf = 0.18 * np.sin(phase) + 0.08 * np.sin(phase * 1.5) + 0.05 * np.sin(phase * 2.01)
    buf *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.15 * tt) ** 2
    # 첫 장면: 밝은 패드 → 태양 소멸 순간 뚝 끊김
    sun_end = SCENES[0]["dim"][2]
    pad = sum(np.sin(2 * np.pi * f * tt) for f in (220, 277.2, 329.6, 440)) * 0.05
    buf += pad * (tt < sun_end) * np.minimum(1, tt / 0.5)
    # 소멸 임팩트
    i = int(sun_end * SR)
    bt = np.arange(int(2.0 * SR)) / SR
    boom = np.sin(2 * np.pi * (30 + 120 * np.exp(-10 * bt)) * bt) * np.exp(-2.5 * bt)
    noise = np.random.default_rng(1).uniform(-1, 1, len(bt)) * np.exp(-4 * bt)
    buf[i:i + len(bt)] += (0.9 * boom + 0.25 * noise)[: n - i]
    # 시계 초침(2번째 장면부터)
    for k in range(int(SEG * SR), int(SEG * len(SCENES) * SR), SR // 2):
        m = int(0.03 * SR)
        click = np.random.default_rng(k).uniform(-1, 1, m) * np.exp(-200 * np.arange(m) / SR)
        buf[k:k + m] += 0.18 * click
    # 장면 전환 휙
    for s in range(1, len(SCENES) + 1):
        i = int(s * SEG * SR)
        m = int(0.5 * SR)
        sw = np.random.default_rng(s + 50).uniform(-1, 1, m) * np.sin(np.linspace(0, np.pi, m)) ** 2
        buf[i - m // 2:i + m // 2] += 0.15 * sw[: len(buf[i - m // 2:i + m // 2])]
    fade = SR
    buf[-fade:] *= np.linspace(1, 0, fade)
    buf = buf / np.abs(buf).max() * 0.85
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((buf * 32767).astype(np.int16).tobytes())


def main():
    clipdir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "clips")
    os.makedirs(OUT, exist_ok=True)
    wav, mp4 = os.path.join(OUT, "audio.wav"), os.path.join(OUT, "sun_disappears.mp4")
    build_audio(wav)
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", mp4],
        stdin=subprocess.PIPE)
    nf = int(SEG * FPS)
    for idx, sc in enumerate(SCENES):
        frames = read_clip(os.path.join(clipdir, sc["file"]), sc["start"], sc.get("speed", 1.0), SEG + 0.1,
                           sc.get("fit", False))
        for k in range(nf):
            img = scene_frame(frames[min(k, len(frames) - 1)], sc, idx, k / FPS)
            if k < 5 and idx > 0:  # 전환 시 살짝 어둡게 깜빡
                img = Image.blend(img, Image.new("RGB", (W, H)), 0.5 * (1 - k / 5))
            proc.stdin.write(img.tobytes())
            if idx == 0 and k == int(2.5 * FPS):
                img.save(os.path.join(OUT, "sun_disappears_thumb.png"))
    for k in range(int(OUTRO * FPS)):
        proc.stdin.write(outro(k / FPS).tobytes())
    proc.stdin.close()
    proc.wait()
    os.remove(wav)
    print(f"done: {mp4} ({TOTAL:.1f}s)")


if __name__ == "__main__":
    main()
