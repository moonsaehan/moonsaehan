"""99%가 틀리는 상식 퀴즈 - 유튜브 쇼츠(1080x1920, 30fps) 생성기.

외부 영상/음원 없이 전부 직접 생성(저작권 걱정 없음).
실행: python3 make_short.py  ->  out/quiz_short.mp4
"""
import math
import os
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
FONT = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"

QUIZ = [
    {
        "q": "바나나는\n'베리(장과)'다?",
        "opts": ["O", "X"],
        "a": 0,
        "why": "식물학적으로 바나나는 장과!\n오히려 딸기는 베리가 아님",
    },
    {
        "q": "문어의 심장은\n몇 개일까?",
        "opts": ["1개", "2개", "3개"],
        "a": 2,
        "why": "심장 3개!\n피는 구리 성분 때문에 파란색",
    },
    {
        "q": "바닥부터 꼭대기까지\n가장 '긴' 산은?",
        "opts": ["에베레스트", "마우나케아", "K2"],
        "a": 1,
        "why": "하와이 마우나케아\n해저 바닥부터 약 10,000m!",
    },
    {
        "q": "번개는 같은 곳에\n두 번 떨어지지 않는다?",
        "opts": ["O", "X"],
        "a": 1,
        "why": "완전 거짓!\n엠파이어 스테이트 빌딩은\n1년에 20번 넘게 맞음",
    },
    {
        "q": "사람 몸에서\n가장 큰 장기는?",
        "opts": ["간", "피부", "폐"],
        "a": 1,
        "why": "정답은 피부!\n성인 기준 약 2m², 몸무게의 약 16%",
    },
]

# ---- 타임라인(초) ----
INTRO = 3.0
Q_SHOW, Q_COUNT, Q_ANS = 2.0, 3.0, 3.5
Q_LEN = Q_SHOW + Q_COUNT + Q_ANS
OUTRO = 3.5
TOTAL = INTRO + Q_LEN * len(QUIZ) + OUTRO

_fonts = {}


def font(size):
    if size not in _fonts:
        _fonts[size] = ImageFont.truetype(FONT, size)
    return _fonts[size]


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def pop(t):
    """0→1 구간에서 살짝 튀어나오는 스케일."""
    t = max(0.0, min(1.0, t))
    return 1 + 0.25 * math.sin(t * math.pi) * (1 - t)


def make_bg(top, bottom):
    g = np.linspace(0, 1, H)[:, None, None]
    arr = (np.array(top) * (1 - g) + np.array(bottom) * g).astype(np.uint8)
    arr = np.repeat(arr, W, axis=1)
    return Image.fromarray(arr, "RGB")


BG = make_bg((24, 16, 64), (8, 6, 24))


def text_center(draw, cx, cy, txt, size, fill, stroke=8, stroke_fill=(0, 0, 0), spacing=18):
    f = font(size)
    bbox = draw.multiline_textbbox((0, 0), txt, font=f, spacing=spacing, align="center",
                                   stroke_width=stroke)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.multiline_text((cx - w / 2 - bbox[0], cy - h / 2 - bbox[1]), txt, font=f, fill=fill,
                        spacing=spacing, align="center", stroke_width=stroke,
                        stroke_fill=stroke_fill)


def scaled_text_layer(txt, size, fill, scale, cx, cy, base, stroke=10):
    """텍스트를 별도 레이어에 그려 scale만큼 확대 후 합성(팝 애니메이션)."""
    s = max(1, int(size * scale))
    d = ImageDraw.Draw(base)
    text_center(d, cx, cy, txt, s, fill, stroke=stroke)


def draw_sparkles(img, t):
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(7)
    for _ in range(40):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        sp = rng.uniform(20, 60)
        y = (y - t * sp) % H
        r = rng.uniform(2, 5) * (0.6 + 0.4 * math.sin(t * 3 + x))
        d.ellipse((x - r, y - r, x + r, y + r), fill=(120, 110, 255))


def header(d, t):
    # 상단 고정 타이틀 바
    d.rounded_rectangle((60, 150, W - 60, 330), radius=40, fill=(255, 214, 0))
    text_center(d, W / 2, 240, "99%가 틀리는 상식 퀴즈", 76, (20, 10, 40), stroke=0)
    # 진행 바
    p = min(1.0, t / TOTAL)
    d.rounded_rectangle((60, 360, W - 60, 380), radius=10, fill=(60, 50, 110))
    d.rounded_rectangle((60, 360, 60 + (W - 120) * p, 380), radius=10, fill=(255, 80, 120))


