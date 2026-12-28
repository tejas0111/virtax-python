"""24 fps motion graphics from the checked release storyboard. --preview makes a contact sheet."""
import functools, json, math, os, subprocess as sp, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from capture import here, evidence

os.chdir(here)
facts = json.loads(Path('scenes.json').read_text())
assert evidence() == {k: v for k, v in facts.items() if k != 'scenes'}
scenes = facts['scenes']
fps = 24
total = sum(s['seconds'] for s in scenes)
W, H = 1920, 1080

ink = '#082623'
dark = '#061e1d'
panel = '#10342f'
rule = '#285149'
white = '#f8f6ea'
mint = '#99f8c4'
muted = '#a1c1b6'
coral = '#ff9577'
gold = '#fee1a1'
navy = '#0b2b28'

def clip(t):
    return max(0.0, min(1.0, t))
def ease(t):
    return 1 - (1 - clip(t)) ** 4
def smooth(t):
    return (3 - 2 * clip(t)) * clip(t) ** 2

@functools.lru_cache(256)
def face(size, style):
    name = {'mono': 'IBMPlexMono-Medium', 'serif': 'Newsreader'}.get(style, 'Inter')
    f = ImageFont.truetype('../film/fonts/' + name + '.ttf', size)
    if name == 'Inter':
        f.set_variation_by_axes([28, 680 if style == 'bold' else 510])
    if name == 'Newsreader':
        f.set_variation_by_axes([440, 48])
    return f

d = None
t = 0.0

def txt(x, y, s, z=36, c=white, style='bold', anchor='mm', w=1740):
    s = str(s)
    while face(z, style).getlength(s) > w:
        z -= 1
    assert z >= 18, (s, z)
    d.text((round(x), round(y)), s, font=face(z, style), fill=c, anchor=anchor)

def mono(x, y, s, z=29, c=muted, anchor='mm', w=1740):
    txt(x, y, s, z, c, 'mono', anchor, w)

def box(x, y, w, h, fill=panel, stroke=None, r=24):
    d.rounded_rectangle((round(x), round(y), round(x + w), round(y + h)), r, fill, stroke, 3)

def line(x, y, a, b, color=rule, z=5):
    d.line((x, y, a, b), color, z)

def dot(x, y, r, c):
    d.ellipse((x - r, y - r, x + r, y + r), c)

def check(x, y, ok=True, r=32):
    dot(x, y, r, mint if ok else coral)
    w = max(3, int(r * .16))
    q = r * .43
    if ok:
        d.line([(x - q, y), (x - q * .18, y + q * .75), (x + q * 1.16, y - q * .77)], dark, w, joint='curve')
    else:
        line(x - q, y - q, x + q, y + q, dark, w)
        line(x - q, y + q, x + q, y - q, dark, w)

def badge(x, y, s, c=mint):
    w = len(s) * 15 + 72
    box(x - w / 2, y - 26, w, 52, c, None, 26)
    mono(x, y, s, 24, dark, 'mm', w - 12)

def title(s, k=''):
    if k:
        mono(960, 178, k, 24, mint, 'mm', 1700)
    txt(960, 282 + 42 * (1 - ease(t / .7)), s, 86, white, 'serif', 'mm', 1700)

def packet(x, y, v, c=mint):
    box(x - 92, y - 38, 184, 76, c, None, 14)
    mono(x, y, v, 26, dark, 'mm', 170)

def flow(x, y, a, b, offset=0):
    line(x, y, a, b, rule, 5)
    for j in range(3):
        u = (t * .55 + j / 3 + offset) % 1
        dot(x + (a - x) * u, y + (b - y) * u, 8, mint)

def mark(x, y, size=1):
    for j in range(3):
        a = x + j * 15 * size
        d.polygon([(a, y), (a + 10 * size, y), (a + 24 * size, y + 30 * size), (a + 14 * size, y + 30 * size)], mint)

# background
base = Image.new('RGB', (W, H), dark)
bg = ImageDraw.Draw(base)
for y in range(H):
    frac = y / (H - 1)
    r = int(6 + 8 * frac)
    g = int(20 + 18 * frac)
    b = int(18 + 16 * frac)
    bg.line((0, y, W, y), (r, g, b))
for x in range(0, W, 56):
    for y in range(120, 930, 56):
        dot0 = (x, y)
        base.putpixel(dot0, (24, 52, 46))

