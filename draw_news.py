#!/usr/bin/env python3
"""Draw the fixed 27 November 2026 front page using only Pillow and stdlib.

All editorial copy is embedded here from the supplied build specification.
No network, current time, random state, or neighbouring source file is used.
Coordinates are logical pixels; drawing at 3x keeps small type and rules crisp.
"""

from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from math import cos, hypot, pi, sin
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W = H = 1024
SCALE = 3
MARGIN = 26
CONTENT = W - 2 * MARGIN
PAPER = (247, 243, 234)
INK = (20, 18, 16)
RED = (179, 35, 27)
GREY = (110, 104, 92)
LIGHT = (216, 210, 194)
DARK = (28, 26, 24)
WHITE = (255, 253, 247)
DATE = "Friday 27 November 2026"
REGIONS = (
    ("EUROPE", 12, (38, 84, 138)),
    ("MIDDLE EAST", 7, (146, 90, 40)),
    ("ASIA", 6, (198, 92, 26)),
    ("AFRICA", 9, (46, 120, 62)),
    ("AMERICAS", 10, (18, 110, 104)),
    ("OCEANIA", 4, (110, 72, 150)),
    ("GLOBAL", 2, GREY),
)
COLOUR = {name: colour for name, _, colour in REGIONS}
FIELD_ORDER = (
    "War", "Diplomacy", "Politics", "Economy", "Markets", "Disaster",
    "Conflict", "Justice", "Sport", "Energy", "Tech", "Crime",
    "Environment", "Space",
)
FONT_FILES = {
    "black": ("NotoSerif-Black.ttf", "DejaVuSerif-Bold.ttf"),
    "blackitalic": ("NotoSerif-BlackItalic.ttf", "DejaVuSerif-Bold.ttf"),
    "italic": ("NotoSerif-BoldItalic.ttf", "DejaVuSerif-Bold.ttf"),
    "serif": ("NotoSerif-Bold.ttf", "DejaVuSerif-Bold.ttf"),
    "bold": ("NotoSans-Bold.ttf", "DejaVuSans-Bold.ttf"),
    "sans": ("NotoSans-Regular.ttf", "DejaVuSans.ttf"),
}


@dataclass(frozen=True)
class Story:
    number: int
    source: int
    region: str
    field: str
    place: str
    status: str
    headline: str
    deck: str
    why: str
    art: str


ILLUSTRATED = (
    Story(1, 45, "OCEANIA", "Politics", "WELLINGTON", "OFFICIAL",
          "New Zealand coalition falls one seat short; new party holds the balance",
          "Ruling bloc takes 65 of 130 seats; the 7-seat Opportunity Party, led by 38-year-old newcomer Qiulae Wong, decides who governs.",
          "Luxon must deal with a new kingmaker — or face another election", "parliament"),
    Story(2, 35, "AMERICAS", "Disaster", "NEW YORK", "REPORTED",
          "Thanksgiving storm blacks out nearly a million homes",
          "2,000+ flights delayed, 400+ cancelled; the century-old Macy's parade postponed for the first time; emergencies in New Jersey and New York.",
          "The holiday storm hit travel and power on the busiest day of the year", "storm"),
    Story(3, 1, "MIDDLE EAST", "War", "JAZAN, SAUDI ARABIA", "OFFICIAL",
          "Houthi strike hits Saudi refinery; one worker killed",
          "A 'hostile aerial projectile' set the 400,000-barrel-a-day Jazan refinery ablaze; a Nepali worker died. The coalition hit 50 Houthi targets in reply.",
          "The war's reach extends to Saudi energy plants", "refinery"),
    Story(4, 10, "EUROPE", "War", "KYIV", "REPORTED",
          "Zelensky warns of new wave of Russian strikes",
          "Kyiv says Moscow is readying a mass attack; Trump urges Putin to stop.", "", "siren"),
    Story(5, 8, "EUROPE", "Economy", "BRUSSELS", "OFFICIAL",
          "EU picks de Cos as next ECB president",
          "Spain's former central-bank chief succeeds Lagarde as war fuels inflation.", "", "bank"),
    Story(6, 9, "EUROPE", "Diplomacy", "BRUSSELS", "OFFICIAL",
          "EU fails to pass €45bn Ukraine loan",
          "Budget talks stall; leaders agree to try again in December.", "", "stall"),
    Story(7, 20, "ASIA", "Markets", "TOKYO · SEOUL", "REPORTED",
          "Asian stocks surge: Kospi +4.3%",
          "Nikkei 58,711 (+2.1%), Kospi 4,915.68 (+4.3%), Hang Seng +2.11%.", "", "chart"),
    Story(8, 21, "ASIA", "Economy", "TOKYO", "OFFICIAL",
          "Tokyo core CPI hits 2.9%, a 16-month high",
          "Prices run above the Bank of Japan's 2% target for a third month; a December hike is expected.", "", "cpi"),
    Story(9, 23, "ASIA", "Politics", "DHAKA", "REPORTED",
          "Hasina vows to return to Bangladesh on 16 December",
          "The exiled ex-premier, sentenced to death in absentia, says she will come home; Dhaka vows arrest.", "", "plane"),
    Story(10, 26, "AFRICA", "Conflict", "TILLABÉRI, NIGER", "CONFIRMED",
          "Militants kill 13 soldiers at Niger outpost",
          "Attack on a National Guard post in Sanam; 20 wounded, no claim of responsibility.", "", "outpost"),
    Story(11, 41, "AMERICAS", "Sport", "UNITED STATES", "CONFIRMED",
          "Eagles stun Cowboys 39-38 on Thanksgiving",
          "Blocked punt return seals a comeback from 31-10 down; Bills edge Chiefs 13-10.", "", "football"),
)

