"""特殊カードのイラスト(図形だけで描く)"""
import math
import pygame

INK, WHITE = (35, 35, 50), (255, 255, 255)
RED, BLUE, GREEN, YELLOW = (232, 75, 75), (38, 137, 216), (39, 174, 96), (240, 190, 20)


def draw(screen, value, center, width):
    u = width / 100  # カードの幅100を基準にした大きさ
    cx, cy = center

    def p(x, y):
        return (cx + x * u, cy + y * u)

    def circle(color, x, y, r, line=0):
        pygame.draw.circle(screen, color, p(x, y), r * u, max(1, int(line * u)) if line else 0)

    def poly(color, points):
        pygame.draw.polygon(screen, color, [p(x, y) for x, y in points])

    def line(color, a, b, w):
        pygame.draw.line(screen, color, p(*a), p(*b), max(1, int(w * u)))

    def arc_arrow(color, start, end, r=23):
        points = [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in range(start, end + 1, 10)]
        for a, b in zip(points, points[1:]):
            line(color, a, b, 9)
        x, y = points[-1]
        a = math.radians(end)
        dx, dy, ox, oy = -math.sin(a), math.cos(a), math.cos(a), math.sin(a)
        poly(color, [(x + dx * 16, y + dy * 16), (x + ox * 12, y + oy * 12), (x - ox * 12, y - oy * 12)])

    def mini(color, x, y):
        rect = pygame.Rect(0, 0, 22 * u, 34 * u)
        rect.center = p(x, y)
        pygame.draw.rect(screen, color, rect, border_radius=int(4 * u))
        pygame.draw.rect(screen, INK, rect, max(1, int(2 * u)), border_radius=int(4 * u))

    if value == "チャージ":  # 稲妻
        bolt = [(6, -34), (-20, 6), (-3, 6), (-9, 34), (21, -9), (3, -9), (16, -34)]
        poly(YELLOW, bolt)
        pygame.draw.polygon(screen, INK, [p(*q) for q in bolt], max(1, int(4 * u)))
    elif value == "スキップ":
        circle(INK, 0, 0, 30, 9)
        line(INK, (-19, 19), (19, -19), 9)
    elif value == "リバース":
        arc_arrow(INK, 200, 320)
        arc_arrow(INK, 20, 140)
    elif value == "ドロー2":
        mini(BLUE, -8, -7)
        mini(RED, 8, 7)
    elif value == "ドロー4":
        for color, x, y in ((BLUE, -21, -8), (GREEN, -7, 6), (YELLOW, 7, -6), (RED, 21, 8)):
            mini(color, x, y)
    elif value == "全員ドロー":
        for color, x, y in ((BLUE, -22, 2), (GREEN, 22, 2), (RED, 0, -8)):
            circle(color, x, y - 8, 9)
            dome = [(x + 13 * math.cos(math.radians(a)), y + 16 + 13 * math.sin(math.radians(a)))
                    for a in range(180, 361, 15)]
            poly(color, dome + [(x + 13, y + 29), (x - 13, y + 29)])
    elif value == "カラー奪取":  # 磁石
        for x, color in ((-24, RED), (10, BLUE)):
            pygame.draw.rect(screen, color, (*p(x, -26), 14 * u, 30 * u))
            pygame.draw.rect(screen, (170, 170, 180), (*p(x, -26), 14 * u, 10 * u))
        pygame.draw.arc(screen, INK, (*p(-24, -20), 48 * u, 48 * u), math.pi, 2 * math.pi, int(14 * u) + 1)
    elif value == "ダブルターン":
        for x in (-25, 2):
            poly(INK, [(x, -24), (x + 26, 0), (x, 24)])
    elif value == "爆弾":
        circle(INK, -4, 7, 23)
        circle(WHITE, -12, -1, 5)
        line(INK, (8, -12), (17, -23), 9)
        for a in range(0, 360, 45):
            tip = (23 + 12 * math.cos(math.radians(a)), -28 + 12 * math.sin(math.radians(a)))
            line(RED if a % 90 else YELLOW, (23, -28), tip, 4)


def barrier(screen, rect):
    """反射カード: カードからはみ出す丸いバリア"""
    radius = int(rect.h * 0.55)
    layer = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    mid = (radius, radius)
    pygame.draw.circle(layer, (90, 200, 255, 60), mid, radius)
    for shrink, alpha in ((0, 230), (3, 120), (6, 60)):
        pygame.draw.circle(layer, (150, 235, 255, alpha), mid, radius - shrink, 3)
    r = radius / 5  # 六角形の模様
    for row in range(-4, 5):
        for col in range(-3, 4):
            x = radius + col * r * 1.73 + (row % 2) * r * 0.87
            y = radius + row * r * 1.5
            if math.hypot(x - radius, y - radius) < radius - r:
                points = [(x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a)))
                          for a in range(30, 390, 60)]
                pygame.draw.polygon(layer, (200, 245, 255, 100), points, 1)
    shine = layer.get_rect().inflate(-14, -14)
    pygame.draw.arc(layer, (255, 255, 255, 220), shine, 1.7, 2.8, 4)  # 光の反射
    screen.blit(layer, layer.get_rect(center=rect.center))


def skill(screen, key, center):
    """必殺技カードのイラスト"""
    cx, cy = center
    if key == "color":  # 4色の円
        for k, color in enumerate((RED, BLUE, GREEN, YELLOW)):
            arc = [(cx + 60 * math.cos(math.radians(a)), cy + 60 * math.sin(math.radians(a)))
                   for a in range(k * 90, k * 90 + 91, 10)]
            pygame.draw.polygon(screen, color, [(cx, cy)] + arc)
        pygame.draw.circle(screen, WHITE, center, 18)
    elif key == "attack":  # 爆風と3本の矢
        star = [(cx + (68 if i % 2 == 0 else 36) * math.cos(math.radians(i * 22.5)),
                 cy + (68 if i % 2 == 0 else 36) * math.sin(math.radians(i * 22.5))) for i in range(16)]
        pygame.draw.polygon(screen, YELLOW, star)
        for dx in (-30, 0, 30):
            pygame.draw.line(screen, RED, (cx, cy + 35), (cx + dx, cy - 20), 8)
            pygame.draw.polygon(screen, RED, [(cx + dx * 1.3, cy - 40), (cx + dx - 13, cy - 16), (cx + dx + 13, cy - 16)])
    else:  # ゴミ箱に入るカード
        card = pygame.Surface((34, 48), pygame.SRCALPHA)
        card.fill(BLUE)
        pygame.draw.rect(card, WHITE, card.get_rect(), 3)
        screen.blit(pygame.transform.rotate(card, 25), (cx - 35, cy - 75))
        pygame.draw.polygon(screen, INK, [(cx - 40, cy - 10), (cx + 40, cy - 10), (cx + 30, cy + 65), (cx - 30, cy + 65)])
        pygame.draw.rect(screen, INK, (cx - 48, cy - 24, 96, 10), border_radius=4)
        for dx in (-18, 0, 18):
            pygame.draw.line(screen, WHITE, (cx + dx, cy + 5), (cx + dx * 0.8, cy + 50), 4)