def hook():
    p = ease((t - .25) / .9)
    txt(140, 280 + 30 * (1 - ease(t / .5)), 'Your app was healthy.', 104, white, 'serif', 'lm', 900)
    if t > .7:
        q = ease((t - .7) / .9)
        txt(140, 430 + 40 * (1 - q), 'Your rollback lost', 104, white, 'serif', 'lm', 900)
    if t > 1.35:
        r = ease((t - 1.35) / .9)
        txt(140, 580 + 50 * (1 - r), 'a customer’s order.', 112, coral, 'serif', 'lm', 900)
    box(1220, 250, 560, 470, panel, rule, 34)
    mono(1500, 318, 'RESTORED LEDGER', 28, muted, 'mm', 500)
    mono(1500, 410, 'order-42', 58, white, 'mm', 500)
    if t > 1.9:
        box(1260, 485, 480, 118, dark, coral, 20)
        mono(1500, 544, 'MISSING  /  NO CHANGE', 30, coral, 'mm', 460)
    mono(1500, 660, '1 OF 2 VISIBLE', 26, coral, 'mm', 500)

def intro():
    for j in range(4):
        y = 405 + j * 104
        u = ease((t - .06 * j) / 1.0)
        line(0, y, 1920, y, rule, 2)
        dot(1920 * u, y, 10, mint)
    box(220, 255, 1480, 520, dark, None, 0)
    mark(360, 395 - 110 * (1 - ease(t / .85)), 5)
    txt(690, 475, 'virtax', 220, white, 'bold', 'lm', 520)
    txt(1320, 495 + 95 * (1 - ease((t - .2) / .75)), 'Flow', 205, mint, 'serif', 'lm', 520)
    mono(960, 690, 'CHECKPOINT-NATIVE CORRECTNESS  /  PRODUCT RELEASE', 30, mint, 'mm', 1500)
    badge(960, 760, 'REAL CLUSTER EVIDENCE  /  BUILD 14b855de77d891b0', mint)

def network():
    title('Who remembers the order?', '01  /  TRANSACTION FLEET')
    box(560, 375, 1220, 410, ink, rule, 34)
    mono(1170, 432, 'ONE WORKER  /  THREE GUESTS  /  ONE EXTERNAL CLIENT', 25, muted, 'mm', 1180)
    # topology
    for i, (x, a) in enumerate([(395, 640), (900, 1040), (1280, 1420)]):
        flow(x, 595, a, 595, i * .07)
    nodes = [(255, 'Client', 'EXTERNAL', True), (780, 'Web', 'GUEST 01', False),
             (1160, 'DB', 'GUEST 02', False), (1540, 'Cache', 'GUEST 03', False)]
    for i, (x, name, role, ext) in enumerate(nodes):
        y = 595 + 72 * (1 - ease((t - .1 * i) / .75))
        box(x - 132, y - 92, 264, 184, mint if ext else panel, rule, 24)
        mono(x, y - 44, role, 22, ink if ext else muted, 'mm', 240)
        txt(x, y + 24, name, 58, dark if ext else white, 'bold', 'mm', 240)
    # live order stream
    mono(960, 845, 'LIVE ORDER STREAM', 24, muted, 'mm', 400)
    for i in range(8):
        x = 120 + (i * 230 + t * 150) % 1680
        packet(x, 905, 'ACK ' + str(facts['restored'] - i), gold if i == 0 else mint)

def compare_independent():
    title('Three different stopping points.', 'BACK-TO-BACK CHECKPOINTS  /  RESTORED LEDGERS')
    b2b = facts['b2b_lengths']
    box(110, 365, 820, 530, panel, rule, 32)
    mono(175, 430, f"BACK-TO-BACK  /  {facts['b2b_span_ms']/1000:.1f} s", 30, coral, 'lm', 300)
    scale = max(b2b.values())
    for j, tier in enumerate(('web', 'db', 'cache')):
        n = b2b[tier]
        yy = 525 + j * 118
        mono(175, yy, tier.upper(), 28, white, 'lm', 120)
        line(330, yy, 790, yy, rule, 16)
        p = ease((t - .12 * j) / 1.35)
        w = 420 * n / scale * p
        line(330, yy, 330 + w, yy, coral, 16)
        dot(330 + w, yy, 12, coral)
        txt(865, yy, f'{n:,}', 54, white, 'bold', 'rm', 120)
    box(990, 365, 820, 530, ink, rule, 32)
    mono(1055, 430, 'CLIENT CONFIRMATIONS', 30, muted, 'lm', 360)
    v = round(facts['b2b_end_acks'] * ease(t / 1.15))
    txt(1400, 590, f'{v:,}', 190, coral, 'bold', 'mm', 600)
    mono(1400, 760, 'ACKNOWLEDGED BY END OF CAPTURE', 26, white, 'mm', 600)