# Each tuple is: original news-list ID, region, one primary field, place, copy.
BRIEF_DATA = (
    (2, "MIDDLE EAST", "War", "YEMEN", "Coalition says it hit 50 Houthi military targets in reply."),
    (3, "MIDDLE EAST", "Conflict", "WEST BANK", "Israeli forces demolish about 50 buildings in Samra."),
    (4, "MIDDLE EAST", "Diplomacy", "KUWAIT", 'States condemn drone attack; Trump says US win over Iran "in sight".'),
    (5, "MIDDLE EAST", "Energy", "OIL", "Brent holds near month high at $96.19 a barrel."),
    (6, "MIDDLE EAST", "Diplomacy", "CAIRO", "Qatar's emir meets Sisi on Gaza and regional stability."),
    (7, "MIDDLE EAST", "Diplomacy", "JAZAN", "Muslim World League condemns Houthi refinery attack."),
    (11, "EUROPE", "Diplomacy", "KYIV", 'Zelensky: calling Putin a "friend" is like calling Hitler one.'),
    (12, "EUROPE", "Conflict", "LATVIA", "Unidentified drone briefly enters Latvian airspace."),
    (13, "EUROPE", "Conflict", "EUROPE", "Russian sabotage attacks up 16% in a year, IISS says."),
    (14, "EUROPE", "Energy", "ZAPORIZHZHIA", "IAEA seeks ceasefire to repair nuclear plant power lines."),
    (15, "EUROPE", "Tech", "PARIS", "AFP hit by cyberattack; client platform AFP Forum offline."),
    (16, "EUROPE", "War", "RUSSIA", "Ukraine drones strike several regions; dozens intercepted."),
    (17, "EUROPE", "Diplomacy", "LIBYA", "Italy says it was not told of Ukraine strike on Russian ship."),
    (18, "EUROPE", "Sport", "EUROPE", "Fan violence mars two matches; leaders condemn."),
    (19, "EUROPE", "Economy", "BRUSSELS", "France and Germany press EU to pass budget by 31 December."),
    (22, "ASIA", "Politics", "TAIWAN", "Local elections enter final campaign day; Chinese jets surge."),
    (24, "ASIA", "Economy", "ASIA", "Global brands shift $254m of orders from Bangladesh to India."),
    (25, "ASIA", "Diplomacy", "SOUTH CHINA SEA", "China criticises Australia-Philippines defence pact."),
    (27, "AFRICA", "Conflict", "MALI", "Army says it repelled major attack near Timbuktu."),
    (28, "AFRICA", "Justice", "KENYA", "Ex-governor Obado jailed 25 years for Sharon Otieno murder."),
    (29, "AFRICA", "Economy", "CAMEROON", "$438m in off-budget spending exposed, report says."),
    (30, "AFRICA", "Diplomacy", "HORN OF AFRICA", "Eritrea accuses Ethiopia of masking territorial ambitions."),
    (31, "AFRICA", "Tech", "NIGERIA", "Nigeria and Togo plan twin data parks, seek $30–50m."),
    (32, "AFRICA", "Markets", "LAGOS", "Nigerian stocks end seven-day slide, rebound ~$45m."),
    (33, "AFRICA", "Environment", "GHANA", "UK returned goods found in Agbogbloshie e-waste dump."),
    (34, "AFRICA", "Economy", "MOROCCO", "Morocco signs two deals to fund its defence industry."),
    (36, "AMERICAS", "Politics", "FLORIDA", 'Trump calls pre-election GDP data "fake", seeks probe.'),
    (37, "AMERICAS", "Diplomacy", "FLORIDA", "Trump: Putin welcome at G20 if he wants to come."),
    (38, "AMERICAS", "Economy", "BUENOS AIRES", "Lower house bans central bank from printing money for spending."),
    (39, "AMERICAS", "Diplomacy", "COSTA RICA", "Costa Rica bars UN rapporteur Albanese, citing terror alert."),
    (40, "AMERICAS", "Economy", "SHOPPING", "Black Friday: essentials in carts as AI and costs shape spending."),
    (42, "AMERICAS", "Sport", "PITTSBURGH", "Steelers cut four-time MVP Aaron Rodgers."),
    (43, "AMERICAS", "Crime", "NEW MEXICO", "Pregnant inmate steals transport van and escapes."),
    (44, "AMERICAS", "Environment", "IOWA", "EPA says lead-azide blast sampling results due Friday."),
    (46, "OCEANIA", "Diplomacy", "CANBERRA", "Australia sanctions two over alleged IRGC-directed attacks."),
    (47, "OCEANIA", "Energy", "CANBERRA", "LNG exporters must reserve up to 20% for domestic use."),
    (48, "OCEANIA", "Sport", "MELBOURNE", "North Melbourne win AFLW three-peat, 44-18."),
    (49, "GLOBAL", "Markets", "MARKETS", "Bitcoin back above $61,000; gold about $3,595."),
    (50, "GLOBAL", "Space", "TAIYUAN", "Long March 6A launch planned for 13:00 UTC, payload unknown."),
)
BRIEFS = tuple(Story(n, source, region, field, place, "", copy, "", "", "")
               for n, (source, region, field, place, copy) in enumerate(BRIEF_DATA, 12))
