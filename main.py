import asyncio
import math
import random
import sys
from pathlib import Path
import pygame
import icons
import sounds
from cards import COLORS, ATTACKS
from game import Game, NAMES, SKILLS, FULL

W, H = 1120, 760
WEB = sys.platform == "emscripten"  # ブラウザで動いているか
FONT = Path(__file__).parent / "fonts" / "game_font.otf"
RGB = {"赤": (232, 75, 75), "青": (38, 137, 216), "緑": (39, 174, 96), "黄": (222, 180, 20), None: (52, 52, 67)}
WHITE, DARK, YELLOW = (255, 255, 255), (15, 45, 35), (255, 240, 160)
RULES = [
    "手札を先になくした人の勝ちです。",
    "場と同じ色か、同じ数字・記号のカードを出せます。色のないカードはいつでも出せます。",
    "出せない時は、山札をクリックして1枚引きます。",
    "同じ数字は続けて出せます。「出し終える」でいつでもやめられます。",
    "必殺ゲージ：色変えは8枚、手札整理は9枚、一斉攻撃は10枚で満タン。必殺技で増える手札は10枚までです。",
    "残り1枚になると自動で UNO 宣言します。",
]
# (色, 表示, 返マーク, 説明)
CARD_HELP = [
    ("青", "チャージ", False, "必殺ゲージが一気に4たまります。"),
    ("赤", "7", False, "数字カード：同じ色か同じ数字の時に出せます。"),
    ("青", "スキップ", False, "次の人の番を飛ばします。"),
    ("緑", "リバース", False, "回る向きが逆になります。"),
    ("黄", "ドロー2", False, "選んだ相手が2枚引きます。次の人なら番も飛ばします。"),
    (None, "ドロー4", False, "色を選び、選んだ相手が4枚引きます。次の人なら番も飛ばします。"),
    (None, "全員ドロー", False, "色を選び、自分以外の全員が1枚引きます。"),
    (None, "カラー奪取", False, "選んだ色を相手から1枚奪い、別の色を1枚渡します。"),
    (None, "ダブルターン", False, "色を選び、もう一度自分の番になります。"),
    (None, "爆弾", False, "色を選びます。5ターン後の番の人が3枚引きます。"),
    ("赤", "3", True, "青いバリア（反射カード）：ドローを受けた時に使うと、攻撃した人に引かせます。"),
]