def loss_scene():
    title('What did the customer lose?', 'INDEPENDENT CHECKPOINTS  /  MISSING ORDERS')
    box(110, 345, 980, 560, panel, rule, 36)
    mono(600, 415, f"BACK-TO-BACK CONTROL  /  {facts['b2b_span_ms']/1000:.1f} s SPAN", 26, mint, 'mm', 600)
    v = round(facts['b2b_missing'] * ease(t / 0.9))
    txt(600, 560, f'{v:,}', 230, coral, 'bold', 'mm', 700)
    mono(600, 725, 'ORDERS LOST FROM EARLIEST TIER', 30, white, 'mm', 700)
    mono(600, 800, f"{facts['b2b_acks']} ACKS IN WINDOW  /  0 OF {facts['b2b_pre']} PRE-CAPTURE ACKS LOST", 22, muted, 'mm', 900)
    box(1120, 345, 690, 560, ink, rule, 36)
    mono(1465, 415, 'SEPARATE SPACED CAPTURE', 24, muted, 'mm', 420)
    txt(1465, 545, f"{facts['missing']:,}", 110, coral, 'bold', 'mm', 420)
    lo, hi = facts['missing_range']
    mono(1465, 645, f'ORDERS MISSING (IDs {lo:,}-{hi:,})', 22, white, 'mm', 420)
    mono(1465, 760, f"ENDS  WEB {facts['lengths'][0]:,}  /  DB {facts['lengths'][1]:,}", 20, muted, 'mm', 420)
    mono(1465, 800, f"CACHE {facts['lengths'][2]:,}", 20, muted, 'mm', 420)

def reject_scene():
    title('Can the restored stack write?', 'FRESH STACK  /  RESTORED LEDGER BYTES')
    b2b = facts['b2b_lengths']
    box(120, 360, 820, 530, panel, rule, 32)
    mono(185, 430, 'FRESH STACK', 34, coral, 'lm', 300)
    scale = max(b2b.values())
    for j, tier in enumerate(('web', 'db', 'cache')):
        n = b2b[tier]
        yy = 525 + j * 118
        mono(185, yy, tier.upper(), 28, white, 'lm', 120)
        line(340, yy, 800, yy, rule, 16)
        w = 440 * n / scale
        line(340, yy, 340 + w, yy, coral, 16)
        dot(340 + w, yy, 12, coral)
        txt(860, yy, f'{n:,}', 52, white, 'bold', 'rm', 120)
    box(990, 360, 820, 530, ink, mint, 32)
    mono(1400, 430, 'FRESH STACK  /  RESTORED BYTES', 26, muted, 'mm', 420)
    p = ease(t / .65)
    packet(1400 + 210 * (1 - p), 560, f"ORDER {facts['b2b_next']}", white)
    if t > .9:
        q = ease((t - .9) / .4)
        txt(1400, 700 + 24 * (1 - q), 'out-of-sequence', 62, coral, 'mono', 'mm', 420)
        mono(1400, 790, 'REJECTED  /  NO LEDGER CHANGE', 28, coral, 'mm', 420)

def split_scene():
    title('Pause together. Restore together.', 'FLEET CUT  /  COORDINATED RESTORE')
    b2b = facts['b2b_lengths']
    box(90, 360, 820, 530, panel, rule, 32)
    mono(145, 425, 'BACK-TO-BACK CHECKPOINTS', 26, coral, 'lm', 300)
    scale = max(b2b.values())
    for j, tier in enumerate(('web', 'db', 'cache')):
        n = b2b[tier]
        yy = 520 + j * 118
        mono(145, yy, tier.upper(), 26, white, 'lm', 120)
        line(290, yy, 800, yy, rule, 16)
        w = 460 * n / scale
        line(290, yy, 290 + w, yy, coral, 16)
        dot(290 + w, yy, 11, coral)
        txt(860, yy, f'{n:,}', 50, white, 'bold', 'rm', 120)
    txt(1005, 560, 'VS', 64, gold, 'serif', 'mm', 120)
    box(1100, 360, 730, 530, ink, mint, 32)
    mono(1145, 425, 'FLEET CUT', 30, mint, 'lm', 300)
    mono(1790, 425, 'WRITES PAUSED', 22, mint, 'rm', 260)
    p = ease((t - .35) / 1.35)
    for j in range(3):
        yy = 520 + j * 118
        mono(1145, yy, ['WEB', 'DB', 'CACHE'][j], 26, white, 'lm', 120)
        line(1290, yy, 1600, yy, rule, 16)
        w = 310 * p
        line(1290, yy, 1290 + w, yy, mint, 16)
        dot(1290 + w, yy, 11, mint)
        txt(1800, yy, f"{facts['restored']:,}" if p > .98 else f"{round(facts['restored'] * p):,}", 46, mint, 'bold', 'rm', 120)