STORIES = ILLUSTRATED + BRIEFS
NUMBERS = (
    ("65", "NZ RULING-BLOC SEATS — ONE SHORT OF A MAJORITY"),
    ("1M", "HOMES AND BUSINESSES WITHOUT POWER IN US STORM"),
    ("€45BN", "UKRAINE LOAN THE EU FAILED TO PASS"),
    ("+4.3%", "KOSPI CLOSE IN ASIAN RALLY"),
    ("2.9%", "TOKYO CORE CPI, A 16-MONTH HIGH"),
    ("$96.19", "BRENT CRUDE PER BARREL, NEAR MONTH HIGH"),
)
TOP_LINE = "THE WORLD IN ONE DAY · 50 STORIES · 7 REGIONS · 14 FIELDS · ALL FIRST REPORTED ON FRIDAY 27 NOVEMBER 2026"
KICKER = "NZ coalition one seat short as a new party holds the balance · Thanksgiving storm blacks out a million homes · Houthis hit Saudi refinery, one dead"
UTC_LINE = "THE DAY IN UTC   00:30 AFP hit by cyberattack · 01:41 NZ final results · 02:14 Zelensky warns of new strikes · 04:00 Niger outpost attacked · 04:34 US storm outages near 1M · 13:00 Long March 6A launch planned"
DATE_CHECK = "DATE CHECK — Every story above was first reported on FRIDAY 27 NOVEMBER 2026"
SOURCES = "Sources: Reuters · AP · AFP · Al Jazeera · BBC · ESPN · national wires"


@lru_cache(maxsize=256)
def font(face, size):
    preferred, fallback = FONT_FILES[face]
    path = Path("/usr/share/fonts/truetype/noto") / preferred
    if not path.is_file():
        path = Path("/usr/share/fonts/truetype/dejavu") / fallback
    return ImageFont.truetype(str(path), max(1, round(size * SCALE)))


def extent(text, face, size):
    left, top, right, bottom = font(face, size).getbbox(text, anchor="lt")
    return (right - left) / SCALE, (bottom - top) / SCALE


def wrapped(text, face, size, width):
    lines = [""]
    for word in text.split():
        candidate = (lines[-1] + " " + word).strip()
        if lines[-1] and extent(candidate, face, size)[0] > width:
            lines.append(word)
        else:
            lines[-1] = candidate
    return lines


class Page:
    def __init__(self):
        self.image = Image.new("RGB", (W * SCALE, H * SCALE), PAPER)
        self.pen = ImageDraw.Draw(self.image)
        self.text_log = []
        self.story_numbers = []
        self.pin_numbers = []
        self.seat_colours = []

    @staticmethod
    def points(values):
        return tuple(round(v * SCALE) for v in values)

    def rect(self, box, fill, outline=None, width=1):
        self.pen.rectangle(self.points(box), fill=fill, outline=outline,
                           width=max(1, round(width * SCALE)))

    def ellipse(self, box, fill, outline=None, width=1):
        self.pen.ellipse(self.points(box), fill=fill, outline=outline,
                         width=max(1, round(width * SCALE)))

    def line(self, points, fill=INK, width=1):
        self.pen.line([self.points(p) for p in points], fill=fill,
                      width=max(1, round(width * SCALE)), joint="curve")

    def poly(self, points, fill):
        self.pen.polygon([self.points(p) for p in points], fill=fill)

    def arc(self, box, start, end, fill, width=1):
        self.pen.arc(self.points(box), start, end, fill=fill,
                     width=max(1, round(width * SCALE)))

    def text(self, text, x, y, face="sans", size=10, fill=INK, role="text"):
        f = font(face, size)
        left, top, right, bottom = f.getbbox(text, anchor="lt")
        width, height = (right - left) / SCALE, (bottom - top) / SCALE
        self.pen.text((round(x * SCALE) - left, round(y * SCALE) - top),
                      text, font=f, fill=fill, anchor="lt")
        box = (x, y, x + width, y + height)
        assert x >= 0 and y >= 0 and box[2] <= W and box[3] <= H, (text, box)
        self.text_log.append({"text": text, "box": box, "role": role, "size": size})
        return width, height

    def block(self, text, box, face="sans", size=10, minimum=4,
              lines=1, fill=INK, align="left", role="text", leading=1.18):
        x, y, right, bottom = box
        available = right - x
        fitted = None
        for quarter in range(round(size * 4), round(minimum * 4) - 1, -1):
            trial = quarter / 4
            rows = [text] if lines == 1 else wrapped(text, face, trial, available)
            height = (len(rows) - 1) * trial * leading + max(extent(row, face, trial)[1] for row in rows)
            if len(rows) <= lines and height <= bottom - y and all(extent(row, face, trial)[0] <= available for row in rows):
                fitted = trial, rows
                break
        assert fitted is not None, ("Text does not fit", text, box)
        trial, rows = fitted
        for row in rows:
            width, _ = extent(row, face, trial)
            offset = (available - width) / 2 if align == "center" else 0
            self.text(row, x + offset, y, face, trial, fill, role)
            y += trial * leading
        return trial

    def story_number(self, number, x, y, size=14):
        assert number not in self.story_numbers
        self.story_numbers.append(number)
        self.rect((x, y, x + size, y + size), RED)
        self.block(str(number), (x + 1, y + 1.3, x + size - 1, y + size - 1),
                   face="bold", size=size * .66, fill=WHITE, align="center", role="story-number")


