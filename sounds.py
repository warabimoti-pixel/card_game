"""効果音をプログラムで作る(音声ファイル不要)"""
import math
import random
from array import array
import pygame


def load():
    if not pygame.mixer.get_init():
        return {}  # 音が使えない環境では無音
    rate, _, channels = pygame.mixer.get_init()

    def make(notes, sec, noise=False):
        data = array("h")
        for freq in notes:
            n = int(rate * sec)
            for i in range(n):
                wave = random.uniform(-1, 1) if noise else math.sin(2 * math.pi * freq * i / rate)
                v = int(7000 * wave * (1 - i / n))
                data.extend([v] * channels)
        return pygame.mixer.Sound(buffer=data.tobytes())

    return {"play": make([660], 0.08), "draw": make([300, 240], 0.07),
            "turn": make([523, 784], 0.1), "uno": make([784, 988, 1319], 0.11),
            "boom": make([0], 0.7, True), "skill": make([392, 523, 659, 1047], 0.08),
            "win": make([523, 659, 784, 1047, 784, 1047], 0.14)}
