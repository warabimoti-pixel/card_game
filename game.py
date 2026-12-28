"""ルールと CPU の思考(画面の処理は main.py)"""
import random
from cards import COLORS, ATTACKS, card, make_deck

LIMIT = 10  # 必殺技では手札をこの枚数より増やせない
NAMES = ["YOU", "BAKER", "FLOYD", "TOMMY"]
FULL = {"color": 8, "attack": 10, "trash": 9}  # ゲージ満タンまでの枚数
SKILLS = {"color": ("色変え", "色を変えて、\n次の人は2枚、\n他の相手は1枚引く"),
          "attack": ("一斉攻撃", "相手全員が\n2枚引く"),
          "trash": ("手札整理", "手札を最大3枚\n捨てる\n（1枚は残る）")}


class Game:
    def __init__(self, skill="color"):
        self.skills = [skill] + [random.choice(list(SKILLS)) for _ in range(3)]
        self.deck = make_deck()
        self.discard = []
        self.hands = [[self.take() for _ in range(7)] for _ in NAMES]
        first = self.take()
        while first["color"] is None:
            self.deck.insert(0, first)
            first = self.take()
        self.discard.append(first)
        self.color = first["color"]
        self.current, self.direction = 0, 1
        self.winner = None
        self.attack = None  # あなたがカウンターを選ぶ間の (攻撃者, 対象, 枚数)
        self.uno = set()
        self.combo = None  # 続けて出せる数字
        self.bomb, self.boom = None, 0
        self.gauge = [0] * 4
        self.message = "ゲーム開始！あなたのターンです。"

    def take(self):
        if not self.deck:
            if len(self.discard) > 1:
                self.deck, self.discard = self.discard[:-1], self.discard[-1:]
                random.shuffle(self.deck)
            else:
                return card(random.choice(COLORS), str(random.randrange(10)))
        return self.deck.pop()

    def draw(self, player, amount):
        self.hands[player] += [self.take() for _ in range(amount)]

    def next(self, i):
        return (i + self.direction) % 4

    def can_play(self, c):
        if self.combo:
            return c["value"] == self.combo
        return (c["color"] is None or c["color"] == self.color
                or c["value"] == self.discard[-1]["value"])

    def play(self, player, index, color=None, target=None):
        hand = self.hands[player]
        c = hand.pop(index)
        self.discard.append(c)
        self.gauge[player] = min(FULL[self.skills[player]], self.gauge[player] + (4 if c["value"] == "チャージ" else 1))
        value = c["value"]
        self.color = c["color"] or color or self.color
        self.message = f"{NAMES[player]} が「{value}」を出しました。"
        if not hand:
            self.winner = player
            return
        if value.isdigit() and any(x["value"] == value for x in hand):
            self.combo = value  # 番を進めず、同じ数字を続けて出せる
            self.message = f"{NAMES[player]} が{value}を出しました。続けて出せます。"
            self.check_uno()
            return
        self.combo = None
        following = self.next(player)
        if value in ATTACKS:
            # 次の人を攻撃した場合だけ、その人の番を飛ばす
            self.current = self.next(target) if target == following else following
            if target == 0 and self.counter_index(0) is not None:
                self.attack = (player, target, ATTACKS[value])
            else:
                self.resolve(player, target, ATTACKS[value], True)
        elif value == "スキップ":
            self.current = self.next(following)
        elif value == "リバース":
            self.direction *= -1
            self.current = self.next(player)
        elif value == "ダブルターン":
            self.current = player
        else:
            self.current = following
            if value == "全員ドロー":
                for i in range(4):
                    if i != player:
                        self.draw(i, 1)
            elif value == "カラー奪取":
                self.steal(player, target)
        if value == "爆弾":
            self.bomb = 5
            self.message += " 5ターン後に爆発！"
        else:
            self.tick()
        self.check_uno()

    def end_combo(self):
        """続けて出すのをやめて、番を次へ進める"""
        self.combo = None
        self.current = self.next(self.current)
        self.tick()
        self.check_uno()

    def tick(self):
        """爆弾: 5回番が進んだ時点の人が3枚引く"""
        if self.bomb is None:
            return
        self.bomb -= 1
        if self.bomb == 0:
            self.bomb = None
            self.boom += 1
            self.draw(self.current, 3)
            self.message += f" 爆発！{NAMES[self.current]} が3枚引きました。"

    def skill_draw(self, player, amount):
        self.draw(player, max(0, min(amount, LIMIT - len(self.hands[player]))))

    def use_skill(self, color=None):
        """必殺技: 番を使わずに発動する"""
        player = self.current
        self.gauge[player] = 0
        skill = self.skills[player]
        self.message = f"{NAMES[player]} の必殺技「{SKILLS[skill][0]}」！"
        if skill == "color":
            self.color = color
            for i in range(4):
                if i != player:
                    self.skill_draw(i, 2 if i == self.next(player) else 1)
        elif skill == "attack":
            for i in range(4):
                if i != player:
                    self.skill_draw(i, 2)
        elif len(self.hands[player]) > 1:  # 最後の1枚は捨てられない
            hand = self.hands[player]
            for _ in range(min(3, len(hand) - 1)):
                self.discard.insert(-1, hand.pop(random.randrange(len(hand))))
        self.check_uno()

    def steal(self, player, target):
        """指定色を相手から1枚奪い、代わりに別の色の1枚を渡す"""
        found = [x for x in self.hands[target] if x["color"] == self.color]
        if not found:
            self.message += f" {NAMES[target]} に{self.color}はありません。"
            return
        others = [x for x in self.hands[player] if x["color"] != self.color]
        if not others and len(self.hands[target]) == 1:  # 相手を0枚にしない
            self.message += f" 渡すカードがないので奪えません。"
            return
        got = random.choice(found)
        self.hands[target].remove(got)
        self.hands[player].append(got)
        if others:
            gift = random.choice(others)
            self.hands[player].remove(gift)
            self.hands[target].append(gift)
        self.message += f" {NAMES[target]} から{self.color}を1枚奪いました。"

    def counter_index(self, player):
        return next((i for i, c in enumerate(self.hands[player]) if c["counter"]), None)

    def resolve(self, attacker, target, amount, use_counter):
        index = self.counter_index(target)
        if use_counter and index is not None:
            used = self.hands[target].pop(index)
            self.discard.insert(-1, used)  # 場の一番上は変えない
            self.draw(target, 1)
            self.draw(attacker, amount)
            self.message = f"{NAMES[target]} がカウンター！ {NAMES[attacker]} が{amount}枚引きました。"
        else:
            self.draw(target, amount)
            self.message = f"{NAMES[target]} が{amount}枚引きました。"
        self.attack = None
        self.check_uno()

    def pass_draw(self):
        player = self.current
        self.draw(player, 1)
        self.message = f"{NAMES[player]} は1枚引きました。"
        self.current = self.next(player)
        self.tick()
        self.check_uno()

    def check_uno(self):
        for i, hand in enumerate(self.hands):
            if len(hand) != 1:
                self.uno.discard(i)
            elif i not in self.uno:
                self.uno.add(i)
                self.message += f"  {NAMES[i]}「UNO！」"

    def cpu_turn(self):
        player = self.current
        hand = self.hands[player]
        if self.combo:  # CPU は同じ数字を全部出す
            self.play(player, next(i for i, c in enumerate(hand) if self.can_play(c)))
            return
        if self.gauge[player] == FULL[self.skills[player]] and (self.skills[player] != "trash" or len(hand) > 1):
            self.use_skill(max(COLORS, key=lambda x: sum(c["color"] == x for c in hand)))
        options = [i for i, c in enumerate(hand) if self.can_play(c)]
        if not options:
            self.pass_draw()
            return
        count = {x: sum(c["color"] == x for c in hand) for x in COLORS}
        danger = len(self.hands[self.next(player)]) <= 2

        def score(i):
            c = hand[i]
            if danger and c["value"] in (*ATTACKS, "スキップ", "リバース"):
                return 100
            return count.get(c["color"], -1)  # ワイルドは温存

        target = min((i for i in range(4) if i != player), key=lambda i: len(self.hands[i]))
        self.play(player, max(options, key=score), max(count, key=count.get), target)