class Drawing:
    """A local 240 x 92 scene, clipped before placement on the front page."""
    def __init__(self, background):
        self.page = Page()
        self.page.image = Image.new("RGB", (240 * SCALE, 92 * SCALE), background)
        self.page.pen = ImageDraw.Draw(self.page.image)

    def __getattr__(self, key):
        return getattr(self.page, key)

    def paste(self, target, box):
        x, y, right, bottom = box
        resized = self.page.image.resize((round((right - x) * SCALE), round((bottom - y) * SCALE)), Image.Resampling.LANCZOS)
        target.image.paste(resized, (round(x * SCALE), round(y * SCALE)))


def draw_parliament():
    a = Drawing((233, 228, 215))
    a.line([(10, 75), (230, 75)], GREY, 1)
    a.rect((18, 62, 133, 67), INK)
    a.rect((23, 34, 128, 62), LIGHT)
    a.poly([(18, 32), (75, 7), (133, 32)], INK)
    a.line([(36, 27), (75, 12), (113, 27)], PAPER, 1.5)
    for x in (30, 48, 66, 84, 102, 120):
        a.rect((x, 36, x + 5, 61), PAPER)
    a.rect((69, 44, 82, 62), INK)
    a.line([(75, 8), (75, 1)], INK, 1)
    a.poly([(76, 1), (90, 4), (76, 6)], RED)
    a.block("65 / 130", (148, 7, 229, 25), "black", 18, fill=RED, align="center")
    for row in range(5):
        for col in range(26):
            colour = RED if row * 26 + col < 65 else GREY
            a.rect((144 + col * 3.2, 32 + row * 5.8, 146.1 + col * 3.2, 36.1 + row * 5.8), colour)
            a.seat_colours.append(colour)
    a.rect((145, 68, 171, 87), INK)
    a.line([(150, 71), (164, 71)], PAPER, 1.7)
    a.poly([(153, 61), (165, 60), (166, 72), (154, 72)], PAPER)
    a.line([(156, 65), (159, 68), (163, 63)], RED, 1.5)
    a.block("BALLOT", (177, 72, 229, 82), "bold", 8, fill=GREY)
    return a


def draw_storm():
    a = Drawing((221, 224, 222))
    for box in ((-10, 2, 85, 47), (40, -9, 135, 41), (105, 0, 196, 45), (159, -7, 251, 38)):
        a.ellipse(box, DARK)
    a.rect((0, 22, 240, 40), DARK)
    for x in range(8, 240, 18):
        a.line([(x, 47), (x - 10, 64)], GREY, 1)
    a.poly([(127, 30), (113, 52), (124, 52), (110, 74), (143, 47), (131, 47), (142, 30)], RED)
    a.rect((29, 61, 89, 87), GREY)
    a.poly([(19, 62), (59, 39), (99, 62)], DARK)
    for x in (37, 67):
        a.rect((x, 68, x + 12, 79), DARK)
    a.rect((53, 73, 62, 88), DARK)
    a.line([(186, 88), (174, 36)], DARK, 4)
    a.line([(160, 45), (193, 38)], DARK, 3)
    a.line([(161, 46), (140, 55), (119, 52)], DARK, 1)
    a.line([(192, 39), (216, 50), (239, 44)], DARK, 1)
    a.line([(8, 88), (231, 88)], GREY, 1)
    return a


def draw_refinery():
    a = Drawing((236, 225, 210))
    for box in ((80, -5, 120, 29), (94, 8, 141, 42), (105, 25, 143, 56)):
        a.ellipse(box, GREY)
    for x, top, width in ((30, 29, 12), (54, 43, 15), (91, 47, 13), (133, 25, 11)):
        a.rect((x, top, x + width, 82), DARK)
        for y in range(top + 4, 79, 9):
            a.line([(x - 2, y), (x + width + 2, y)], GREY, 1)
    a.poly([(102, 56), (92, 45), (100, 36), (101, 23), (114, 38), (118, 31), (126, 47), (118, 61)], RED)
    a.poly([(106, 57), (103, 48), (111, 39), (116, 51), (112, 59)], PAPER)
    a.rect((151, 64, 204, 83), GREY)
    a.ellipse((151, 57, 204, 71), GREY)
    a.line([(16, 85), (225, 85)], DARK, 3)
    a.line([(43, 72), (81, 72), (81, 85)], DARK, 3)
    a.rect((162, 9, 231, 32), RED)
    a.block("1 DEAD", (166, 13, 227, 29), "bold", 14, fill=WHITE, align="center")
    return a


