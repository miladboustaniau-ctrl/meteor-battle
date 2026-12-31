import pygame, moderngl, socket, math, random, time, sys
from array import array
import arabic_reshaper
from bidi.algorithm import get_display

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 5005))
sock.setblocking(False)
if sys.platform == "win32":
    import ctypes
    ctypes.windll.user32.SetProcessDPIAware()
pygame.mixer.pre_init(44100, -16, 1, 256, allowedchanges=0)
pygame.init()
pygame.display.set_mode((0, 0), pygame.OPENGL | pygame.DOUBLEBUF | pygame.FULLSCREEN, vsync=1)
W, H = pygame.display.get_surface().get_size()
ctx = moderngl.create_context()
clock = pygame.time.Clock()

prog = ctx.program(vertex_shader="""
#version 330
in vec3 in_pos; in vec3 in_n;
uniform vec3 off, size, cam; uniform float aspect, spin;
out float light, dist;
void main(){
  mat3 r = mat3(cos(spin),0,-sin(spin), 0,1,0, sin(spin),0,cos(spin));
  vec3 v = r*(in_pos*size) + off - cam;
  float c = 0.940, s = 0.342;
  float y = v.y*c + v.z*s, z = -v.y*s + v.z*c;
  float f = min(1.8, 2.6*aspect);
  gl_Position = vec4(v.x*f/aspect, y*f, 1.008*z - 1.004, z);
  light = 0.45 + 0.55*max(dot(r*in_n, normalize(vec3(0.4,0.8,-0.5))), 0.0);
  dist = z;
}""", fragment_shader="""
#version 330
in float light, dist; uniform vec3 color; uniform float glow; out vec4 o;
void main(){
  vec3 c = color*mix(light, 1.25, glow);
  o = vec4(mix(c, vec3(0.09,0.04,0.22), smoothstep(25.0, 85.0, dist)*(1.0-glow*0.6)), 1.0);
}""")
hud = ctx.program(vertex_shader="""
#version 330
in vec2 p; uniform vec4 rect; out vec2 uv;
void main(){ uv = p; gl_Position = vec4(rect.xy + p*rect.zw, 0.0, 1.0); }""",
fragment_shader="""
#version 330
in vec2 uv; uniform sampler2D t; out vec4 o;
void main(){ o = texture(t, uv); }""")

def mesh(data):
    return ctx.vertex_array(prog, [(ctx.buffer(array("f", data).tobytes()), "3f 3f", "in_pos", "in_n")])

cube = []
for axis in range(3):
    for s in (-1, 1):
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, -1), (1, 1), (-1, 1)):
            v, n = [0, 0, 0], [0, 0, 0]
            v[axis], v[(axis+1) % 3], v[(axis+2) % 3], n[axis] = s*0.5, a*0.5, b*0.5, s
            cube += v + n
CUBE = mesh(cube)
ball = []
def sp(i, j):
    a, b = math.pi*i/10 - math.pi/2, math.pi*j/8
    n = [math.cos(a)*math.cos(b), math.sin(a), math.cos(a)*math.sin(b)]
    return [c*0.5 for c in n] + n
for i in range(10):
    for j in range(16):
        for q in ((i, j), (i+1, j), (i+1, j+1), (i, j), (i+1, j+1), (i, j+1)):
            ball += sp(*q)
BALL = mesh(ball)
QUAD = ctx.vertex_array(hud, [(ctx.buffer(array("f", [0,0, 1,0, 0,1, 1,1]).tobytes()), "2f", "p")])

def draw(m, x, y, z, sx, sy, sz, color, glow=0.0, spin=0.0):
    prog["off"].value = (x, y, z)
    prog["size"].value = (sx, sy, sz)
    prog["color"].value = color
    prog["glow"].value = glow
    prog["spin"].value = spin
    m.render(moderngl.TRIANGLES)