def preserve_scene():
    title('Every pre-cut order survived.', 'FLEET CUT  /  ' + facts['cut_id'])
    p = ease(t / 1.1)
    txt(960, 500, f"{round(facts['pre'] * p):,}  /  {facts['pre']:,}", 175, mint, 'bold', 'mm', 1200)
    for j in range(facts['b2b_end_acks']):
        h = 92 * ease((t - j * .018) / .75)
        box(205 + j * 28, 760 - h, 20, h, mint, None, 5)
    mono(960, 845, 'ACKNOWLEDGED BEFORE THE CUT  /  PRESERVED', 30, white, 'mm', 900)

def accept_scene():
    title(f"Order {facts['next']:,} is durable.", 'FRESH STACK  /  RESTORED LEDGER BYTES')
    p = ease(t / 1.05)
    packet(960, 420, f"ACK {facts['next']:,}")
    for j in range(3):
        x = 430 + 530 * j
        flow(960, 460, x, 600)
        box(x - 220, 600, 440, 230, panel, mint if p > .98 else rule, 24)
        mono(x, 655, ['WEB', 'DB', 'CACHE'][j], 30, muted, 'mm', 300)
        txt(x, 745, f"{facts['next']:,}" if p > .98 else f"{facts['restored']:,}", 86, mint, 'bold', 'mm', 220)
        if p > .98:
            check(x + 170, 650, True, 22)

def fork_scene():
    title('Restored forks take the next order.', 'REAL FORKS  /  GUEST SERVICE RESUME')
    p = ease(t / 1.0)
    box(110, 350, 1120, 545, panel, rule, 32)
    mono(200, 410, 'RESTORED FORKS FROM THE THREE REAL CUT POINTS', 24, muted, 'lm', 980)
    for j, tier in enumerate(('web', 'db', 'cache')):
        x = 300 + 330 * j
        box(x - 135, 500, 270, 230, ink, mint if p > .85 else rule, 22)
        mono(x, 550, tier.upper(), 26, muted, 'mm', 220)
        val = facts['fork_before'] + (1 if p > .85 else 0)
        txt(x, 630, f'{val}', 82, mint, 'bold', 'mm', 220)
        if p > .85:
            check(x, 710, True, 18)
            mono(x, 710, f"ACK {facts['fork_order']}", 20, mint, 'lm', 150) if False else None
    mono(670, 810, f"STOPPED (State T)  ->  RESUME ok  ->  ACK {facts['fork_order']} OVER TCP  ->  LEDGERS EQUAL", 22, white, 'mm', 1040)
    box(1260, 350, 550, 545, ink, rule, 32)
    mono(1535, 410, 'ORIGINAL FLEET', 24, muted, 'mm', 480)
    a = round(facts['fork_orig_before'] + (facts['fork_orig_after'] - facts['fork_orig_before']) * p)
    txt(1535, 560, f'{a}', 120, gold, 'bold', 'mm', 480)
    mono(1535, 670, f"{facts['fork_orig_before']} -> {facts['fork_orig_after']}", 30, white, 'mm', 480)
    mono(1535, 760, 'KEPT ADVANCING  /  CLEANUP OK', 20, muted, 'mm', 470)

def pairs_scene():
    title('The first read after restore.', '10 PAIRED TRIALS  /  ONE TRIO  /  ALTERNATING ORDER')
    for i, values in enumerate([facts['trials'], [True] * 10]):
        y = 485 + i * 195
        txt(170, y, ['Independent', 'Fleet Cut'][i], 50, white, 'bold', 'lm', 260)
        for j, ok in enumerate(values):
            x = 560 + 98 * j
            box(x - 38, y - 52, 76, 104, panel, None, 16)
            u = ease((t - j * .09 - i * .5) / .55)
            if u > 0:
                check(x, y, ok, round(27 * u) + 1)
        txt(1765, y - 16, [f"{len(values) - sum(values)} / 10", '10 / 10'][i], 64, coral if i == 0 else mint, 'bold', 'rm', 180)
        mono(1765, y + 46, ['DIVERGED', 'MATCHED'][i], 24, muted, 'rm', 180)
    mono(960, 875, 'RESTORED EPOCHS  /  INDEPENDENT FORKS MAY ADVANCE BEFORE READ', 24, muted, 'mm', 1200)