def draw_siren():
    a = Drawing((229, 231, 228))
    for x, top, width in ((17, 49, 23), (43, 37, 29), (77, 57, 28), (141, 34, 23), (168, 52, 28), (201, 41, 19)):
        a.rect((x, top, x + width, 84), GREY)
    a.poly([(91, 80), (128, 11), (165, 80)], RED)
    a.poly([(102, 73), (128, 26), (153, 73)], PAPER)
    a.rect((125, 41, 130, 59), RED)
    a.ellipse((125, 64, 130, 69), RED)
    a.arc((67, 7, 111, 67), 120, 240, RED, 3)
    a.arc((54, 0, 112, 78), 120, 240, RED, 2)
    a.arc((146, 7, 190, 67), -60, 60, RED, 3)
    return a


def draw_bank():
    a = Drawing((224, 231, 237))
    blue = COLOUR["EUROPE"]
    a.poly([(36, 30), (120, 4), (204, 30)], blue)
    a.rect((42, 33, 198, 39), blue)
    for x in (52, 80, 108, 136, 164, 184):
        a.rect((x, 42, x + 7, 73), blue)
    a.rect((33, 77, 207, 83), blue)
    a.rect((23, 86, 217, 90), blue)
    a.ellipse((96, 36, 147, 76), PAPER)
    a.block("€", (105, 38, 139, 73), "black", 35, fill=blue, align="center")
    return a


def draw_stall():
    a = Drawing((225, 231, 237))
    blue = COLOUR["EUROPE"]
    for i in range(12):
        angle = 2 * pi * i / 12 - pi / 2
        cx, cy = 120 + cos(angle) * 58, 45 + sin(angle) * 35
        points = [(cx + cos(angle2 := -pi / 2 + j * pi / 5) * (4.5 if j % 2 == 0 else 2),
                   cy + sin(angle2) * (4.5 if j % 2 == 0 else 2)) for j in range(10)]
        a.poly(points, blue)
    a.rect((92, 17, 145, 76), PAPER, GREY)
    for y in (29, 37, 45, 53, 61):
        a.line([(100, y), (137, y)], LIGHT, 2)
    a.line([(101, 29), (138, 65)], RED, 7)
    a.line([(138, 29), (101, 65)], RED, 7)
    return a


def draw_chart():
    a = Drawing((224, 235, 225))
    green = COLOUR["AFRICA"]
    for y in (22, 48, 74):
        a.line([(19, y), (221, y)], LIGHT, 1)
    for x, top in ((29, 67), (57, 57), (85, 63), (113, 42), (141, 30), (169, 14)):
        a.rect((x, top, x + 15, 83), green)
    a.line([(20, 80), (64, 65), (96, 69), (137, 42), (176, 29), (219, 8)], INK, 2.5)
    a.poly([(208, 9), (221, 6), (219, 19)], INK)
    a.rect((20, 4, 106, 28), PAPER)
    a.block("+4.3%", (23, 6, 103, 26), "black", 22, fill=green, align="center")
    return a


def draw_cpi():
    a = Drawing((239, 228, 215))
    a.poly([(41, 23), (144, 23), (174, 50), (144, 78), (41, 78)], PAPER)
    a.ellipse((148, 46, 156, 54), GREY)
    a.block("2.9%", (52, 33, 141, 65), "black", 29, fill=RED, align="center")
    a.line([(158, 21), (181, 8), (203, 13)], GREY, 2)
    a.line([(182, 76), (199, 56), (210, 60), (225, 31)], RED, 5)
    a.poly([(212, 34), (229, 24), (231, 44)], RED)
    return a


def draw_plane():
    a = Drawing((228, 234, 236))
    # A swept passenger jet in plan view, with a separate tail and cabin windows.
    a.line([(18, 54), (47, 45), (82, 49), (121, 38)], GREY, 1.2)
    a.poly([(78, 29), (96, 9), (108, 8), (102, 29),
            (126, 31), (126, 37), (102, 40), (108, 60),
            (96, 59), (78, 40)], (73, 91, 111))
    a.poly([(31, 29), (44, 20), (56, 21), (53, 30),
            (70, 31), (70, 37), (53, 39), (56, 47),
            (44, 47), (31, 39)], (73, 91, 111))
    a.poly([(25, 31), (36, 27), (123, 27), (145, 31),
            (153, 34), (145, 38), (123, 42), (36, 41),
            (25, 37)], INK)
    a.poly([(37, 31), (46, 24), (51, 25), (48, 31)], RED)
    a.poly([(137, 31), (148, 33), (151, 34), (148, 36), (137, 38)], PAPER)
    for x in (63, 72, 81, 90, 99, 108, 117, 126):
        a.ellipse((x, 32.5, x + 2.4, 35.3), PAPER)
    a.rect((149, 41, 224, 85), PAPER, GREY)
    a.rect((149, 36, 224, 47), RED)
    a.line([(164, 31), (164, 42)], INK, 2)
    a.line([(209, 31), (209, 42)], INK, 2)
    a.block("16 DEC", (155, 55, 218, 77), "bold", 18, fill=RED, align="center")
    return a