font = pygame.font.SysFont("tahoma", max(22, H//28), bold=True)
texts = {}

def text(msg, cx, y):
    if msg not in texts:
        if len(texts) > 300:
            for t in texts.values():
                t.release()
            texts.clear()
        img = font.render(get_display(arabic_reshaper.reshape(msg)), True, (255, 255, 255))
        texts[msg] = ctx.texture(img.get_size(), 4, pygame.image.tobytes(img.convert_alpha(), "RGBA", True))
    t = texts[msg]
    ctx.viewport, ctx.scissor = (0, 0, W, H), None
    ctx.disable(moderngl.DEPTH_TEST)
    ctx.enable(moderngl.BLEND)
    hud["rect"].value = ((cx - t.width/2)/W*2 - 1, 1 - (y + t.height)/H*2, t.width/W*2, t.height/H*2)
    t.use()
    QUAD.render(moderngl.TRIANGLE_STRIP)

def tone(f1, f2, sec, vol=0.3):
    n, ph, out = int(44100*sec), 0.0, array("h")
    for i in range(n):
        ph += 2*math.pi*(f1 + (f2-f1)*i/n)/44100
        out.append(int(32000*vol*math.sin(ph)*(1 - i/n)))
    return out

snd = lambda a: pygame.mixer.Sound(buffer=a.tobytes())
JUMP, COIN, HIT, MOVE = snd(tone(300, 800, .18)), snd(tone(1200, 1700, .12, .2)), snd(tone(200, 40, .4, .6)), snd(tone(500, 300, .07, .15))
song = array("h")
for i, n in enumerate((0, 7, 12, 7, 3, 10, 15, 10, 5, 12, 17, 12, -2, 5, 10, 5)):
    f = 220*2**(n/12)
    lead, bass = tone(f, f, .15, .12), tone(f/4, f/4, .15, .18 if i % 2 == 0 else .08)
    song.extend(array("h", (a+b for a, b in zip(lead, bass))))
snd(song).play(-1)

COLORS = [(1, .25, .45), (.2, .75, 1), (1, .8, .15), (.35, 1, .45)]
players = {}

class Player:
    def __init__(self, color):
        self.color, self.last, self.seen = color, None, time.time()
        self.reset()

    def reset(self):
        self.lane, self.x, self.y, self.vy, self.buffer = 0, 0.0, 0.0, 0.0, 0.0
        self.hp, self.score, self.dist, self.safe, self.next = 3, 0, 0.0, 0.0, 1.0
        self.objs = []

    def press(self, left, right, jump):
        if self.hp <= 0:
            if jump:
                self.reset()
            return
        if left or right:
            self.lane = max(-1, min(1, self.lane + right - left))
            MOVE.play()
        if jump:
            self.buffer = 0.3

    def update(self, dt):
        if self.hp <= 0:
            return
        speed = min(36, 18 + self.dist/100)
        self.dist += speed*dt
        self.x += (self.lane*1.6 - self.x)*min(1, dt*22)
        if self.buffer > 0 and self.y <= 0.15:
            self.vy, self.buffer = 10.5, 0
            JUMP.play()
        self.buffer -= dt
        self.vy -= 32*dt
        self.y = max(0, self.y + self.vy*dt)
        if self.y == 0:
            self.vy = max(0, self.vy)
        self.next -= dt
        if self.next <= 0:
            self.next = max(0.6, 1.1 - self.dist/3000)
            kind = random.choices(["barrier", "train", "coin", "enemy"], [3, 2, 3, 2])[0]
            lane = random.choice((-1.6, 0, 1.6))
            for i in range(4 if kind == "coin" else 1):
                self.objs.append([kind, lane, 75 + i*2])
        for o in self.objs[:]:
            kind, x, old = o
            o[2] -= (speed + (7 if kind == "enemy" else 0))*dt
            depth = 6 if kind == "train" else 0.6
            if o[2] < 0.6 and o[2] + depth > 0 and abs(x - self.x) < 0.9:
                if kind == "coin":
                    self.score += 10
                    COIN.play()
                elif kind == "barrier" and self.y > 0.8:
                    continue
                elif kind == "enemy" and self.y > 0.8 and self.vy < 0:
                    self.score += 50
                    self.vy = 8
                    COIN.play()
                elif time.time() > self.safe:
                    self.hp -= 1
                    self.safe = time.time() + 1.5
                    HIT.play()
                else:
                    continue
                self.objs.remove(o)
            elif o[2] < -10:
                self.objs.remove(o)

def scene(p, i, n):
    w = W//n
    ctx.viewport = ctx.scissor = (i*w, 0, w, H)
    ctx.enable(moderngl.DEPTH_TEST)
    ctx.disable(moderngl.BLEND)
    ctx.clear(0.09, 0.04, 0.22, viewport=ctx.viewport)
    shake = 0.12 if p.safe - time.time() > 1.2 else 0
    prog["cam"].value = (p.x*0.45 + random.uniform(-shake, shake), 4.2 + p.y*0.25, -7.0)
    prog["aspect"].value = w/H
    t = time.time()
    draw(BALL, 14, 13, 80, 12, 12, 1, (1, .45, .55), 1)
    draw(CUBE, 0, -0.6, 40, 5.4, 1, 110, (.13, .12, .22))
    for x in (-2.5, -.8, .8, 2.5):
        draw(CUBE, x, -0.08, 40, .07, .05, 110, p.color, 1)
    for k in range(30):
        z = k*3 - p.dist % 3 - 6
        for x in (-1.6, 0, 1.6):
            draw(CUBE, x, -0.09, z, 1.1, .04, .5, (.25, .22, .4))
    base = int(p.dist//9)
    for k in range(11):
        z, m = k*9 - p.dist % 9, k + base
        for side in (-1, 1):
            h = 4 + (m*7 + side*3) % 7
            neon = COLORS[(m + side) % 4]
            draw(CUBE, side*6, h/2 - 1, z, 3.4, h, 6, (.12, .1, .3))
            for yy in range(1, h - 1, 2):
                draw(CUBE, side*4.27, yy, z, .08, .35, 4.5, neon, 1)
        if m % 4 == 0:
            draw(CUBE, 0, 6, z, 8.6, .18, .18, p.color, 1)
    for kind, x, z in p.objs:
        if kind == "train":
            draw(CUBE, x, 1.3, z+3, 1.4, 2.4, 6, (.85, .15, .35))
            draw(CUBE, x, 1.8, z-.02, 1.1, .7, .05, (.5, .95, 1), 1)
            for s in (-.45, .45):
                draw(BALL, x+s, .5, z, .25, .25, .15, (1, .95, .6), 1)
        elif kind == "barrier":
            draw(CUBE, x, .65, z, 1.35, .35, .25, (1, .65, .05), .6)
            for s in (-.6, .6):
                draw(CUBE, x+s, .35, z, .14, .7, .2, (.7, .7, .8))
        elif kind == "coin":
            draw(BALL, x, .8, z, .6, .6, .14, (1, .85, .1), .5, t*6)
        else:
            y = .75 + math.sin(t*8)*.12
            draw(BALL, x, y, z, 1.1, 1.0, 1.0, (.55, .15, .8))
            for s in (-.22, .22):
                draw(BALL, x+s, y+.1, z-.48, .22, .22, .12, (1, .1, .1), 1)
            draw(CUBE, x, y+.55, z, 1.8, .07, .25, (.8, .8, .9), 0, t*25)
    draw(CUBE, p.x, -.04, 0, .9, .03, .7, (.03, .02, .08))
    if t > p.safe or int(t*12) % 2:
        x, y = p.x, p.y
        swing = math.sin(p.dist*1.7)*.35 if y == 0 else .3
        for s, k in ((-1, swing), (1, -swing)):
            draw(CUBE, x+s*.18, y+.3, k, .22, .6, .25, (.15, .2, .45))
            draw(CUBE, x+s*.18, y+.05, k+.08, .26, .14, .4, (1, 1, 1))
            draw(BALL, x+s*.48, y+.95, -k, .2, .55, .25, (.95, .72, .55))
        draw(BALL, x, y+1.0, 0, .8, .95, .55, p.color)
        draw(CUBE, x, y+1.05, -.33, .42, .5, .2, (.15, .1, .3))
        draw(BALL, x, y+1.67, 0, .52, .52, .52, (.95, .72, .55))
        draw(BALL, x, y+1.78, -.04, .58, .4, .58, p.color)
    cx = i*w + w/2
    text(f"امتیاز {p.score + int(p.dist)}", cx, 20)
    text("♥ "*p.hp if p.hp > 0 else "باختی! برای شروع دوباره بپر", cx, 30 + font.get_height())

def network():
    while True:
        try:
            data, addr = sock.recvfrom(64)
            counts = [int(n) for n in data.decode().split(",")]
        except BlockingIOError:
            return
        except (OSError, ValueError):
            continue
        if len(counts) != 3:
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
    dt = min(clock.tick(120)/1000, 0.05)
    for e in pygame.event.get():
        if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
            running = False
    network()
    for ip in [ip for ip, p in players.items() if time.time() - p.seen > 5]:
        del players[ip]
    ctx.viewport, ctx.scissor = (0, 0, W, H), None
    ctx.clear(0.09, 0.04, 0.22)
    for i, p in enumerate(players.values()):
        p.update(dt)
        scene(p, i, len(players))
    for i in range(1, len(players)):
        x = i*(W//len(players))
        ctx.clear(1, 1, 1, viewport=(x-2, 0, 4, H))
    if not players:
        text("دونده‌ی قهرمان", W/2, H*0.35)
        text("گوشی را به هات‌اسپات وصل کنید و دسته را باز کنید", W/2, H*0.47)
        text("192.168.137.1", W/2, H*0.57)
    pygame.display.flip()
pygame.quit()