def timeline_scene(name):
    repaired = name == 'repair'
    blind = name == 'blind'
    early = name == 'migration'
    backfill = name == 'backfill'
    title({'migration': 'The new reader sees every order.', 'blind': 'One order falls out of view.',
           'backfill': 'Backfill closes the gap.', 'repair': 'Dual writes keep both readers safe.'}[name],
          '02  /  SQLITE MIGRATION  /  ' + ('DUAL WRITE' if repaired else 'ROLLBACK WINDOW'))
    steps = ['INIT', 'EXPAND', 'WRITE V2', 'BACKFILL V1']
    for j, step in enumerate(steps):
        x = 600 + j * 330
        mono(x, 418, f'0{j}  {step}', 24, coral if (blind and j == 2) else muted, 'mm', 300)
    new_checks = [True, True, True, True]
    if blind:
        old_checks = [True, True, False, None]
    elif backfill:
        old_checks = [True, True, False, True]
    elif repaired:
        old_checks = [True, True, True, True]
    elif early:
        old_checks = [True, True, None, None]
    else:
        old_checks = [True, True, True, True]
    rows = [new_checks, old_checks]
    labels = ['New reader', 'Old reader']
    for i in range(2):
        y = 540 + i * 150
        txt(150, y, labels[i], 46, white, 'bold', 'lm', 260)
        line(595, y, 1590, y, rule, 8)
        checks = rows[i]
        passed_idx = [j for j, ok in enumerate(checks) if ok is True]
        if len(passed_idx) > 1:
            x0 = 600 + passed_idx[0] * 330
            x1 = 600 + passed_idx[-1] * 330
            col = mint if (i == 0 or repaired) else (coral if blind else mint)
            line(x0, y, x1, y, col, 6)
        for j, ok in enumerate(checks):
            x = 600 + j * 330
            appear = ease((t - .18 * j - i * .25) / .5)
            if appear <= 0:
                dot(x, y, 18, rule)
                continue
            if ok is True:
                check(x, y, True, round(34 * appear))
            elif ok is False:
                r = round(26 + 6 * math.sin(t * 5))
                d.ellipse((x - r, y - r, x + r, y + r), outline=coral, width=4)
                line(x - 12, y - 12, x + 12, y + 12, coral, 4)
                line(x - 12, y + 12, x + 12, y - 12, coral, 4)
            else:
                dot(x, y, 18, rule)
    if blind:
        label = '02  /  order-42 MISSING'
        c = coral
    elif backfill:
        label = '03  /  order-42 VISIBLE AGAIN'
        c = mint
    elif repaired:
        label = '8 POINTS  /  8 FORKS  /  SESSION INHERITED'
        c = mint
    elif early:
        label = '4 / 4  FORWARD CHECKS PASS'
        c = mint
    else:
        label = '4 / 4  CHECKS PASS'
        c = mint
    badge(960, 850, label, c)

def recovery_scene():
    title('What if the coordinator dies?', '03  /  SIGKILL  /  THREE RECOVERY DRILLS')
    for j, phase in enumerate(facts['drills']):
        x = 125 + j * 575
        box(x, 390, 535, 440, panel, rule, 30)
        mono(x + 268, 458, phase.upper(), 34, white, 'mm', 420)
        p = clip((t - .5 * j) / 1.6)
        coords = []
        for k in range(int(420 * p) + 1):
            q = k / 420
            dy = math.sin(q * math.pi * 12) * 16 if (q < .28 or q > .65) else 0
            if .29 < q < .4:
                dy = -78 * math.sin((q - .29) / .11 * math.pi)
            coords.append((x + 52 + k, 612 + dy))
        if len(coords) > 1:
            d.line(coords, coral if p < .62 else mint, 6)
        if p > .62:
            check(x + 105, 742, True, 24)
            mono(x + 300, 742, 'RECOVERED', 32, mint, 'mm', 260)
        else:
            mono(x + 268, 742, 'SIGKILL  /  -9', 28, coral, 'mm', 420)
    mono(960, 885, 'WRITERS ADVANCED  /  CLEANUP PASSED', 26, mint, 'mm', 600)