def draw_outpost():
    a = Drawing((232, 228, 209))
    green = COLOUR["AFRICA"]
    a.line([(12, 81), (226, 81)], GREY, 1)
    a.line([(85, 75), (95, 28), (141, 28), (151, 75)], INK, 3)
    a.line([(87, 72), (143, 37)], INK, 2)
    a.line([(147, 72), (93, 37)], INK, 2)
    a.rect((87, 20, 149, 36), green)
    a.poly([(81, 20), (118, 5), (155, 20)], INK)
    a.line([(164, 60), (164, 5)], INK, 2)
    a.poly([(165, 6), (190, 13), (165, 20)], green)
    for row in range(2):
        for j in range(6):
            x = 49 + j * 25 + row * 9
            a.ellipse((x, 70 + row * 8, x + 27, 80 + row * 8), GREY, PAPER)
    return a


def draw_football():
    a = Drawing((220, 233, 226))
    green = COLOUR["AMERICAS"]
    a.line([(32, 6), (32, 40), (97, 40), (97, 6)], green, 4)
    a.line([(64, 41), (64, 85)], green, 4)
    a.ellipse((88, 29, 188, 77), INK)
    a.line([(108, 53), (166, 53)], PAPER, 2)
    for x in (119, 129, 139, 149, 159):
        a.line([(x, 47), (x, 59)], PAPER, 1.5)
    a.block("39-38", (147, 3, 232, 25), "black", 21, fill=green, align="center")
    return a


ART = {"parliament": draw_parliament, "storm": draw_storm,
       "refinery": draw_refinery, "siren": draw_siren, "bank": draw_bank,
       "stall": draw_stall, "chart": draw_chart, "cpi": draw_cpi,
       "plane": draw_plane, "outpost": draw_outpost, "football": draw_football}


def editorial_checks():
    assert [s.number for s in STORIES] == list(range(1, 51))
    assert sorted(s.source for s in STORIES) == list(range(1, 51))
    assert [s.source for s in BRIEFS] == sorted(s.source for s in BRIEFS)
    assert Counter(s.region for s in STORIES) == Counter({name: count for name, count, _ in REGIONS})
    fields = Counter(s.field for s in STORIES)
    assert set(fields) == set(FIELD_ORDER) and sum(fields.values()) == 50
    assert len(ILLUSTRATED) == 11 and len(BRIEFS) == 39
    return fields


def metadata(page, story, x, y, width, mini=False):
    number_size = 12 if mini else 14
    page.story_number(story.number, x, y - 2, number_size)
    status_width = 49 if mini else 55
    page.rect((x + width - status_width, y - 1, x + width, y + 10), PAPER,
              COLOUR[story.region], .6)
    page.block(story.status, (x + width - status_width + 2, y + 1, x + width - 2, y + 9),
               "bold", 6.4 if mini else 7, fill=COLOUR[story.region], align="center", role="status")
    page.block(f"{story.place} · {story.field.upper()}",
               (x + number_size + 5, y, x + width - status_width - 5, y + 10),
               "bold", 7.6 if mini else 8.7, minimum=5.5, fill=COLOUR[story.region], role="location-field")


def draw_header(page, fields):
    page.block(TOP_LINE, (MARGIN, 14, W - MARGIN, 26), "bold", 10.3,
               align="center", role="top-bar")
    page.block(DATE, (MARGIN, 34, W - MARGIN, 97), "black", 64,
               align="center", role="masthead")
    page.block(KICKER, (MARGIN, 102, W - MARGIN, 117), "italic", 15,
               fill=RED, align="center", role="kicker")
    page.line([(MARGIN, 124), (W - MARGIN, 124)], INK, 2.5)
    page.line([(MARGIN, 129), (W - MARGIN, 129)], INK, .8)
    x = MARGIN
    for i, (name, count, colour) in enumerate(REGIONS):
        right = W - MARGIN if i == 6 else x + CONTENT * count / 50
        page.rect((x, 136, right, 154), colour)
        page.block(f"{name} {count}", (x + 3, 140, right - 3, 151), "bold", 9,
                   minimum=4.5, fill=WHITE, align="center", role="region-count")
        x = right
    field_text = " · ".join(f"{name} {fields[name]}" for name in FIELD_ORDER)
    page.block(field_text, (MARGIN, 161, W - MARGIN, 171), "sans", 9,
               align="center", fill=GREY, role="field-counts")
    width = CONTENT / 6
    page.line([(MARGIN, 178), (W - MARGIN, 178)], LIGHT, .8)
    for i, (number, caption) in enumerate(NUMBERS):
        x = MARGIN + i * width
        if i:
            page.line([(x, 183), (x, 231)], LIGHT, .8)
        page.block(number, (x + 5, 181, x + width - 5, 212), "black", 32,
                   fill=RED if i in (0, 1, 2) else INK, align="center", role="big-number")
        page.block(caption, (x + 8, 216, x + width - 8, 233), "bold", 7.5,
                   lines=2, align="center", role="big-number-label")
    page.rect((MARGIN, 241, W - MARGIN, 259), DARK)
    page.block(UTC_LINE, (MARGIN + 8, 246, W - MARGIN - 8, 256), "bold", 8,
               fill=WHITE, align="center", role="utc-strip")


