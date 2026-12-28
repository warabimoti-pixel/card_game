import random

COLORS = ["赤", "青", "緑", "黄"]
ATTACKS = {"ドロー2": 2, "ドロー4": 4}


def card(color, value, counter=False):
    return {"color": color, "value": value, "counter": counter}


def make_deck():
    deck = []
    for color in COLORS:
        for n in range(10):
            for _ in range(1 if n == 0 else 2):
                deck.append(card(color, str(n), random.random() < 0.05))
        for value in ("スキップ", "リバース", "ドロー2"):
            deck += [card(color, value) for _ in range(2)]
    for value in ("ドロー4", "全員ドロー", "カラー奪取", "ダブルターン"):
        deck += [card(None, value) for _ in range(4)]
    deck += [card(None, "爆弾") for _ in range(4)]
    deck += [card(color, "チャージ") for color in random.sample(COLORS, 2)]
    random.shuffle(deck)
    return deck
