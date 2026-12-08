"""우주에 대한 소름 돋는 사실 5가지 - 퍼블릭 도메인(NASA) 영상 기반 유튜브 쇼츠.

사용 영상은 전부 NASA Image and Video Library의 퍼블릭 도메인 영상이며 CREDITS.md에 출처를 적어둠.
실행: python3 make_short.py <클립폴더> [ep1|ep2]  ->  out/space_facts.mp4 / out/space_whatif.mp4
클립폴더에는 아래 CLIPS의 file 이름으로 원본 영상이 있어야 함.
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

SEG = 7.0      # 사실 하나당 길이(초)
OUTRO = 3.5

# start: 원본에서 시작 지점(초), speed: 재생 속도(1=원본, 0.5=슬로모션)
FACTS = [
    dict(file="earth.mp4", start=1680.0, speed=1.0,
         head="우주정거장에선", big="하루에 해돋이를\n16번 본다",
         sub="약 90분마다 지구를 한 바퀴 돌기 때문"),
    dict(file="sun.mp4", start=24.0, speed=1.0,
         head="지금 보이는 태양은", big="8분 전의\n모습이다",
         sub="햇빛이 지구까지 오는 데 약 8분 20초"),
    dict(file="earth.mp4", start=300.0, speed=2.0,
         head="우주정거장의 속도는", big="총알보다\n8배 빠르다",
         sub="초속 7.7km, 서울→부산 1분도 안 걸림"),
    dict(file="moon.mp4", start=0.0, speed=1.0, fit=True,
         head="달은 매년", big="3.8cm씩\n멀어지고 있다",
         sub="아폴로가 놓고 온 거울로 측정한 값"),
    dict(file="saturn.mp4", start=29.2, speed=1.0,
         head="거대한 욕조가 있다면", big="토성은\n물에 뜬다",
         sub="평균 밀도가 물보다 낮은 유일한 행성"),
]

# 2편: "만약 ~라면?" 포맷 (같은 NASA 클립 재사용)
WHATIF = [
    dict(file="sun.mp4", start=24.0, speed=1.0,
         head="만약 태양이 갑자기 사라진다면?", big="8분 동안은\n아무도 모른다",
         sub="빛도 중력도 지구까지 약 8분 20초 걸림"),
    dict(file="earth.mp4", start=1680.0, speed=1.0,
         head="만약 우주복 없이 우주에 나가면?", big="약 15초 뒤\n의식을 잃는다",
         sub="NASA 설명: 폭발하지도, 바로 얼지도 않음"),
    dict(file="earth.mp4", start=300.0, speed=1.0,
         head="만약 우주에서 울면?", big="눈물이\n떨어지지 않는다",
         sub="눈에 물방울로 뭉쳐서 따끔거림"),
    dict(file="moon.mp4", start=0.0, speed=1.0, fit=True,
         head="만약 달이 사라진다면?", big="밀물·썰물이\n약 1/3로 준다",
         sub="태양이 만드는 조석만 남기 때문"),
    dict(file="saturn.mp4", start=29.2, speed=1.0,
         head="만약 토성에 착륙하려 하면?", big="착륙할\n땅이 없다",
         sub="대부분 수소·헬륨으로 된 가스 행성"),
]

EPISODES = {
    "ep1": dict(facts=FACTS, title="우주의 소름 돋는 사실 5", out="space_facts.mp4",
                outro1="몇 개 알고 있었어?", outro2="댓글로 알려줘!", badge="#"),
    "ep2": dict(facts=WHATIF, title="우주 만약에 시리즈 #2", out="space_whatif.mp4",
                outro1="제일 소름 돋는 건 몇 번?", outro2="댓글로 알려줘!", badge="IF "),
}
EP = EPISODES["ep1"]
TOTAL = SEG * len(FACTS) + OUTRO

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
    while True:  # 화면 폭(좌우 여백 50px)을 넘으면 글자 크기 자동 축소
        f = font(size)
        b = d.multiline_textbbox((0, 0), txt, font=f, spacing=spacing, align="center", stroke_width=stroke)
        w, h = b[2] - b[0], b[3] - b[1]
        if w <= W - 100 or size <= 20:
            break
        size -= 2
    d.multiline_text((cx - w / 2 - b[0], cy - h / 2 - b[1]), txt, font=f, fill=fill, spacing=spacing,
                     align="center", stroke_width=stroke, stroke_fill=(0, 0, 0))


def read_clip(path, start, speed, seconds, fit=False):
    """ffmpeg로 클립을 1080x1920 세로로 꽉 채워 잘라서(크롭) 프레임 배열로 읽음. 짧으면 루프."""
    if fit:  # 크롭 없이 화면 가운데 크게(작은 천체용)
        size = f"scale={int(W*1.5)}:-2,crop={W}:ih,pad={W}:{H}:0:(oh-ih)/2-200"
    else:
        size = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
    vf = f"setpts=PTS/{speed},fps={FPS},{size},format=rgb24"
    cmd = ["ffmpeg", "-loglevel", "error", "-stream_loop", "-1", "-ss", str(start), "-i", path,
           "-t", str(seconds), "-vf", vf, "-an", "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (W * H * 3)
    return np.frombuffer(raw, np.uint8)[: n * W * H * 3].reshape(n, H, W, 3)


# 가독성용 위/아래 어둡게 그라데이션
_g = np.ones((H, 1, 1), np.float32)
_g[:700, 0, 0] = np.linspace(0.35, 1, 700)
_g[1200:, 0, 0] = np.linspace(1, 0.3, H - 1200)
SHADE = _g


def compose(frame, idx, t, total_t):
    zoom = 1 + 0.06 * (t / SEG)  # 천천히 줌인(켄 번즈)
    img = Image.fromarray((frame * SHADE).astype(np.uint8))
    if zoom > 1:
        cw, ch = W / zoom, H / zoom
        img = img.crop(((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2)).resize((W, H))
    d = ImageDraw.Draw(img)
    f = FACTS[idx]
    # 상단 타이틀 + 진행바
    d.rounded_rectangle((60, 150, W - 60, 320), radius=40, fill=(255, 214, 0))
    text_center(d, W / 2, 235, EP["title"], 74, (20, 10, 40), stroke=0)
    p = total_t / TOTAL
    d.rounded_rectangle((60, 350, W - 60, 368), radius=9, fill=(255, 255, 255, 80))
    d.rounded_rectangle((60, 350, 60 + (W - 120) * p, 368), radius=9, fill=(255, 80, 120))
    # 번호
    s = pop(t / 0.5)
    text_center(d, W / 2, 500, f"{EP['badge']}{idx + 1}", int(110 * s), (255, 80, 120), stroke=10)
    # 본문
    a = ease_out(t / 0.4)
    text_center(d, W / 2, 1300 + (1 - a) * 60, f["head"], 66, (255, 255, 255), stroke=8)
    if t > 0.5:
        s2 = pop((t - 0.5) / 0.6)
        text_center(d, W / 2, 1490, f["big"], int(104 * s2), (255, 214, 0), stroke=12)
    if t > 2.2:
        a3 = ease_out((t - 2.2) / 0.5)
        text_center(d, W / 2, 1700 + (1 - a3) * 40, f["sub"], 48, (230, 230, 255), stroke=6)
    # 출처 표기(작게)
    text_center(d, W / 2, 1860, "Footage: NASA (Public Domain)", 26, (200, 200, 200), stroke=3)
    return img


def outro(last, t):
    img = Image.fromarray((last * 0.35).astype(np.uint8))
    d = ImageDraw.Draw(img)
    s = pop(t / 0.6)
    text_center(d, W / 2, 800, EP["outro1"], int(110 * s), (255, 255, 255), stroke=12)
    if t > 0.6:
        s2 = pop((t - 0.6) / 0.6)
        text_center(d, W / 2, 1010, EP["outro2"], int(90 * s2), (255, 214, 0), stroke=10)
    if t > 1.4:
        a = ease_out((t - 1.4) / 0.5)
        d.rounded_rectangle((180, 1250, W - 180, 1410), radius=80,
                            fill=(int(255 * a), int(40 * a), int(60 * a)))
        text_center(d, W / 2, 1330, "구독하고 다음 편 보기", 62, (255, 255, 255), stroke=0)
    text_center(d, W / 2, 1860, "Footage: NASA (Public Domain)", 26, (200, 200, 200), stroke=3)
    return img


# ---------------- 오디오: 우주 느낌 앰비언트 패드 + 효과음 ----------------
SR = 44100


def build_audio(path):
    n = int(SR * TOTAL)
    tt = np.arange(n) / SR
    buf = np.zeros(n)
    chords = [[110, 164.8, 220, 329.6], [98, 146.8, 196, 293.7],
              [87.3, 130.8, 174.6, 261.6], [98, 146.8, 196, 246.9]]
    clen = SEG
    for k in range(int(math.ceil(TOTAL / clen))):
        i0, i1 = int(k * clen * SR), min(n, int((k + 1) * clen * SR))
        seg_t = tt[i0:i1] - k * clen
        env = np.minimum(1, seg_t / 1.5) * np.minimum(1, (clen - seg_t) / 1.5 + 0.2)
        for f in chords[k % 4]:
            buf[i0:i1] += 0.08 * env * np.sin(2 * np.pi * f * tt[i0:i1] + 0.3 * np.sin(2 * np.pi * 0.2 * tt[i0:i1]))
    # 반짝이는 아르페지오
    notes = [659.3, 784, 987.8, 1318.5, 987.8, 784]
    step = 0.25
    for j in range(int(TOTAL / step)):
        i = int(j * step * SR)
        m = int(0.6 * SR)
        e = np.exp(-6 * np.arange(m) / SR)
        sig = 0.05 * e * np.sin(2 * np.pi * notes[j % len(notes)] * np.arange(m) / SR)
        buf[i:i + m] += sig[: max(0, min(m, n - i))]
    # 장면 전환 '휙' + 임팩트
    for k in range(len(FACTS) + 1):
        i = int(k * SEG * SR)
        m = int(0.5 * SR)
        noise = np.random.default_rng(k).uniform(-1, 1, m) * np.exp(-8 * np.arange(m) / SR)
        buf[i:i + m] += 0.25 * noise[: max(0, min(m, n - i))]
        i2 = int((k * SEG + 0.5) * SR)
        bt = np.arange(int(0.6 * SR)) / SR
        boom = np.sin(2 * np.pi * (40 + 80 * np.exp(-20 * bt)) * bt) * np.exp(-6 * bt)
        buf[i2:i2 + len(boom)] += 0.6 * boom[: max(0, min(len(boom), n - i2))]
    fade = int(SR * 1.0)
    buf[-fade:] *= np.linspace(1, 0, fade)
    buf = buf / max(1e-6, np.abs(buf).max()) * 0.85
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((buf * 32767).astype(np.int16).tobytes())


def main():
    global EP, FACTS
    clipdir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "clips")
    EP = EPISODES[sys.argv[2] if len(sys.argv) > 2 else "ep1"]
    FACTS = EP["facts"]
    os.makedirs(OUT, exist_ok=True)
    wav = os.path.join(OUT, "audio.wav")
    mp4 = os.path.join(OUT, EP["out"])
    build_audio(wav)
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", mp4],
        stdin=subprocess.PIPE)
    seg_frames = int(SEG * FPS)
    last = None
    for idx, f in enumerate(FACTS):
        frames = read_clip(os.path.join(clipdir, f["file"]), f["start"], f["speed"], SEG + 0.1, f.get("fit", False))
        for k in range(seg_frames):
            fr = frames[min(k, len(frames) - 1)]
            t = k / FPS
            img = compose(fr, idx, t, idx * SEG + t)
            if k < 6:  # 장면 전환 플래시
                a = 1 - k / 6
                img = Image.blend(img, Image.new("RGB", (W, H), (255, 255, 255)), 0.6 * a)
            proc.stdin.write(img.tobytes())
            if idx == 1 and k == int(3 * FPS):
                img.save(os.path.join(OUT, EP["out"].replace(".mp4", "_thumb.png")))
        last = frames[min(seg_frames, len(frames)) - 1]
    for k in range(int(OUTRO * FPS)):
        proc.stdin.write(outro(last, k / FPS).tobytes())
    proc.stdin.close()
    proc.wait()
    os.remove(wav)
    print(f"done: {mp4} ({TOTAL:.1f}s)")


if __name__ == "__main__":
    main()