def draw_leads(page):
    gap = 18
    width = (CONTENT - 2 * gap) / 3
    for i, story in enumerate(ILLUSTRATED[:3]):
        x = MARGIN + i * (width + gap)
        art = ART[story.art]()
        art.paste(page, (x, 269, x + width, 361))
        if i == 0:
            page.seat_colours = art.seat_colours
        metadata(page, story, x, 370, width)
        page.block(story.headline, (x, 391, x + width, 426), "black", 18,
                   minimum=12, lines=2, role="lead-headline", leading=1.12)
        page.block(story.deck, (x, 432, x + width, 452), "sans", 10,
                   minimum=7.5, lines=2, role="lead-deck", leading=1.17)
        page.block("WHY IT MATTERS", (x, 459, x + width, 467), "bold", 7.5,
                   fill=RED, role="why-label")
        page.block(story.why, (x, 473, x + width, 489), "italic", 9.2,
                   minimum=7.2, lines=2, role="why-copy", leading=1.12)
        if i < 2:
            divider = x + width + gap / 2
            page.line([(divider, 269), (divider, 489)], LIGHT, .8)
    page.line([(MARGIN, 498), (W - MARGIN, 498)], INK, 1)


def draw_minis(page):
    gap = 14
    width = (CONTENT - 3 * gap) / 4
    for i, story in enumerate(ILLUSTRATED[3:]):
        row, col = divmod(i, 4)
        x = MARGIN + col * (width + gap)
        top = 508 + row * 113
        ART[story.art]().paste(page, (x, top, x + width, top + 48))
        metadata(page, story, x, top + 56, width, mini=True)
        page.block(story.headline, (x, top + 73, x + width, top + 100), "serif", 13.5,
                   minimum=10, lines=2, role="mini-headline", leading=1.12)
        page.block(story.deck, (x, top + 105, x + width, top + 112), "sans", 7.5,
                   minimum=4, role="mini-deck")
        if col < 3:
            divider = x + width + gap / 2
            page.line([(divider, top), (divider, top + 111)], LIGHT, .7)
    page.line([(MARGIN, 740), (W - MARGIN, 740)], INK, .8)


# An original coarse land mask, sampled densely to retain its dot-map style.
# Each polygon outlines one recognisable land mass at newspaper-map scale.
LAND = (
    ((3, 5), (7, 2), (16, 2), (20, 5), (17, 9), (13, 11), (11, 15), (8, 11), (6, 7)),
    ((18, 0), (23, 1), (22, 5), (19, 6), (17, 3)),
    ((13, 14), (17, 14), (20, 17), (19, 22), (16, 26), (15, 22), (14, 18)),
    ((24, 4), (29, 2), (35, 3), (40, 2), (47, 4), (50, 7), (46, 10), (42, 10), (40, 13), (37, 12), (35, 9), (32, 10), (29, 7), (25, 8)),
    ((24, 10), (29, 9), (33, 12), (32, 16), (29, 21), (27, 20), (25, 16)),
    ((32, 10), (35, 11), (36, 13), (34, 14)),
    ((37, 12), (40, 13), (42, 17), (40, 18), (39, 15)),
    ((43, 20), (47, 19), (49, 22), (47, 24), (42, 23)),
    ((46, 22), (48, 21), (50, 23), (49, 25), (47, 26), (46, 24)),
    ((21, 4), (22, 4), (22, 7), (21, 7)),
    ((45, 8), (46, 9), (45, 11), (44, 11)),
    ((34, 19), (35, 18), (35, 21), (34, 22)),
)
PINS = (
    (1, 48, 23, "Wellington"), (2, 13, 8, "New York"),
    (3, 32, 12, "Jazan"), (4, 29, 5, "Kyiv"),
    (5, 26, 5, "Brussels"), (6, 27, 6, "Brussels"),
    (7, 43, 8, "Seoul"), (8, 45, 9, "Tokyo"),
    (9, 38, 11, "Dhaka"), (10, 25, 12, "Tillabéri"),
    (11, 11, 9, "Chicago"),
)
# Nearby pins have hand-set offsets in pixels; leaders retain true grid sites.
PIN_OFFSETS = {2: (5, -2), 11: (-7, 5), 4: (9, -3),
               5: (-11, -4), 6: (0, 8), 7: (-4, -5), 8: (8, 2), 10: (-8, 6)}


def inside(x, y, polygon):
    result = False
    previous = polygon[-1]
    for current in polygon:
        ax, ay = previous
        bx, by = current
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            result = not result
        previous = current
    return result


