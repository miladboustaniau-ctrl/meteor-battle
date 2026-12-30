import pygame, socket, math, random, time
import arabic_reshaper
from bidi.algorithm import get_display

W, H, PORT, GOAL = 1280, 720, 5005, 15
COLORS = ["#ff4d6d", "#4dd2ff", "#ffd23f", "#7cff6b"]

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", PORT))
sock.setblocking(False)

pygame.init()
screen = pygame.display.set_mode((W, H), pygame.SCALED | pygame.FULLSCREEN, vsync=1)
clock = pygame.time.Clock()
players, bullets, rocks, sparks, winner = {}, [], [], [], None
shake = 0
F = pygame.font.SysFont("tahoma", 22, bold=True)
BIG = pygame.font.SysFont("tahoma", 56, bold=True)
stars = [[random.randrange(W), random.randrange(H), random.choice((1, 1, 2, 3))] for _ in range(220)]
cache = {}

def glow(color, r):
    if (color, r) not in cache:
        g = pygame.Surface((r*2, r*2))
        col = pygame.Color(color)
        for i in range(r, 0, -2):
            k = (1 - i/r)**2
            pygame.draw.circle(g, (int(col.r*k), int(col.g*k), int(col.b*k)), (r, r), i)
        cache[(color, r)] = g
    return cache[(color, r)]

def light(color, x, y, r):
    screen.blit(glow(color, r), (x-r, y-r), special_flags=pygame.BLEND_ADD)