def frame_intro(t):
    img = BG.copy()
    draw_sparkles(img, t)
    d = ImageDraw.Draw(img)
    header(d, t)
    s = pop(t / 0.6)
    text_center(d, W / 2, 820, "5문제 다 맞추면", int(90 * s), (255, 255, 255))
    if t > 0.7:
        s2 = pop((t - 0.7) / 0.6)
        text_center(d, W / 2, 1000, "상위 1%", int(200 * s2), (255, 214, 0), stroke=14)
    if t > 1.5:
        text_center(d, W / 2, 1250, "끝까지 보고 몇 개 맞췄는지\n댓글로 남겨줘!",
                    58, (210, 210, 255), stroke=6)
    return img


def option_boxes(d, q, reveal_t, show_t):
    n = len(q["opts"])
    top = 1080
    bh = 150
    gap = 34
    for i, opt in enumerate(q["opts"]):
        appear = ease_out((show_t - 0.25 - i * 0.15) / 0.4)
        if appear <= 0:
            continue
        x0 = 120 + (1 - appear) * -300
        y0 = top + i * (bh + gap)
        fill, txt_fill = (255, 255, 255), (30, 20, 60)
        if reveal_t is not None:
            if i == q["a"]:
                k = pop(reveal_t / 0.5)
                fill, txt_fill = (40, 210, 110), (255, 255, 255)
                grow = (k - 1) * 60
                d.rounded_rectangle((x0 - grow, y0 - grow / 2, x0 + W - 240 + grow, y0 + bh + grow / 2),
                                    radius=36, fill=fill)
                text_center(d, x0 + (W - 240) / 2, y0 + bh / 2, opt + "  정답!",
                            70, txt_fill, stroke=0)
                continue
            fill, txt_fill = (90, 80, 130), (170, 160, 200)
        d.rounded_rectangle((x0, y0, x0 + W - 240, y0 + bh), radius=36, fill=fill)
        label = "ABC"[i] if n > 2 else ""
        text_center(d, x0 + (W - 240) / 2, y0 + bh / 2, (f"{label}. " if label else "") + opt, 70,
                    txt_fill, stroke=0)


def frame_question(idx, t):
    q = QUIZ[idx]
    img = BG.copy()
    draw_sparkles(img, t + idx * 10)
    d = ImageDraw.Draw(img)
    header(d, INTRO + idx * Q_LEN + t)

    # 문제 번호 배지
    s = pop(t / 0.5)
    text_center(d, W / 2, 520, f"Q{idx + 1}.", int(110 * s), (255, 80, 120), stroke=10)
    text_center(d, W / 2, 790, q["q"], 92, (255, 255, 255), stroke=10)

    reveal_t = t - Q_SHOW - Q_COUNT if t >= Q_SHOW + Q_COUNT else None
    option_boxes(d, q, reveal_t, t)

    # 카운트다운 원
    cy = 1650
    if Q_SHOW <= t < Q_SHOW + Q_COUNT:
        ct = t - Q_SHOW
        remain = Q_COUNT - ct
        num = int(math.ceil(remain))
        frac = remain - math.floor(remain) if remain % 1 else 1.0
        r = 110
        d.ellipse((W / 2 - r, cy - r, W / 2 + r, cy + r), fill=(40, 30, 90))
        d.arc((W / 2 - r, cy - r, W / 2 + r, cy + r), start=-90, end=-90 + 360 * (remain / Q_COUNT),
              fill=(255, 214, 0), width=18)
        text_center(d, W / 2, cy, str(num), int(120 * (1 + 0.2 * frac)), (255, 255, 255), stroke=6)
    elif reveal_t is not None and reveal_t > 0.6:
        a = ease_out((reveal_t - 0.6) / 0.4)
        y = cy + (1 - a) * 80
        text_center(d, W / 2, y, q["why"], 56, (255, 240, 180), stroke=6)
    elif t < Q_SHOW:
        text_center(d, W / 2, cy, "생각해봐!", 64, (200, 200, 255), stroke=6)
    return img