class App:
    def __init__(self):
        pygame.mixer.pre_init(22050, -16, 1, 512)
        pygame.init()
        self.sounds = sounds.load()
        self.volume = 6  # 0〜10
        self.set_volume(0)
        self.chosen = "color"
        self.help = None
        self.seen, self.fx, self.skill = None, None, False
        pygame.display.set_caption("オリジナル UNO風カードゲーム")
        self.screen = pygame.display.set_mode((W, H), 0 if WEB else pygame.SCALED | pygame.RESIZABLE)
        self.fonts = {}
        self.buttons = []
        self.scene, self.game = "menu", None
        self.pending, self.next_cpu = None, 0
        self.anim, self.hand_pos = None, {}
        self.turn_fx, self.was_mine = 0, False

    def text(self, s, pos, size=20, color=WHITE):
        if size not in self.fonts:
            self.fonts[size] = (pygame.font.Font(str(FONT), int(size * 0.8)) if FONT.exists()
                                else pygame.font.SysFont("yugothicui,meiryo,msgothic", size, bold=True))
        image = self.fonts[size].render(s, True, color)
        if image.get_width() > W - 30:
            image = pygame.transform.smoothscale(image, (W - 30, image.get_height()))
        self.screen.blit(image, image.get_rect(center=pos))

    def button(self, label, center, action, color=(245, 255, 249), width=250):
        rect = pygame.Rect(0, 0, width, 56)
        rect.center = center
        pygame.draw.rect(self.screen, color, rect, border_radius=12)
        self.text(label, rect.center, 22, DARK if sum(color) > 450 else WHITE)
        self.buttons.append((rect, action))

    def card(self, rect, c=None, shield=True):
        pygame.draw.rect(self.screen, WHITE, rect, border_radius=9)
        inner = rect.inflate(-6, -6)
        pygame.draw.rect(self.screen, RGB[c["color"]] if c else (201, 39, 54), inner, border_radius=7)
        if c is None:
            self.text("UNO", rect.center, rect.w // 4)
            return
        oval = rect.inflate(-10, -rect.h // 3)
        pygame.draw.ellipse(self.screen, WHITE, oval)
        if c["value"].isdigit():
            self.text(c["value"], oval.center, rect.w // 2, DARK)
        else:
            icons.draw(self.screen, c["value"], oval.center, rect.w)
        if c["counter"] and shield:
            icons.barrier(self.screen, rect)

    def start(self):
        self.game, self.scene, self.pending = Game(self.chosen), "game", None
        self.next_cpu, self.anim = 0, None
        self.turn_fx, self.was_mine = 0, False
        self.seen, self.fx, self.skill = None, None, False

    def pick(self, key):
        self.chosen = key
        self.start()

    def press_skill(self):
        if self.game.skills[0] == "color":
            self.skill = True  # 色を選ぶ画面を出す
        else:
            self.game.use_skill()

    def open_cards(self):
        self.help = None
        self.go("cards")

    def draw_cards(self):
        self.text("カードに触れると効果がわかります", (W / 2, 70), 30)
        mouse = pygame.mouse.get_pos()
        for i, (color, value, counter, info) in enumerate(CARD_HELP):
            rect = pygame.Rect(90 + i % 6 * 168, 130 + i // 6 * 190, 100, 145)
            if rect.collidepoint(mouse):
                self.help = i
            shown = rect.move(0, -10) if self.help == i else rect
            self.card(shown, {"color": color, "value": value, "counter": counter})
            if self.help == i:
                pygame.draw.rect(self.screen, YELLOW, shown, 4, border_radius=9)
            self.buttons.append((rect, lambda i=i: setattr(self, "help", i)))
        if self.help is not None:
            pygame.draw.rect(self.screen, DARK, (100, 520, W - 200, 70), border_radius=14)
            color, value, counter, info = CARD_HELP[self.help]
            if not value.isdigit():
                info = f"{value}：{info}"
            self.text(info, (W / 2, 555), 24, YELLOW)
        self.button("戻る", (W / 2, 660), lambda: self.go("rules"))

    def go(self, scene):
        self.scene = scene

    def select(self, index):
        self.pending = {"index": index, "color": None, "target": None}
        self.try_play()

    def choose(self, key, value):
        self.pending[key] = value
        self.try_play()

    def needs(self):
        c = self.game.hands[0][self.pending["index"]]
        if len(self.game.hands[0]) == 1:
            return None
        if c["color"] is None and self.pending["color"] is None:
            return "color"
        if c["value"] in (*ATTACKS, "カラー奪取") and self.pending["target"] is None:
            return "target"
        return None

    def try_play(self):
        if self.needs() is None:
            p, self.pending = self.pending, None
            self.was_mine = False  # もう一度自分の番でも演出する
            self.animate(lambda: self.game.play(0, p["index"], p["color"], p["target"]),
                         self.hand_pos[p["index"]])
            if self.game.combo:
                self.was_mine = True  # 続けて出す間は帯を出し直さない
            self.next_cpu = 0

    def animate(self, action, start):
        """カードが出たら、start から場へ飛ぶ動きを始める"""
        old = self.game.discard[-1]
        action()
        new = self.game.discard[-1]
        if new is not old:
            self.anim = (old, new, start, pygame.time.get_ticks())

    def draw_flight(self):
        old, new, (sx, sy), began = self.anim
        t = (pygame.time.get_ticks() - began) / 500
        if t >= 1.3:
            self.anim = None
            t = 1.3
        if t >= 1:  # 着地の光の輪
            self.card(pygame.Rect(440, 250, 100, 145), new)
            pygame.draw.circle(self.screen, YELLOW, (490, 322), int(60 + (t - 1) * 200), 4)
            return
        ease = 1 - (1 - t) ** 3
        arc = math.sin(math.pi * t)
        pos = (sx + (490 - sx) * ease, sy + (322 - sy) * ease - 90 * arc)
        screen, self.screen = self.screen, pygame.Surface((200, 200), pygame.SRCALPHA)
        self.card(pygame.Rect(50, 27, 100, 145), new)
        image, self.screen = self.screen, screen
        image = pygame.transform.rotozoom(image, 360 * (1 - ease), 0.8 + 0.2 * t + 0.4 * arc)
        self.screen.blit(image, image.get_rect(center=pos))

    def set_volume(self, change):
        self.volume = max(0, min(10, self.volume + change))
        for sound in self.sounds.values():
            sound.set_volume(self.volume / 10)
        if change:
            self.sound("play")  # 試しに鳴らす

    def sound(self, name):
        if name in self.sounds:
            self.sounds[name].play()

    def watch(self):
        """状態の変化を見て、効果音と演出を始める"""
        g = self.game
        now = pygame.time.get_ticks()
        state = (g.discard[-1], sum(map(len, g.hands)), set(g.uno), g.boom, g.winner, g.gauge[:], g.color)
        old, self.seen = self.seen, state
        if old is None:
            return
        if state[0] is not old[0]:
            self.sound("play")
            if state[0]["value"] == "ドロー4":
                self.fx = ("ドロー4！", now)
                self.sound("boom")
        elif state[1] > old[1]:
            self.sound("draw")
        if any(a > 0 and b == 0 for a, b in zip(old[5], state[5])):
            self.fx = ("必殺技！", now)
            self.sound("skill")
        if state[2] - old[2]:
            self.fx = ("UNO！", now)
            self.sound("uno")
        if state[3] > old[3]:
            self.fx = ("ドカーン！", now)
            self.sound("boom")
        if state[4] is not None and old[4] is None:
            self.sound("win")

    def draw_fx(self):
        if not self.fx:
            return
        label, began = self.fx
        t = (pygame.time.get_ticks() - began) / 900
        if t >= 1:
            self.fx = None
            return
        if label in ("ドカーン！", "ドロー4！", "必殺技！"):
            for k, color in enumerate(((255, 90, 30), (255, 170, 40), YELLOW)):
                pygame.draw.circle(self.screen, color, (W // 2, H // 2), int(t * 500) + 90 - k * 30, 14)
            power = int(18 * (1 - t))  # 画面の揺れ
            copy = self.screen.copy()
            self.screen.blit(copy, (random.randint(-power, power), random.randint(-power, power)))
        size = 70 + int(40 * min(1, t * 4))
        self.text(label, (W / 2 + 4, H / 2 + 4), size, DARK)
        self.text(label, (W / 2, H / 2), size, YELLOW)

    def draw_arrows(self):
        """席の間の曲がった矢印。今の番から次へ向かう矢印は黄色で光の点が動く"""
        g = self.game
        curves = [((300, 545), (165, 545), (155, 410)), ((155, 195), (175, 75), (390, 65)),
                  ((730, 65), (945, 75), (965, 195)), ((965, 410), (955, 545), (820, 545))]
        for k, points in enumerate(curves):
            source = k
            if g.direction == -1:
                points, source = points[::-1], (k + 1) % 4
            a, b, c = map(pygame.Vector2, points)
            path = [a * (1 - t) ** 2 + b * 2 * t * (1 - t) + c * t ** 2 for t in (i / 30 for i in range(31))]
            active = source == g.current
            color = YELLOW if active else (110, 180, 150)
            pygame.draw.lines(self.screen, color, False, path, 9 if active else 5)
            aim = (c - b).normalize()
            side = pygame.Vector2(-aim.y, aim.x) * 16
            pygame.draw.polygon(self.screen, color, [c + aim * 24, c + side, c - side])
            if active:
                dot = path[pygame.time.get_ticks() // 30 % len(path)]
                pygame.draw.circle(self.screen, WHITE, dot, 8)

    def draw_turn_fx(self, mine):
        """自分の番: 手札の周りが点滅し、始まりに帯が横切る"""
        if not mine or self.anim:
            return
        now = pygame.time.get_ticks()
        if not self.was_mine:
            self.was_mine, self.turn_fx = True, now
            self.sound("turn")
        width = 3 + int(3 * (1 + math.sin(now / 150)))
        pygame.draw.rect(self.screen, YELLOW, (30, 570, W - 60, 155), width, border_radius=20)
        t = (now - self.turn_fx) / 1100
        if t < 1:
            # 左から入り、中央で止まって、右へ抜ける
            x = W / 2 - W * max(0, 1 - t / 0.25) ** 2 + W * max(0, (t - 0.75) / 0.25) ** 2
            pygame.draw.rect(self.screen, YELLOW, (x - W / 2, 285, W, 90))
            self.text("あなたのターン！", (x, 330), 52, DARK)

    def draw_table(self):
        g = self.game
        for i, pos in ((1, (140, 260)), (2, (W / 2, 50)), (3, (W - 140, 260))):
            if g.current == i:
                pygame.draw.rect(self.screen, YELLOW, (pos[0] - 100, pos[1] - 22, 200, 44), 3, border_radius=22)
            self.text(f"{NAMES[i]}：{len(g.hands[i])}枚", pos, 24, YELLOW if g.current == i else WHITE)
            for j in range(min(len(g.hands[i]), 8)):
                self.card(pygame.Rect(pos[0] - 80 + j * 18, pos[1] + 25, 36, 52))
        self.draw_arrows()
        self.text(f"場の色：{g.color}", (W / 2, 210), 24)
        self.card(pygame.Rect(440, 250, 100, 145), self.anim[0] if self.anim else g.discard[-1])
        deck = pygame.Rect(580, 250, 100, 145)
        for i in range(min(8, len(g.deck) // 10 + 1) if g.deck else 0, 0, -1):
            layer = deck.move(i * 2, i * 2)  # 残り枚数に応じた厚み
            pygame.draw.rect(self.screen, (225, 220, 205), layer, border_radius=9)
            pygame.draw.rect(self.screen, (90, 30, 35), layer, 1, border_radius=9)
        self.card(deck)
        self.text(f"山札：{len(g.deck)}枚", (deck.centerx, 428), 16)
        self.text(g.message, (W / 2, 470), 20)
        self.text(f"{NAMES[g.current]} のターン", (W / 2, 510), 20, YELLOW)

        idle = g.winner is None and not g.attack and not self.pending and not self.skill
        mine = idle and g.current == 0
        if g.current != 0:
            self.was_mine = False
        if mine and not g.combo:
            self.buttons.append((deck, g.pass_draw))
        elif mine:
            self.button("出し終える", (W / 2, 552), g.end_combo, (255, 240, 160), 200)
        hand = g.hands[0]
        step = min(78, (W - 110) / max(1, len(hand) - 1))  # 多い時は重ねる
        left = (W - (step * (len(hand) - 1) + 70)) / 2
        shields = []
        for i, c in enumerate(hand):
            ok = mine and g.can_play(c)
            rect = pygame.Rect(left + i * step, 585 if ok else 610, 70, 105)
            self.hand_pos[i] = rect.center
            self.card(rect, c, False)
            if c["counter"]:
                shields.append(rect)
            if ok:
                pygame.draw.rect(self.screen, YELLOW, rect, 3, border_radius=9)
                self.buttons.append((rect, lambda i=i: self.select(i)))
        for rect in shields:
            icons.barrier(self.screen, rect)
        self.button("メニュー", (80, 34), lambda: self.go("menu"), width=130)
        if g.bomb is not None:
            pygame.draw.circle(self.screen, (25, 25, 25), (360, 322), 52)
            self.text("爆弾", (360, 303), 20)
            self.text(f"あと{g.bomb}", (360, 338), 26, YELLOW)
        self.text(f"{SKILLS[g.skills[0]][0]} {g.gauge[0]}/{FULL[g.skills[0]]}", (80, 455), 18)
        pygame.draw.rect(self.screen, DARK, (20, 472, 120, 16))
        pygame.draw.rect(self.screen, YELLOW, (20, 472, 120 * g.gauge[0] // FULL[g.skills[0]], 16))
        if mine and not g.combo and g.gauge[0] == FULL[g.skills[0]] and (g.skills[0] != "trash" or len(g.hands[0]) > 1):
            self.button("必殺技！", (80, 525), self.press_skill, (232, 75, 75), 120)
        self.draw_turn_fx(mine)
        if self.anim:
            self.buttons = []  # 動いている間は操作しない
            self.draw_flight()
        else:
            self.draw_dialog()
            self.watch()
            self.draw_fx()

    def draw_dialog(self):
        g = self.game
        if not (self.skill or self.pending or g.attack or g.winner is not None):
            return
        self.buttons = []  # ダイアログ以外は押せないようにする
        pygame.draw.rect(self.screen, DARK, (200, 270, 720, 220), border_radius=18)
        if g.winner is not None:
            self.text(f"{NAMES[g.winner]} の勝利！", (W / 2, 325), 36, YELLOW)
            self.button("もう一度遊ぶ", (420, 420), self.start)
            self.button("メニュー", (700, 420), lambda: self.go("menu"))
        elif g.attack:
            attacker, target, amount = g.attack
            self.text(f"ドロー{amount}を受けました。カウンターしますか？", (W / 2, 325), 26)
            for x, label, use in ((420, "する", True), (700, "しない", False)):
                self.button(label, (x, 420), lambda use=use: g.resolve(attacker, target, amount, use))
        elif self.skill:
            self.text("必殺技：変える色を選んでください", (W / 2, 325), 26)
            for i, color in enumerate(COLORS):
                def use(v=color):
                    g.use_skill(v)
                    self.skill = False
                self.button(color, (320 + i * 160, 420), use, RGB[color], 140)
        elif self.needs() == "color":
            self.text("場の色を選んでください", (W / 2, 325), 26)
            for i, color in enumerate(COLORS):
                self.button(color, (320 + i * 160, 420), lambda v=color: self.choose("color", v), RGB[color], 140)
        else:
            self.text("相手を選んでください", (W / 2, 325), 26)
            for i in (1, 2, 3):
                self.button(f"{NAMES[i]}（{len(g.hands[i])}枚）", (340 + (i - 1) * 220, 420),
                            lambda v=i: self.choose("target", v), width=200)

    def draw(self):
        self.buttons = []
        self.screen.fill((0, 100, 68))
        if self.scene == "menu":
            self.text("ORIGINAL CARD GAME", (W / 2, 200), 46)
            self.button("ゲームを遊ぶ", (W / 2, 360), lambda: self.go("select"))
            self.button("ルール説明", (W / 2, 440), lambda: self.go("rules"))
            self.button("音量設定", (W / 2, 520), lambda: self.go("volume"))
            if not WEB:
                self.button("ゲームを閉じる", (W / 2, 600), self.quit, (23, 70, 56))
        elif self.scene == "volume":
            self.text("音量設定", (W / 2, 180), 40)
            self.text(f"{self.volume * 10}%" if self.sounds else "この環境では音を使えません", (W / 2, 280), 32, YELLOW)
            for i in range(10):
                color = YELLOW if i < self.volume else DARK
                pygame.draw.rect(self.screen, color, (W / 2 - 198 + i * 40, 340, 34, 40), border_radius=6)
            self.button("－", (W / 2 - 290, 360), lambda: self.set_volume(-1), width=80)
            self.button("＋", (W / 2 + 290, 360), lambda: self.set_volume(1), width=80)
            self.button("戻る", (W / 2, 540), lambda: self.go("menu"))
        elif self.scene == "select":
            self.text("必殺技を選んでください", (W / 2, 160), 36)
            mouse = pygame.mouse.get_pos()
            for i, (key, (name, info)) in enumerate(SKILLS.items()):
                rect = pygame.Rect(150 + i * 290, 220, 240, 350)
                self.buttons.append((rect, lambda k=key: self.pick(k)))
                hover = rect.collidepoint(mouse)
                if hover:
                    rect = rect.move(0, -12)
                pygame.draw.rect(self.screen, YELLOW if hover else WHITE, rect, border_radius=18)
                pygame.draw.rect(self.screen, DARK, rect.inflate(-12, -12), border_radius=14)
                self.text(name, (rect.centerx, rect.y + 40), 30, YELLOW)
                pygame.draw.ellipse(self.screen, (235, 245, 240), (rect.x + 35, rect.y + 70, 170, 170))
                icons.skill(self.screen, key, (rect.centerx, rect.y + 155))
                self.text(f"必要：{FULL[key]}枚", (rect.centerx, rect.y + 325), 18, YELLOW)
                for n, line in enumerate(info.split("\n")):
                    self.text(line, (rect.centerx, rect.y + 257 + n * 23), 18)
            self.button("戻る", (W / 2, 640), lambda: self.go("menu"))
        elif self.scene == "rules":
            for i, line in enumerate(RULES):
                self.text(line, (W / 2, 100 + i * 56), 24)
            self.button("カード説明", (W / 2, 520), self.open_cards)
            self.button("戻る", (W / 2, 640), lambda: self.go("menu"))
        elif self.scene == "cards":
            self.draw_cards()
        else:
            self.draw_table()

    def quit(self):
        pygame.quit()
        sys.exit()

    def update(self):
        g = self.game
        if self.anim and self.scene == "game":
            return
        if self.scene != "game" or g.winner is not None or g.attack or g.current == 0:
            self.next_cpu = 0
            return
        now = pygame.time.get_ticks()
        if not self.next_cpu:
            self.next_cpu = now + 1200
        elif now >= self.next_cpu:
            seat = {1: (140, 310), 2: (W / 2, 100), 3: (W - 140, 310)}[g.current]
            self.animate(g.cpu_turn, seat)
            self.next_cpu = 0

    async def run(self):
        clock = pygame.time.Clock()
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.quit()
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    for rect, action in reversed(self.buttons):
                        if rect.collidepoint(event.pos):
                            action()
                            self.buttons = []
                            break
            self.update()
            self.draw()
            pygame.display.flip()
            clock.tick(60)
            await asyncio.sleep(0)  # ブラウザに処理を返す


if __name__ == "__main__":
    asyncio.run(App().run())
