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
uniform vec3 off, size, cam; uniform float aspect, spin, tilt;
out float light, dist;
void main(){
  mat3 r = mat3(cos(spin),0,-sin(spin), 0,1,0, sin(spin),0,cos(spin));
  mat3 rx = mat3(1,0,0, 0,cos(tilt),sin(tilt), 0,-sin(tilt),cos(tilt));
  vec3 v = r*rx*(in_pos*size) + off - cam;
  float c = 0.940, s = 0.342;
  float y = v.y*c + v.z*s, z = -v.y*s + v.z*c;
  float f = min(1.8, 2.6*aspect);
  gl_Position = vec4(v.x*f/aspect, y*f, 1.008*z - 1.004, z);
  vec3 nn = normalize(r*rx*(in_n/size));
  light = 0.32 + 0.18*nn.y + 0.65*max(dot(nn, normalize(vec3(0.4,0.8,-0.5))), 0.0);
  dist = z;
}""", fragment_shader="""
#version 330
in float light, dist; uniform vec3 color, fog; uniform float glow; out vec4 o;
void main(){
  vec3 c = color*mix(light, 1.25, glow);
  o = vec4(mix(c, fog, smoothstep(30.0, 90.0, dist)*(1.0-glow*0.6)), 1.0);
}""")
hud = ctx.program(vertex_shader="""
#version 330
in vec2 p; uniform vec4 rect; out vec2 uv;
void main(){ uv = p; gl_Position = vec4(rect.xy + p*rect.zw, 0.0, 1.0); }""",
fragment_shader="""
#version 330
in vec2 uv; uniform sampler2D t; out vec4 o;
void main(){ o = texture(t, uv); }""")

sky = ctx.program(vertex_shader="""
#version 330
in vec2 p; out vec2 uv;
void main(){ uv = p; gl_Position = vec4(p*2.0-1.0, 0.0, 1.0); }""", fragment_shader="""
#version 330
in vec2 uv; uniform vec3 top, fog; uniform float horizon, aspect; out vec4 o;
void main(){
  vec3 c = mix(fog, top, clamp((uv.y-horizon)/(1.0-horizon), 0.0, 1.0));
  float d = length((uv - vec2(0.72, horizon+0.08))*vec2(aspect, 1.0));
  o = vec4(c + vec3(1.0,0.8,0.5)*(smoothstep(0.045, 0.035, d) + 0.25*exp(-d*9.0)), 1.0);
}""")
SKY = ctx.vertex_array(sky, [(ctx.buffer(array("f", [0,0, 1,0, 0,1, 1,1]).tobytes()), "2f", "p")])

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
cone = []
for j in range(12):
    a, b = j*math.pi/6, (j+1)*math.pi/6
    m = (a+b)/2
    for v in ((0, .5, 0), (.5*math.cos(a), -.5, .5*math.sin(a)), (.5*math.cos(b), -.5, .5*math.sin(b))):
        cone += [*v, math.cos(m), .5, math.sin(m)]
CONE = mesh(cone)
QUAD = ctx.vertex_array(hud, [(ctx.buffer(array("f", [0,0, 1,0, 0,1, 1,1]).tobytes()), "2f", "p")])

def draw(m, x, y, z, sx, sy, sz, color, glow=0.0, spin=0.0, tilt=0.0):
    prog["off"].value = (x, y, z)
    prog["size"].value = (sx, sy, sz)
    prog["color"].value = color
    prog["glow"].value = glow
    prog["spin"].value = spin
    prog["tilt"].value = tilt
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
        self.objs, self.parts = [], []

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

    def burst(self, x, y, color, n, size=.14):
        for _ in range(n):
            self.parts.append([x, y, 0, random.uniform(-3, 3), random.uniform(0, 5),
                               random.uniform(-4, 2), random.uniform(.3, .8), color, size])

    def update(self, dt):
        for q in self.parts:
            q[0] += q[3]*dt; q[1] = max(0, q[1] + q[4]*dt); q[2] += q[5]*dt
            q[4] -= 9*dt; q[6] -= dt
        self.parts = [q for q in self.parts if q[6] > 0][-160:]
        if self.hp <= 0:
            return
        speed = min(36, 18 + self.dist/100)
        self.dist += speed*dt
        self.x += (self.lane*1.6 - self.x)*min(1, dt*22)
        if self.buffer > 0 and self.y <= 0.15:
            self.vy, self.buffer = 10.5, 0
            JUMP.play()
            self.burst(self.x, .1, (.8, .75, .65), 14)
        self.buffer -= dt
        self.vy -= 32*dt
        self.y = max(0, self.y + self.vy*dt)
        if self.y == 0:
            self.vy = max(0, self.vy)
        if self.y == 0 and random.random() < dt*30:
            self.burst(self.x, .1, (.75, .65, .5), 1, .1)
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
                    self.burst(x, .8, (1, .9, .2), 14)
                elif kind == "barrier" and self.y > 0.8:
                    continue
                elif kind == "enemy" and self.y > 0.8 and self.vy < 0:
                    self.score += 50
                    self.vy = 8
                    self.burst(x, .9, (.8, .3, 1), 40, .2)
                    COIN.play()
                elif time.time() > self.safe:
                    self.hp -= 1
                    self.safe = time.time() + 1.5
                    HIT.play()
                    self.burst(self.x, 1, (1, .4, .1), 45, .22)
                else:
                    continue
                self.objs.remove(o)
            elif o[2] < -10:
                self.objs.remove(o)

ZONE = 260
#        sky top           fog / horizon      ground
ZONES = [((.05,.02,.18), (.45,.16,.45), (.11,.10,.18)),   # city at night
         ((.20,.52,.90), (.75,.88,.92), (.22,.48,.16)),   # forest
         ((.22,.40,.75), (.80,.86,.95), (.85,.89,.95)),   # snowy mountains
         ((.02,.02,.04), (.06,.04,.05), (.14,.12,.12)),   # tunnel
         ((.35,.45,.80), (1.0,.66,.42), (.82,.60,.32))]   # desert sunset

def scenery(kind, z, m, side, pc):
    r = (m*37 + side*11) % 13
    if kind == 0:
        h, neon = 4 + r*.6, COLORS[r % 4]
        draw(CUBE, side*6.5, h/2-1, z, 3.6, h, 5, (.12, .1, .3))
        for yy in range(1, int(h)-1, 2):
            draw(CUBE, side*4.66, yy, z, .08, .35, 4, neon, 1)
        draw(CUBE, side*3.6, 1.5, z, .1, 3, .1, (.3, .3, .4))
        draw(BALL, side*3.6, 3.1, z, .35, .35, .35, (1, .9, .6), 1)
    elif kind == 1:
        for x, dz, sc in ((4.0 + r*.12, 0, 1.0), (7 + r*.2, 3, 1.5)):
            draw(CUBE, side*x, .5*sc, z+dz, .35, 1.2*sc, .35, (.4, .24, .12))
            for k in range(3):
                draw(CONE, side*x, (1.4 + k*.65)*sc, z+dz, (2.3-k*.55)*sc, 1.4*sc, (2.3-k*.55)*sc, (.08+k*.03, .34+k*.08, .12))
        draw(BALL, side*(3.2 + r*.05), .05, z+2, .5, .35, .5, (.3, .55, .2))
        draw(BALL, side*(3.0 + r*.07), .3, z+4, .16, .16, .16, COLORS[r % 4], .6)
    elif kind == 2:
        h = 7 + r*.8
        x = side*(11 + r % 4)
        draw(CONE, x, h/2-.5, z, h*1.3, h, 8, (.34, .38, .48))
        draw(CONE, x, h*.82-.5, z-.03, h*.49, h*.37, 3.05, (.97, .98, 1))
        draw(CONE, side*(3.8 + r*.1), 1, z+3, 1.3, 2.2, 1.3, (.7, .82, .86))
    elif kind == 3:
        draw(CUBE, side*4.4, 3, z, .8, 7, 6.1, (.28, .2, .18) if m % 2 else (.23, .17, .16))
        draw(CUBE, 0, 6.6, z, 9.6, .5, 6.1, (.18, .14, .14))
        draw(CUBE, side*3.95, 3.2, z, .08, .25, 2.2, (1, .7, .25), 1)
        draw(CUBE, 0, 6.3, z, 1.6, .08, .5, (1, .95, .8), 1)
    else:
        if r % 3 == 0:
            x = side*(4.2 + r*.15)
            draw(BALL, x, 1.1, z, .6, 2.4, .6, (.18, .5, .25))
            draw(BALL, x+.45, 1.5, z, .8, .3, .3, (.18, .5, .25))
            draw(BALL, x+.75, 1.85, z, .3, .9, .3, (.18, .5, .25))
        draw(CONE, side*(12 + r % 5), 2, z, 9, 5 + r % 3, 7, (.75, .46, .25))
        draw(BALL, side*(3.4 + r*.1), 0, z+3, .7, .4, .7, (.6, .4, .26))

def bone(a, b, thick, color):
    dy, dz = b[1]-a[1], b[2]-a[2]
    draw(BALL, (a[0]+b[0])/2, (a[1]+b[1])/2, (a[2]+b[2])/2, thick, math.hypot(dy, dz)+thick*.6, thick, color, 0, 0, math.atan2(dz, dy))

def runner(p):
    x, ph, air = p.x, p.dist*1.15, p.y > 0
    y = p.y + (0 if air else abs(math.sin(ph))*.12)
    skin, pants = (.93, .70, .52), (.16, .22, .45)
    for s, o in ((-1, 0), (1, math.pi)):
        hip = .35*s if air else math.sin(ph+o)*.85
        knee = 1.5 if air else .25 + max(0, math.cos(ph+o))*1.5
        h = (x+s*.19, y+.9, 0)
        k = (h[0], h[1]-math.cos(hip)*.45, h[2]+math.sin(hip)*.45)
        f = (h[0], k[1]-math.cos(hip-knee)*.45, k[2]+math.sin(hip-knee)*.45)
        bone(h, k, .28, pants)
        bone(k, f, .21, pants)
        draw(BALL, f[0], f[1], f[2]+.1, .24, .17, .44, (.97, .97, .97))
        arm = -2.2 if air else -hip*.9
        sh = (x+s*.43, y+1.55, .12)
        el = (x+s*.52, sh[1]-math.cos(arm)*.34, sh[2]+math.sin(arm)*.34)
        hand = (el[0], el[1]-math.cos(arm+1.4)*.32, el[2]+math.sin(arm+1.4)*.32)
        bone(sh, el, .2, p.color)
        bone(el, hand, .15, skin)
    bone((x, y+.92, 0), (x, y+1.62, .18), .58, p.color)
    draw(BALL, x, y+1.3, -.24, .48, .62, .3, (.2, .14, .35))
    draw(BALL, x, y+1.96, .24, .48, .52, .48, skin)
    draw(BALL, x, y+2.05, .2, .53, .42, .53, (.2, .1, .06))
    draw(BALL, x, y+2.18, .24, .55, .26, .55, p.color)

def scene(p, i, n):
    w = W//n
    ctx.viewport = ctx.scissor = (i*w, 0, w, H)
    ctx.disable(moderngl.DEPTH_TEST | moderngl.BLEND)
    a = p.dist/ZONE
    cur, mix = int(a), min(1, (a % 1)*6) if a >= 1 else 1
    old, new = ZONES[(cur-1) % 5], ZONES[cur % 5]
    top, fog, ground = (tuple(u + (v-u)*mix for u, v in zip(o, q)) for o, q in zip(old, new))
    sky["top"].value, sky["fog"].value = top, fog
    sky["horizon"].value = .5 + .18*min(1.8, 2.6*w/H)
    sky["aspect"].value = w/H
    SKY.render(moderngl.TRIANGLE_STRIP)
    ctx.enable(moderngl.DEPTH_TEST)
    shake = 0.15 if p.safe - time.time() > 1.2 else 0
    prog["cam"].value = (p.x*0.45 + random.uniform(-shake, shake), 4.2 + p.y*0.25, -7.0)
    prog["aspect"].value = w/H
    prog["fog"].value = fog
    t = time.time()
    draw(CUBE, 0, -0.6, 40, 60, 1, 110, ground)
    draw(CUBE, 0, -0.09, 40, 5.2, .04, 110, (.24, .2, .2))
    for x in (-1.6, 0, 1.6):
        for r in (-.45, .45):
            draw(CUBE, x+r, .01, 40, .08, .08, 110, (.8, .82, .9), .25)
    for k in range(30):
        z = k*3 - p.dist % 3 - 6
        for x in (-1.6, 0, 1.6):
            draw(CUBE, x, -0.05, z, 1.3, .06, .5, (.4, .26, .16))
    base = int(p.dist//6)
    for k in range(16):
        z, m = k*6 - p.dist % 6, k + base
        kind = int(m*6/ZONE) % 5
        for side in (-1, 1):
            scenery(kind, z, m, side, p.color)
        if kind == 3 and int((m-1)*6/ZONE) % 5 != 3:
            for side in (-1, 1):
                draw(CUBE, side*7, 4, z-3, 5, 10, 1, (.4, .36, .34))
            draw(CUBE, 0, 8, z-3, 10, 2.4, 1, (.4, .36, .34))
    if cur % 5 in (1, 2):
        leaf = (1, 1, 1) if cur % 5 == 2 else (.85, .75, .2)
        for k in range(40):
            draw(CUBE, (k*3.7 + math.sin(t+k)) % 14 - 7, 6 - (t*1.5 + k*.73) % 6,
                 (k*5.3 - p.dist) % 30 - 2, .07, .07, .07, leaf, .8, t*3+k)
    for q in p.parts:
        sz = q[8]*min(1, q[6]*3)
        draw(CUBE, q[0], q[1], q[2], sz, sz, sz, q[7], .7, q[6]*8)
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
    draw(BALL, p.x, .03, 0, 1.0 - min(.5, p.y*.25), .03, .8 - min(.4, p.y*.2), (.05, .04, .05))
    if t > p.safe or int(t*12) % 2:
        runner(p)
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