def frame_outro(t):
    img = BG.copy()
    draw_sparkles(img, t + 99)
    d = ImageDraw.Draw(img)
    header(d, TOTAL - OUTRO + t)
    s = pop(t / 0.6)
    text_center(d, W / 2, 800, "몇 개 맞췄어?", int(120 * s), (255, 255, 255), stroke=12)
    if t > 0.6:
        s2 = pop((t - 0.6) / 0.6)
        text_center(d, W / 2, 1020, "댓글로 점수 인증!", int(90 * s2), (255, 214, 0), stroke=10)
    if t > 1.4:
        a = ease_out((t - 1.4) / 0.5)
        d.rounded_rectangle((200, 1260, W - 200, 1420), radius=80,
                            fill=(int(255 * a), int(40 * a), int(60 * a)))
        text_center(d, W / 2, 1340, "구독하고 다음 퀴즈", 66, (255, 255, 255),
                    stroke=0)
    return img


def frame_at(t):
    if t < INTRO:
        return frame_intro(t)
    t2 = t - INTRO
    idx = int(t2 // Q_LEN)
    if idx < len(QUIZ):
        return frame_question(idx, t2 - idx * Q_LEN)
    return frame_outro(t2 - Q_LEN * len(QUIZ))


# ---------------- 오디오 ----------------
SR = 44100


def tone(freq, dur, vol=0.5, decay=8.0, kind="sine"):
    n = int(SR * dur)
    tt = np.arange(n) / SR
    if kind == "square":
        w = np.sign(np.sin(2 * np.pi * freq * tt))
    else:
        w = np.sin(2 * np.pi * freq * tt)
    return w * vol * np.exp(-decay * tt)


def add(buf, sig, at):
    i = int(at * SR)
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i]


def build_audio(path):
    n = int(SR * TOTAL)
    buf = np.zeros(n)
    # 배경 비트: 120BPM 킥 + 하이햇 + 베이스 아르페지오
    beat = 0.5
    bass = [55, 55, 65.4, 49]
    k = 0
    tt = 0.0
    while tt < TOTAL:
        kick_t = np.arange(int(SR * 0.25)) / SR
        kick = np.sin(2 * np.pi * (50 + 100 * np.exp(-30 * kick_t)) * kick_t) * np.exp(-12 * kick_t)
        add(buf, kick * 0.55, tt)
        hat = np.random.default_rng(k).uniform(-1, 1, int(SR * 0.04)) * np.exp(
            -80 * np.arange(int(SR * 0.04)) / SR)
        add(buf, hat * 0.08, tt + beat / 2)
        add(buf, tone(bass[(k // 2) % 4] * 2, beat * 0.9, 0.12, 3, "square"), tt)
        k += 1
        tt += beat
    # 효과음
    add(buf, tone(880, 0.25, 0.4) + 0, 0.0)
    for i in range(len(QUIZ)):
        base = INTRO + i * Q_LEN
        add(buf, tone(660, 0.2, 0.35), base)  # 문제 등장
        for c in range(int(Q_COUNT)):
            add(buf, tone(1200, 0.08, 0.35, 30), base + Q_SHOW + c)  # 틱
        r = base + Q_SHOW + Q_COUNT
        for j, f in enumerate([784, 988, 1319]):  # 정답 딩동댕
            add(buf, tone(f, 0.35, 0.35, 6), r + j * 0.09)
    add(buf, tone(523, 0.3, 0.3), TOTAL - OUTRO)
    add(buf, tone(784, 0.5, 0.3), TOTAL - OUTRO + 0.15)
    # 페이드아웃 & 정규화
    fade = int(SR * 0.8)
    buf[-fade:] *= np.linspace(1, 0, fade)
    buf = buf / max(1e-6, np.abs(buf).max()) * 0.85
    pcm = (buf * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def main():
    os.makedirs(OUT, exist_ok=True)
    wav = os.path.join(OUT, "audio.wav")
    mp4 = os.path.join(OUT, "quiz_short.mp4")
    build_audio(wav)
    nframes = int(TOTAL * FPS)
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav,
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", mp4],
        stdin=subprocess.PIPE)
    for f in range(nframes):
        proc.stdin.write(frame_at(f / FPS).tobytes())
    proc.stdin.close()
    proc.wait()
    # 썸네일용 스틸
    frame_at(INTRO + Q_SHOW + Q_COUNT + 1.5).save(os.path.join(OUT, "thumb.png"))
    frame_at(1.8).save(os.path.join(OUT, "cover.png"))
    os.remove(wav)
    print(f"done: {mp4} ({TOTAL:.1f}s)")


if __name__ == "__main__":
    main()