def burst(x, y, color, n=30):
    global shake
    shake = min(18, shake + n//4)
    for _ in range(n):
        a, v = random.uniform(0, 6.28), random.uniform(1, 9)
        sparks.append([x, y, math.cos(a)*v, math.sin(a)*v, random.randint(20, 45), color])

def text(msg, font, color, pos):
    img = font.render(get_display(arabic_reshaper.reshape(msg)), True, color)
    screen.blit(img, img.get_rect(center=pos))

bg = pygame.Surface((W, H))
bg.fill((6, 8, 24))
for _ in range(14):
    bg.blit(glow(random.choice(("#241047", "#0a2a50", "#3a0d35")), 300),
            (random.randrange(-200, W-200), random.randrange(-200, H-200)), special_flags=pygame.BLEND_ADD)

def spawn(p):
    p.update(x=random.randrange(80, W-80), y=random.randrange(80, H-80),
             vx=0, vy=0, hp=3, safe=time.time()+2)

def network():
    while True:
        try:
            data, addr = sock.recvfrom(64)
        except BlockingIOError:
            return
        except OSError:
            continue
        try:
            jx, jy, fire = map(float, data.decode().split(","))
        except ValueError:
            continue
        ip = addr[0]
        if ip not in players:
            if len(players) >= 4:
                continue
            p = {"color": COLORS[len(players)], "score": 0, "a": 0, "cool": 0}
            spawn(p)
            players[ip] = p
        players[ip].update(jx=max(-1, min(1, jx)), jy=max(-1, min(1, jy)),
                           fire=fire > 0, seen=time.time())

def hit(p, owner):
    if time.time() < p["safe"]:
        return
    p["hp"] -= 1
    p["safe"] = time.time() + 0.5
    burst(p["x"], p["y"], p["color"], 15)
    if p["hp"] <= 0:
        if owner:
            owner["score"] += 3
        burst(p["x"], p["y"], p["color"], 70)
        spawn(p)

def update():
    global winner
    now = time.time()
    if len(rocks) < 6 and random.random() < 0.03:
        rocks.append([random.choice([-40, W+40]), random.randrange(H),
                      random.uniform(-4, 4), random.uniform(-3, 3), random.randint(20, 45)])
    for r in rocks:
        r[0] = (r[0] + r[2] + 50) % (W+100) - 50
        r[1] = (r[1] + r[3] + 50) % (H+100) - 50
    for p in players.values():
        jx, jy = (p["jx"], p["jy"]) if now - p["seen"] < 0.5 else (0, 0)
        p["vx"] = p["vx"]*0.92 + jx*0.9
        p["vy"] = p["vy"]*0.92 + jy*0.9
        p["x"] = (p["x"] + p["vx"]) % W
        p["y"] = (p["y"] + p["vy"]) % H
        if math.hypot(jx, jy) > 0.2:
            p["a"] = math.atan2(jy, jx)
        if p["fire"] and now > p["cool"] and now - p["seen"] < 0.5:
            p["cool"] = now + 0.25
            bullets.append([p["x"], p["y"], math.cos(p["a"])*17, math.sin(p["a"])*17, p, 45])
        for r in rocks:
            if math.hypot(p["x"]-r[0], p["y"]-r[1]) < r[4] + 14:
                hit(p, None)
    for b in bullets[:]:
        b[0] += b[2]; b[1] += b[3]; b[5] -= 1
        dead = b[5] <= 0
        for r in rocks[:]:
            if not dead and math.hypot(b[0]-r[0], b[1]-r[1]) < r[4]:
                burst(r[0], r[1], "#ffaa55"); rocks.remove(r); b[4]["score"] += 1; dead = True
        for p in players.values():
            if not dead and p is not b[4] and math.hypot(b[0]-p["x"], b[1]-p["y"]) < 20:
                hit(p, b[4]); dead = True
        if dead:
            bullets.remove(b)
    for i, p in enumerate(players.values()):
        if p["score"] >= GOAL:
            winner = (i+1, p["color"], now + 6)

def draw():
    global shake
    t = time.time()
    screen.blit(bg, (0, 0))
    for st in stars:
        st[0] = (st[0] - st[2]*0.4) % W
        pygame.draw.circle(screen, (70*st[2],)*3, (st[0], st[1]), st[2]*0.7)
    for r in rocks:
        light("#552200", r[0], r[1], r[4]*2)
        pts = [(r[0]+math.cos(t*r[2]*0.3+i*0.7)*r[4]*(1 if i % 3 else 0.78),
                r[1]+math.sin(t*r[2]*0.3+i*0.7)*r[4]*(1 if i % 3 else 0.78)) for i in range(9)]
        pygame.draw.polygon(screen, (74, 52, 48), pts)
        pygame.draw.polygon(screen, (255, 150, 80), pts, 3)
    for k in sparks[:]:
        k[0] += k[2]; k[1] += k[3]; k[2] *= 0.95; k[3] *= 0.95; k[4] -= 1
        if k[4] <= 0:
            sparks.remove(k)
            continue
        light(k[5], k[0], k[1], 6 + k[4]//6)
    for q in bullets:
        light(q[4]["color"], q[0], q[1], 22)
        pygame.draw.line(screen, "white", (q[0], q[1]), (q[0]-q[2], q[1]-q[3]), 4)
    for i, p in enumerate(players.values()):
        ca, sa = math.cos(p["a"]), math.sin(p["a"])
        light(p["color"], p["x"], p["y"], 55)
        if math.hypot(p["vx"], p["vy"]) > 2:
            sparks.append([p["x"]-ca*20, p["y"]-sa*20, -ca*3+random.uniform(-1, 1),
                           -sa*3+random.uniform(-1, 1), 15, "#ff8833"])
        pts = [(p["x"]+math.cos(p["a"]+da)*d, p["y"]+math.sin(p["a"]+da)*d)
               for da, d in ((0, 30), (2.4, 24), (3.14, 10), (-2.4, 24))]
        pygame.draw.polygon(screen, p["color"], pts)
        pygame.draw.polygon(screen, "white", pts, 2)
        if t < p["safe"]:
            pygame.draw.circle(screen, p["color"], (p["x"], p["y"]), 36, 2)
        x = 165 + i*315
        pygame.draw.rect(screen, (18, 22, 50), (x-145, 14, 290, 52), border_radius=26)
        pygame.draw.rect(screen, p["color"], (x-145, 14, 290, 52), 2, border_radius=26)
        text(f"امتیاز {p['score']}", F, "white", (x+30, 40))
        for h in range(p["hp"]):
            pygame.draw.circle(screen, p["color"], (x-120+h*22, 40), 8)
    if not players:
        light("#3355ff", W//2, H//2 - 60, 260)
        text("نبرد شهاب‌ها", BIG, "white", (W//2, H//2 - 60))
        text("گوشی را به هات‌اسپات وصل کنید و دسته را باز کنید", F, "#b8c4ff", (W//2, H//2 + 30))
        text("192.168.137.1", F, "#4dd2ff", (W//2, H//2 + 75))
    if winner:
        light(winner[1], W//2, H//2, 320)
        text(f"بازیکن {winner[0]} برنده شد!", BIG, "white", (W//2, H//2))
    if shake:
        screen.scroll(random.randint(-shake, shake), random.randint(-shake, shake))
        shake -= 1
    pygame.display.flip()

running = True
while running:
    for e in pygame.event.get():
        if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
            running = False
    network()
    if winner and time.time() > winner[2]:
        winner = None
        bullets.clear(); rocks.clear()
        for p in players.values():
            p["score"] = 0
            spawn(p)
    if not winner:
        update()
    draw()
    clock.tick(60)
pygame.quit()
