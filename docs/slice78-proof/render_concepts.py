#!/usr/bin/env python3
"""Slice 78 labelled concept renders (NOT screenshots, NOT device captures).

Genuine app screenshots cannot be produced in this environment (no emulator
binary / system image, disk too low for a download), so these Pillow renders
draw the shipped Slice 68 copy/layout at fixed dp widths with hard banner
labels. Copy is source-checked against strings.xml / MainActivity.kt in
test_beast_slice78.py. Locked Midnight Ownership tokens only.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

S = 2  # px per dp
OUT = Path(__file__).resolve().parent
F = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

BG = "#050507"; SURF = "#111116"; RAISED = "#19191F"; BORD = "#2A2A34"
PURPLE = "#8B5CF6"; CYAN = "#22D3EE"; GREEN = "#34D399"; AMBER = "#FBBF24"
RED = "#FB7185"; TEXT = "#F8FAFC"; SEC = "#A7A7B3"; MUT = "#737380"; WHITE = "#FFFFFF"
BUB = "#26262E"

def font(sp, bold=False):
    return ImageFont.truetype(FB if bold else F, max(8, int(round(sp * S))))

class C:
    def __init__(self, w_dp, h_dp):
        self.w, self.h = w_dp, h_dp
        self.im = Image.new("RGB", (w_dp * S, h_dp * S), BG)
        self.d = ImageDraw.Draw(self.im)
    def x(self, v): return int(round(v * S))
    def rr(self, x, y, w, h, r=12, fill=SURF, outline=None, width=1):
        self.d.rounded_rectangle([self.x(x), self.x(y), self.x(x+w), self.x(y+h)],
                                 radius=self.x(r), fill=fill, outline=outline,
                                 width=max(1, int(round(width * S))))
    def line(self, x, y, w, color=BORD):
        self.d.line([self.x(x), self.x(y), self.x(x+w), self.x(y)], fill=color, width=S)
    def txt(self, x, y, s, sp=14, color=TEXT, bold=False, anchor=None):
        self.d.text((self.x(x), self.x(y)), s, font=font(sp, bold), fill=color, anchor=anchor)
        return self.d.textlength(s, font=font(sp, bold)) / S
    def tw(self, s, sp=14, bold=False):
        return self.d.textlength(s, font=font(sp, bold)) / S
    def wrap(self, x, y, w, s, sp=14, color=TEXT, bold=False, lh=19):
        words, line, yy = s.split(), "", y
        for wd in words:
            t = wd if not line else line + " " + wd
            if self.tw(t, sp, bold) > w and line:
                self.txt(x, yy, line, sp, color, bold); yy += lh; line = wd
            else:
                line = t
        if line: self.txt(x, yy, line, sp, color, bold); yy += lh
        return yy
    def avatar(self, cx, cy, d=28, label="Z"):
        self.d.ellipse([self.x(cx-d/2), self.x(cy-d/2), self.x(cx+d/2), self.x(cy+d/2)],
                       fill=RAISED, outline=PURPLE, width=S)
        self.txt(cx, cy, label, 13, PURPLE, True, anchor="mm")
    def banner(self):
        self.d.rectangle([0, 0, self.w*S, self.x(30)], fill=AMBER)
        self.txt(self.w/2, 6, "CONCEPT — NOT A SCREENSHOT · NOT DEVICE", 10, "#050507", True, anchor="mm")
    def footer(self, note="Slice 78 concept · Midnight Ownership tokens · source-checked copy"):
        self.txt(self.w/2, self.h-20, note, 9, MUT, False, anchor="mm")
    def header(self, after=True, small_avatar=True):
        y = 42
        if small_avatar: self.avatar(28, y+11, 30 if after else 40, "Z")
        self.txt(50, y, "Jumi", 18, TEXT, True)
        self.txt(50, y+22, "Local on this phone", 11, SEC)
        if after:
            # Privacy Pulse pill, real string shape
            pw = self.tw("● Local", 11, True) + 20
            self.rr(self.w-148, y+2, pw, 26, 13, RAISED, BORD)
            self.txt(self.w-148+10, y+7, "● Local", 11, CYAN, True)
        # drawn search magnifier (glyph-safe)
        sx, sy = self.w-36, y+4
        self.d.ellipse([self.x(sx-7), self.x(sy-7), self.x(sx+7), self.x(sy+7)], outline=SEC, width=S)
        self.d.line([self.x(sx+5), self.x(sy+5), self.x(sx+11), self.x(sy+11)], fill=SEC, width=2*S)
        self.txt(self.w-12, y, "⋮", 18, SEC, True, anchor="mm")
        return y+46
    def composer(self, y, oversized=False, safe=True):
        ph = 58 if oversized else 48
        self.rr(12, y, self.w-24, ph, 24, SURF, BORD)
        sz = 56 if oversized else 48
        self.d.ellipse([self.x(18), self.x(y+(ph-sz)/2), self.x(18+sz), self.x(y+(ph-sz)/2+sz)], outline=SEC, width=S)
        self.txt(18+sz/2, y+(ph-sz)/2+sz/2, "+", 20, TEXT, True, anchor="mm")
        self.txt(18+sz+10, y+(ph-sz)/2+sz/2-7, "Message Jumi", 14, MUT)
        self.d.ellipse([self.x(self.w-18-sz), self.x(y+(ph-sz)/2), self.x(self.w-18), self.x(y+(ph-sz)/2+sz)], fill=WHITE)
        self.txt(self.w-18-sz/2, y+(ph-sz)/2+sz/2, "➤", 15, "#050507", True, anchor="mm")
        if safe:
            self.txt(self.w/2, y+ph+6, "— nav-bar safe-area spacing —", 9, MUT, False, anchor="mm")
        return y+ph+(18 if safe else 8)
    def save(self, name):
        p = OUT / name
        self.im.save(p, optimize=True)
        print(p.name, self.im.size)
        return p

def shortcut_row(c, y, labels, h=52, sp=13):
    gap = 8; w = (c.w - 24 - gap*(len(labels)-1)) / len(labels)
    for i, lab in enumerate(labels):
        x = 12 + i*(w+gap)
        # fit check: shrink to fit one line
        s = sp
        while c.tw(lab, s, True) > w-12 and s > 9: s -= 0.5
        assert c.tw(lab, s, True) <= w-12, lab
        c.rr(x, y, w, h, 16, SURF, BORD)
        c.txt(x+w/2, y+h/2, lab, s, TEXT, True, anchor="mm")
    return y+h

def bubble(c, x, y, w, s, avatar=False, mine=False, time="09:41"):
    if avatar: c.avatar(x+14, y+16, 28, "Z")
    bx = x+(44 if avatar else 44)
    h = 52
    c.rr(bx, y, w-(bx-x), h, 16, BUB if mine else RAISED, BORD)
    c.wrap(bx+12, y+8, w-(bx-x)-24, s, 13, TEXT, False, 17)
    c.txt(bx+12, y+h-15, time, 11, SEC)
    return y+h+10

def before_home():
    c = C(360, 680); c.banner(); y = c.header(after=False)
    c.rr(12, y, 336, 250, 24, SURF, BORD)
    c.txt(24, y+10, "Home", 13, SEC, True)
    c.avatar(180, y+82, 92, "Z")
    c.txt(180, y+140, "Ready to explore, human?", 20, TEXT, True, anchor="mm")
    c.txt(180, y+168, "Hero + header + card all compete", 11, SEC, anchor="mm")
    y += 262
    y = shortcut_row(c, y, ["Today", "Privacy", "Network", "Memory"], 48, 13) + 10
    y = bubble(c, 12, y, 336, "Hi, I'm Jumi. Type what you need done.", avatar=True)
    y = bubble(c, 12, y, 336, "Message two — avatar shown again.", avatar=True, time="09:42")
    # working indicator with avatar (before problem)
    c.avatar(26, y+14, 28, "Z"); c.txt(48, y+6, "Jumi is working…", 13, CYAN)
    y += 38
    c.composer(y, oversized=True, safe=False)
    c.footer("BEFORE · crowded Home · repeated Zozo")
    c.save("01-before-home-concept.png")

def after_home():
    c = C(360, 680); c.banner(); y = c.header(after=True)
    # compact greeting, no Home card header
    c.txt(16, y+4, "Good morning. Your Jumi is ready.", 17, TEXT, True)
    c.txt(16, y+28, "Private. Local. Yours.", 13, SEC)
    y += 62
    y = shortcut_row(c, y, ["Today", "Privacy", "Jumi Network"], 52, 13) + 8
    y = shortcut_row(c, y, ["Memory"], 44, 13) + 12
    y = bubble(c, 12, y, 336, "Hi, I'm Jumi. I ask permission first, then act.", avatar=True)
    y = bubble(c, 12, y, 336, "Grouped follow-up — no avatar repeated.", avatar=False, time="09:42")
    c.txt(16, y+2, "●●●  Jumi is working…", 13, CYAN)
    y += 30
    c.composer(y, oversized=False, safe=True)
    c.footer("AFTER · 3 shortcuts · first-in-group avatar only")
    c.save("02-after-home-concept.png")

def permission_screen():
    c = C(360, 840); c.banner(); y = c.header(after=True)
    c.rr(12, y, 336, 330, 24, RAISED, BORD)
    # shield (authority, no mascot)
    cx, cy = 180, y+42
    c.d.polygon([(c.x(cx), c.x(cy-24)), (c.x(cx+22), c.x(cy-14)), (c.x(cx+22), c.x(cy+8)), (c.x(cx), c.x(cy+28)), (c.x(cx-22), c.x(cy+8)), (c.x(cx-22), c.x(cy-14))], outline=PURPLE, width=2*S)
    c.txt(cx, cy-8, "✓", 18, GREEN, True, anchor="mm")
    c.txt(180, y+82, "NO MASCOT HERE — SHIELD / PERMISSION IS AUTHORITY", 9, SEC, True, anchor="mm")
    yy = c.wrap(28, y+104, 304, "Jumi wants to read Project Alpha", 18, TEXT, True, 22)
    c.txt(28, yy+4, "Purpose", 12, PURPLE, True); c.txt(28, yy+20, "Create today's task summary", 14, TEXT)
    c.txt(28, yy+46, "Access", 12, PURPLE, True)
    c.txt(28, yy+62, "•  Project Alpha folder", 14, TEXT)
    c.txt(28, yy+82, "•  Read only", 14, TEXT)
    c.txt(28, yy+102, "•  No personal memory", 14, TEXT)
    c.txt(28, yy+128, "Duration", 12, PURPLE, True); c.txt(28, yy+144, "Once", 14, TEXT)
    y = y+330+12
    c.line(12, y, 336)
    c.txt(16, y+8, "Save result to", 13, TEXT, True)
    c.txt(16, y+28, "Not specified by this action", 12, SEC)
    c.txt(16, y+46, "Separate section — no fake selector", 10, MUT)
    y += 58
    # buttons: Allow once white, Allow for session + Deny outline, all 48dp
    labels = [("Allow once", WHITE, "#050507"), ("Allow for session", SURF, TEXT), ("Deny", SURF, RED)]
    bw = (360-24-16)/3
    for i, (lab, fill, col) in enumerate(labels):
        x = 12+i*(bw+8)
        c.rr(x, y, bw, 48, 12, fill, BORD if i else None)
        s = 12
        while c.tw(lab, s, True) > bw-10 and s > 8: s -= 0.5
        c.txt(x+bw/2, y+24, lab, s, col, True, anchor="mm")
    c.txt(180, y+56, "Session button only for a mapped exact read scope · Deny never widened", 9, MUT, anchor="mm")
    y += 78
    # receipt + privacy pulse expanded
    c.rr(12, y, 336, 132, 16, SURF, BORD)
    c.txt(24, y+10, "Completed locally", 15, GREEN, True)
    c.txt(24, y+34, "Used:  Project Alpha, read only", 13, TEXT)
    c.txt(24, y+56, "Shared externally: Nothing", 13, TEXT)
    c.rr(24, y+84, 120, 36, 12, SURF, BORD); c.txt(84, y+102, "View receipt", 12, CYAN, True, anchor="mm")
    y += 144
    c.rr(12, y, 336, 84, 16, SURF, BORD)
    c.txt(24, y+10, "● Local — Privacy Pulse", 14, CYAN, True)
    c.txt(24, y+34, "Processing: On device", 13, TEXT)
    c.txt(24, y+56, "Active grants: live gateway status only", 11, SEC)
    c.footer("PERMISSION · exact scope · Save result to separate")
    c.save("03-after-permission-concept.png")

def profile_screen():
    c = C(360, 900); c.banner(); y = c.header(after=True)
    def section(title, rows, y):
        c.txt(16, y, title, 14, PURPLE, True); y += 24
        for r, col in rows:
            c.rr(12, y, 336, 44, 12, SURF, BORD)
            c.txt(24, y+13, r, 14, col, False)
            c.txt(336, y+13, "›", 16, SEC, True, anchor="mm")
            y += 52
        return y+6
    y = section("Your Jumi", [("Identity & voice", TEXT), ("Goals", TEXT), ("Personalization", TEXT)], y+4)
    y = section("Privacy & ownership", [("Permissions", TEXT), ("Memory", TEXT), ("Activity log", TEXT), ("Export my data", TEXT), ("Delete my data", RED)], y)
    y = section("Jumi Network", [("Connected people", TEXT), ("Shared projects", TEXT), ("Active access", TEXT), ("Revoked access", TEXT)], y)
    y = section("Appearance", [("Theme", TEXT), ("Widgets", TEXT)], y)
    c.txt(16, y+2, "Local activity", 12, SEC, True)
    c.txt(16, y+22, "Media / Files / Links live here — real session items or honest empty state", 10, MUT)
    c.footer("PROFILE · recommended hierarchy")
    c.save("04-after-profile-concept.png")

def small_320():
    c = C(320, 760); c.banner()
    y = 42
    c.avatar(24, y+11, 28, "Z")
    c.txt(44, y, "Jumi", 17, TEXT, True)
    c.rr(196, y+2, 92, 26, 13, RAISED, BORD); c.txt(206, y+7, "● Local", 11, CYAN, True)
    y += 52
    y = c.wrap(14, y, 292, "Good morning. Your Jumi is ready.", 19, TEXT, True, 23)
    c.txt(14, y+2, "Private. Local. Yours.", 14, SEC); y += 34
    # assert full label fits one line in its column
    colw = (320-24-16)/3
    assert c.tw("Jumi Network", 10, True) <= colw-10, c.tw("Jumi Network", 10, True)
    y = shortcut_row(c, y, ["Today", "Privacy", "Jumi Network"], 52, 12) + 8
    y = shortcut_row(c, y, ["Memory"], 44, 12) + 12
    y = c.wrap(14, y, 292, "Jumi wants to read Project Alpha", 17, TEXT, True, 21)
    c.txt(14, y+2, "Purpose: Create today's task summary", 12, SEC); y += 28
    c.txt(14, y, "Access: Read only · No personal memory · Once", 12, SEC); y += 30
    for lab, fill, col in [("Allow once", WHITE, "#050507"), ("Allow for session", SURF, TEXT), ("Deny", SURF, RED)]:
        c.rr(12, y, 296, 48, 12, fill, BORD if lab != "Allow once" else None)
        c.txt(160, y+24, lab, 13, col, True, anchor="mm"); y += 56
    c.txt(14, y+2, "Save result to: separate section", 12, SEC); y += 28
    c.composer(y, oversized=False, safe=True)
    c.footer("320dp large-text · Jumi Network one line · 48dp stacked")
    c.save("05-after-320dp-large-text-concept.png")

if __name__ == "__main__":
    before_home(); after_home(); permission_screen(); profile_screen(); small_320()