def draw_map(page):
    page.block("WHERE IT HAPPENED", (MARGIN, 749, 280, 761), "bold", 10.8, role="map-heading")
    origin_x, origin_y = 34, 764
    step_x, step_y = 228 / 51, 74 / 26
    # Half-cell samples give the same land shapes four times the dot coverage.
    for row_index in range(53):
        row = row_index / 2
        for col_index in range(103):
            col = col_index / 2
            if any(inside(col, row, polygon) for polygon in LAND):
                x, y = origin_x + col * step_x, origin_y + row * step_y
                page.ellipse((x - .42, y - .42, x + .42, y + .42), GREY)
    positions = []
    for number, col, row, place in PINS:
        assert any(inside(col, row, polygon) for polygon in LAND), (number, place, "pin is not on land")
        true_x, true_y = origin_x + col * step_x, origin_y + row * step_y
        dx, dy = PIN_OFFSETS.get(number, (0, 0))
        x, y = true_x + dx, true_y + dy
        for px, py in positions:
            assert hypot(x - px, y - py) >= 12.5, ("Overlapping map pins", number)
        positions.append((x, y))
        page.line([(true_x, true_y), (x, y)], RED, .65)
        # The red landing dot marks the true site when its numbered badge is nudged.
        page.ellipse((true_x - .85, true_y - .85, true_x + .85, true_y + .85), RED, PAPER, .35)
        page.ellipse((x - 6, y - 6, x + 6, y + 6), RED, PAPER, .6)
        page.block(str(number), (x - 5, y - 3.9, x + 5, y + 4.5), "bold", 7.3,
                   fill=WHITE, align="center", role="map-pin")
        page.pin_numbers.append(number)
    page.block("Pins = story numbers", (MARGIN, 839, 214, 848), "sans", 7.7,
               fill=GREY, role="map-caption")
    # Reference numbers in this key and the map are navigational, not new stories.
    keys = (("1 Wellington", "2 New York", "3 Jazan", "4 Kyiv"),
            ("5 Brussels", "6 Brussels", "7 Seoul", "8 Tokyo"),
            ("9 Dhaka", "10 Tillabéri", "11 Chicago"))
    for col, group in enumerate(keys):
        for row, text in enumerate(group):
            x = 282 + col * 235
            page.block(text, (x, 772 + row * 17, x + 225, 785 + row * 17), "bold", 10.3,
                       fill=COLOUR[ILLUSTRATED[int(text.split()[0]) - 1].region], role="place-key")
    page.line([(264, 766), (264, 844)], LIGHT, .8)
    page.line([(MARGIN, 854), (W - MARGIN, 854)], INK, 1)


def draw_briefs(page):
    page.block("ALSO ON FRIDAY 27 NOVEMBER", (MARGIN, 863, W - MARGIN, 875),
               "bold", 11, role="briefs-heading")
    gap = 16
    width = (CONTENT - 2 * gap) / 3
    for i, story in enumerate(BRIEFS):
        col, row = divmod(i, 13)
        x = MARGIN + col * (width + gap)
        y = 880 + row * 8.4
        prefix = f"{story.number}. {story.place} — "
        # Both runs share a measured size so no copy is clipped or elided.
        size = 8.0
        while extent(prefix, "bold", size)[0] + extent(story.headline, "sans", size)[0] > width:
            size -= .25
        assert size >= 5.5, (story.number, size)
        page.story_numbers.append(story.number)
        prefix_width, _ = page.text(prefix, x, y, "bold", size, INK, "brief-prefix")
        page.text(story.headline, x + prefix_width, y, "sans", size, INK, "brief-copy")
        assert max(entry["box"][3] for entry in page.text_log[-2:]) <= y + 8.3, (story.number, size)
    for col in (1, 2):
        x = MARGIN + col * (width + gap) - gap / 2
        page.line([(x, 879), (x, 989)], LIGHT, .7)


def build_page():
    fields = editorial_checks()
    page = Page()
    draw_header(page, fields)
    draw_leads(page)
    draw_minis(page)
    draw_map(page)
    draw_briefs(page)
    page.rect((MARGIN, 991, W - MARGIN, 1007), DARK)
    page.block(DATE_CHECK, (MARGIN + 6, 995, W - MARGIN - 6, 1004), "bold", 9,
               fill=WHITE, align="center", role="date-check")
    page.block(SOURCES, (MARGIN, 1012, W - MARGIN, 1020), "sans", 7.5,
               fill=GREY, align="center", role="sources")
    y = max(entry["box"][3] for entry in page.text_log)
    assert y <= H - 4
    assert Counter(page.story_numbers) == Counter(range(1, 51))
    assert page.pin_numbers == list(range(1, 12))
    assert Counter(page.seat_colours) == Counter({RED: 65, GREY: 65})
    assert any(e["text"] == DATE and e["role"] == "masthead" for e in page.text_log)
    assert any(e["text"] == DATE_CHECK and e["role"] == "date-check" for e in page.text_log)
    # Pixel-space overlap audit includes all page text, including map and key.
    # Separate words on a line may touch bounding-box edges, never intersect.
    for i, first in enumerate(page.text_log):
        ax, ay, ar, ab = first["box"]
        for second in page.text_log[i + 1:]:
            bx, by, br, bb = second["box"]
            assert min(ar, br) - max(ax, bx) <= .05 or min(ab, bb) - max(ay, by) <= .05, ("Overlapping text", first, second)
    return page


def main():
    page = build_page()
    image = page.image.resize((W, H), Image.Resampling.LANCZOS)
    encoded = BytesIO()
    image.save(encoded, format="PNG", optimize=True, compress_level=9)
    payload = encoded.getvalue()
    assert len(payload) <= 1048576, len(payload)
    path = Path(__file__).resolve().with_name("entry.png")
    path.write_bytes(payload)
    print(f"entry.png: {len(payload)} bytes; {W}x{H} RGB PNG")
    print("Count check: 50 stories, numbered 1–50 exactly once; 11 map pins; 7 regions; 14 fields.")
    print("Layout check: all text fits its boxes; no overlapping text; final y <= H - 4.")


if __name__ == "__main__":
    main()