def verify_scene():
    title('Run the proof offline.', '04  /  BUILD ' + '14b855de77d891b0')
    box(285, 405, 1350, 165, panel, rule, 28)
    mono(960, 488, '$ python3 scripts/verify_evidence.py --dir evidence/cluster-2026-12-28-0125', 34, white, 'mm', 1280)
    if t > .5:
        u = ease((t - .5) / .65)
        check(470, 725, True, round(62 * u))
        txt(1035, 728, 'PASS   /   24 JSON files', 84, mint, 'bold', 'mm', 700)
        mono(960, 815, 'BUILD 14b855de77d891b0  /  RULES 13  /  OFFLINE', 26, muted, 'mm', 900)

def close_scene():
    mark(840, 175, 4)
    txt(960, 430 - 70 * ease(t / .95), 'Know what survives a rollback.', 112, white, 'serif', 'mm', 1500)
    cards = [('REPO', 'https://github.com/tejas0111/virtax-python'),
             ('LIVE SITE', 'https://tejas0111.github.io/virtax-python/'),
             ('EVIDENCE', 'evidence/cluster-2026-12-28-0125/')]
    for j, (tag, url) in enumerate(cards):
        y = 565 + j * 112 + 45 * (1 - ease((t - .12 * j) / .65))
        line(240, y - 55, 1680, y - 55, rule, 2)
        mono(250, y, tag, 28, mint, 'lm', 260)
        mono(575, y, url, 40, white, 'lm', 1120)

def frame(i, local, start):
    global d, t
    t = local
    s = scenes[i]
    name = s['name']
    im = base.copy()
    d = ImageDraw.Draw(im)
    if name == 'hook':
        hook()
    elif name == 'intro':
        intro()
    elif name == 'network':
        network()
    elif name == 'tear':
        compare_independent()
    elif name == 'loss':
        loss_scene()
    elif name == 'reject':
        reject_scene()
    elif name == 'split':
        split_scene()
    elif name == 'preserve':
        preserve_scene()
    elif name == 'accept':
        accept_scene()
    elif name == 'fork':
        fork_scene()
    elif name == 'pairs':
        pairs_scene()
    elif name in ('migration', 'blind', 'backfill', 'repair'):
        timeline_scene(name)
    elif name == 'kill':
        recovery_scene()
    elif name == 'verify':
        verify_scene()
    elif name == 'close':
        close_scene()
    if local < .3:
        x = round(W * ease(local / .3))
        d.rectangle((x, 120, W, 925), fill=dark)
        d.rectangle((x, 120, x + 8, 925), fill=mint)
    mark(92, 46, 1)
    txt(166, 63, 'virtax', 46, white, 'bold', 'lm', 180)
    txt(309, 65, 'Flow', 44, mint, 'serif', 'lm', 180)
    mono(1828, 64, 'REAL CLUSTER EVIDENCE  ·  MOTION RECONSTRUCTION', 26, muted, 'rm', 760)
    cap = s['caption']
    # caption panel
    box(110, 948, 1700, 62, dark, rule, 18)
    txt(960, 979, cap, 34, white, 'regular', 'mm', 1660)
    line(90, 1034, 1830, 1034, rule, 4)
    line(90, 1034, 90 + 1740 * (start + local + 1 / fps) / total, 1034, mint, 4)
    return im

if __name__ == '__main__':
    preview = '--preview' in sys.argv
    if preview:
        sheet = Image.new('RGB', (1200, 2250), dark)
    else:
        p = sp.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                      '-s', '1920x1080', '-r', '24', '-i', '-',
                      '-i', 'work/mix.m4a', '-c:v', 'libx264', '-threads', '4',
                      '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p',
                      '-c:a', 'copy', '-movflags', '+faststart', 'work/launch.mp4'],
                     stdin=sp.PIPE)
    start = 0.0
    for i, s in enumerate(scenes):
        if preview:
            sheet.paste(frame(i, min(s['seconds'] - 1 / fps, 3.2), start).resize((400, 225)),
                        (i % 3 * 400, (i // 3) * 225))
        else:
            for f in range(round(s['seconds'] * fps)):
                p.stdin.write(frame(i, f / fps, start).tobytes())
        start += s['seconds']
    if preview:
        sheet.crop((0, 0, 1200, 1350)).save('work/review.jpg', quality=95)
    else:
        p.stdin.close()
        assert p.wait() == 0
