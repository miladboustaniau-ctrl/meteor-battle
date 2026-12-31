import pygame, socket, math, random, time
import arabic_reshaper
from bidi.algorithm import get_display

W, H, PORT = 1280, 720, 5005
HOR, GROUND, CAM, FAR = 250, 640, 7.0, 70.0
COLORS = [(255, 77, 109), (60, 190, 255), (255, 200, 50), (100, 230, 110)]

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", PORT))
sock.setblocking(False)
pygame.init()
screen = pygame.display.set_mode((W, H), pygame.SCALED | pygame.FULLSCREEN, vsync=1)
clock = pygame.time.Clock()
F = pygame.font.SysFont("tahoma", 22, bold=True)
BIG = pygame.font.SysFont("tahoma", 34, bold=True)
players = {}

def text(surf, msg, font, pos, color=(255, 255, 255)):
    msg = get_display(arabic_reshaper.reshape(msg))
    for off, col in ((2, (0, 0, 0)), (0, color)):
        img = font.render(msg, True, col)
        surf.blit(img, img.get_rect(center=(pos[0]+off, pos[1]+off)))

class Player:
    def __init__(self, color):
        self.color, self.last = color, None
        self.seen = time.time()
        self.reset()

    def reset(self):
        self.lane, self.x, self.y, self.vy = 0, 0.0, 0.0, 0.0
        self.hp, self.score, self.dist, self.safe = 3, 0, 0.0, 0.0
        self.objs, self.shots, self.next, self.cool = [], [], 1.0, 0.0

    def press(self, left, right, jump, fire):
        if self.hp <= 0:
            if jump:
                self.reset()
            return
        self.lane = max(-1, min(1, self.lane + right - left))
        if jump and self.y == 0:
            self.vy = 9.0
        if fire and time.time() > self.cool:
            self.cool = time.time() + 0.3
            self.shots.append([self.lane, 0.5])

    def hurt(self):
        if time.time() > self.safe:
            self.hp -= 1
            self.safe = time.time() + 1.5

    def update(self, dt):
        if self.hp <= 0:
            return
        speed = min(34, 16 + self.dist/120)
        self.dist += speed*dt
        self.x += (self.lane - self.x)*min(1, dt*14)
        self.vy -= 26*dt
        self.y = max(0, self.y + self.vy*dt)
        if self.y == 0:
            self.vy = 0
        self.next -= dt
        if self.next <= 0:
            self.next = max(0.55, 1.1 - self.dist/3000)
            kind = random.choices(["barrier", "train", "coin", "enemy"], [3, 2, 3, 2])[0]
            self.objs.append([kind, random.choice((-1, 0, 1)), FAR])
        for s in self.shots[:]:
            s[1] += 60*dt
            for o in self.objs:
                if o[0] == "enemy" and o[1] == s[0] and abs(o[2]-s[1]) < 2.5:
                    self.objs.remove(o)
                    self.shots.remove(s)
                    self.score += 50
                    break
            else:
                if s[1] > FAR:
                    self.shots.remove(s)
        for o in self.objs[:]:
            kind, lane, old = o
            o[2] -= (speed + (8 if kind == "enemy" else 0))*dt
            if old > 0 >= o[2] - 0.5 and abs(lane - self.x) < 0.5:
                if kind == "coin":
                    self.score += 10
                    self.objs.remove(o)
                    continue
                if not (kind == "barrier" and self.y > 0.9):
                    self.hurt()
                    self.objs.remove(o)
                    continue
            if o[2] < -5:
                self.objs.remove(o)

def draw(p, v):
    w = v.get_width()
    lw = min(w*0.29, 210)

    def pt(x, y, z):
        s = CAM/(CAM + max(z, -4))
        return (w/2 + x*lw*s, HOR + (GROUND - HOR - y*110)*s)

    def quad(col, *pts):
        pygame.draw.polygon(v, col, [pt(*q) for q in pts])

    def box(x, z, wide, high, deep, col, base=0):
        a, b, top = x-wide/2, x+wide/2, base+high
        side = a if x > 0 else b
        dark = [c*0.6 for c in col]
        quad(dark, (side, base, z), (side, top, z), (side, top, z+deep), (side, base, z+deep))
        quad([min(255, c*1.25) for c in col], (a, top, z), (b, top, z), (b, top, z+deep), (a, top, z+deep))
        quad(col, (a, base, z), (b, base, z), (b, top, z), (a, top, z))

    for i in range(10):
        v.fill((60+i*18, 140+i*10, 235), (0, i*HOR//10, w, HOR//10+1))
    pygame.draw.circle(v, (255, 240, 170), (w*0.8, 110), 34)
    v.fill((95, 170, 90), (0, HOR, w, H-HOR))
    quad((125, 108, 96), (-1.6, 0, -4), (1.6, 0, -4), (1.6, 0, FAR), (-1.6, 0, FAR))
    off = p.dist % 3
    for i in range(22, -1, -1):
        z = i*3 - off
        for lane in (-1, 0, 1):
            quad((85, 62, 48), (lane-0.4, 0, z), (lane+0.4, 0, z), (lane+0.4, 0, z+1), (lane-0.4, 0, z+1))
    for lane in (-1, 0, 1):
        for r in (-0.28, 0.28):
            pygame.draw.line(v, (210, 215, 225), pt(lane+r, 0, -3), pt(lane+r, 0, FAR), 3)
    off = p.dist % 12
    for i in range(6, -1, -1):
        z, n = i*12 - off, i + int(p.dist//12)
        for side in (-3.0, 3.0):
            col = ((230, 130, 100), (240, 200, 110), (150, 140, 220), (110, 190, 200))[(n + int(side)) % 4]
            box(side, z, 1.8, 2.2 + (n*7 % 4)*0.6, 8, col)
    for kind, lane, z in sorted(p.objs, key=lambda o: -o[2]):
        if z < -3:
            continue
        s = CAM/(CAM + z)
        if kind == "train":
            box(lane, z, 0.85, 2.0, 4, (200, 60, 70))
            box(lane, z-0.05, 0.6, 0.6, 0.01, (170, 225, 255), 1.1)
        elif kind == "barrier":
            box(lane-0.35, z, 0.1, 0.5, 0.2, (90, 90, 100))
            box(lane+0.35, z, 0.1, 0.5, 0.2, (90, 90, 100))
            box(lane, z, 0.85, 0.3, 0.2, (255, 170, 30), 0.45)
        elif kind == "coin":
            c = pt(lane, 0.6, z)
            rw = 22*s*(0.3 + 0.7*abs(math.sin(time.time()*5 + z*0.2)))
            pygame.draw.ellipse(v, (255, 210, 30), (c[0]-rw, c[1]-22*s, rw*2, 44*s))
        else:
            c = pt(lane, 0.9 + math.sin(time.time()*6)*0.15, z)
            pygame.draw.circle(v, (110, 40, 160), c, 60*s)
            for d in (-22, 22):
                pygame.draw.circle(v, (255, 255, 255), (c[0]+d*s, c[1]-10*s), 15*s)
                pygame.draw.circle(v, (220, 0, 0), (c[0]+d*s, c[1]-8*s), 7*s)
                pygame.draw.polygon(v, (80, 20, 120), [(c[0]+d*s, c[1]-48*s), (c[0]+d*2.6*s, c[1]-90*s), (c[0]+d*2*s, c[1]-30*s)])
    for lane, z in p.shots:
        c = pt(lane, 0.8, z)
        s = CAM/(CAM + z)
        pygame.draw.circle(v, p.color, c, 18*s + 2)
        pygame.draw.circle(v, (255, 255, 255), c, 9*s + 1)
    gx, gy = pt(p.x, 0, 0)
    pygame.draw.ellipse(v, (60, 50, 45), (gx-38, gy-10, 76, 20))
    if time.time() > p.safe or int(time.time()*10) % 2:
        x, y = pt(p.x, p.y, 0)
        run = math.sin(p.dist*1.6)*16 if p.y == 0 else 14
        for side, k in ((-1, run), (1, -run)):
            pygame.draw.line(v, (40, 50, 90), (x+side*12, y-50), (x+side*18, y-8-max(0, k)), 15)
            pygame.draw.line(v, (240, 190, 150), (x+side*22, y-92), (x+side*40, y-60+k), 11)
        pygame.draw.rect(v, p.color, (x-26, y-104, 52, 60), border_radius=16)
        pygame.draw.rect(v, [c*0.6 for c in p.color], (x-16, y-94, 32, 36), border_radius=10)
        pygame.draw.circle(v, (240, 190, 150), (x, y-124), 21)
        pygame.draw.circle(v, (50, 30, 25), (x, y-129), 20)
        pygame.draw.rect(v, p.color, (x-22, y-148, 44, 14), border_radius=7)
    pygame.draw.rect(v, p.color, (0, 0, w, H), 5)
    text(v, f"امتیاز {p.score + int(p.dist)}", F, (w/2, 34))
    for i in range(p.hp):
        pygame.draw.circle(v, p.color, (w/2 - 30 + i*30, 68), 10)
    if p.hp <= 0:
        text(v, "باختی!", BIG, (w/2, H/2 - 25))
        text(v, "پرش = شروع دوباره", F, (w/2, H/2 + 25))

def network():
    while True:
        try:
            data, addr = sock.recvfrom(64)
            counts = [int(n) for n in data.decode().split(",")]
        except BlockingIOError:
            return
        except (OSError, ValueError):
            continue
        if len(counts) != 4:
            continue
        p = players.get(addr[0])
        if not p:
            if len(players) >= 4:
                continue
            used = [q.color for q in players.values()]
            p = players[addr[0]] = Player(next(c for c in COLORS if c not in used))
        p.seen = time.time()
        if p.last:
            new = [1 if a > b else 0 for a, b in zip(counts, p.last)]
            if any(new):
                p.press(*new)
        p.last = counts

running = True
while running:
    dt = min(clock.tick(60)/1000, 0.05)
    for e in pygame.event.get():
        if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
            running = False
    network()
    for ip in [ip for ip, p in players.items() if time.time() - p.seen > 5]:
        del players[ip]
    screen.fill((20, 24, 55))
    for i, p in enumerate(players.values()):
        p.update(dt)
        width = W//len(players)
        draw(p, screen.subsurface((i*width, 0, width, H)))
    if not players:
        text(screen, "دونده‌ی قهرمان", BIG, (W/2, H/2 - 50))
        text(screen, "گوشی را به هات‌اسپات وصل کنید و دسته را باز کنید", F, (W/2, H/2 + 10))
        text(screen, "192.168.137.1", F, (W/2, H/2 + 55))
    pygame.display.flip()
pygame.quit()
