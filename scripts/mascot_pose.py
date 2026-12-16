"""Articulated 2D mascot, drawn in local joint coordinates."""
from collections import Counter
from math import atan2, cos, hypot, pi, sin, sqrt

from PIL import Image, ImageDraw

from add_character import CHARACTER_ALIASES

INK = "#122449"
BLUE = "#254bb9"
WHITE = "#f7fbff"
SKIN = "#bf7246"
PALETTE = {
    "presenter": (BLUE, "#243f9e"), "researcher": (WHITE, BLUE),
    "ecologist": ("#61753a", "#a88956"), "astronaut": ("#e1eafa", WHITE),
    "maker": ("#25395b", BLUE), "archivist": ("#1f3974", "#193878"),
}


def ik(start, target, length, bend):
    """Return elbow/knee and reachable endpoint of an equal-link chain."""
    dx, dy = target[0] - start[0], target[1] - start[1]
    distance = min(2 * length, hypot(dx, dy))
    angle = atan2(dy, dx)
    ux, uy = cos(angle), sin(angle)
    height = bend * sqrt(max(0, length**2 - distance**2 / 4))
    mid = (start[0]+ux*distance/2-uy*height, start[1]+uy*distance/2+ux*height)
    return mid, (start[0]+ux*distance, start[1]+uy*distance)


def face(role, w, gaze, opening, shape, time):
    image = Image.new("RGBA", (240, 220))
    pen = ImageDraw.Draw(image)
    gx, gy = gaze
    x, y = 120 + 12 * gx, 116 + 8 * gy
    pen.ellipse((21, 6, 219, 201), "#18378d", INK, 4)
    pen.ellipse((32, 25, 208, 202), SKIN, INK, 3)
    pen.ellipse((25, 8, 215, 119), BLUE, INK, 3)
    pen.ellipse((34, 44, 206, 200), SKIN)
    pen.arc((29, 26, 211, 164), 199, 341, WHITE, 13)
    pen.arc((28, 40, 212, 166), 200, 340, "#18337c", 9)
    if role == "astronaut":
        pen.ellipse((7, 1, 233, 219), outline="#b6d8f9", width=8)
    for side in (-1, 1):
        ear = 120 + side * 92
        pen.ellipse((ear-18, 87, ear+18, 151), "#d6e4ff", INK, 3)
        pen.ellipse((ear-11, 94, ear+11, 142), WHITE)
    pen.line((x-12, y, x+12, y), INK, 5)
    blink = max(w["piscar"], w["rir"], w["chorar"], max(0, 1-abs(time % 3.7-3.45)/0.09))
    for side in (-1, 1):
        eye = x + side * 35
        pen.ellipse((eye-31, y-31, eye+31, y+31), "#e6a270", "#122e80", 6)
        height = (1-blink) * (18 + 5*max(w["assustado"], w["surpreendido"]))
        if height > 3:
            pen.ellipse((eye-20, y-height, eye+20, y+height), WHITE)
            px, py = eye + gx*8, y + gy*6
            radius = min(13, height*0.7)
            pen.ellipse((px-radius, py-radius, px+radius, py+radius), INK)
            pen.ellipse((px-5, py-6, px, py-1), WHITE)
        else:
            pen.arc((eye-17, y-6, eye+17, y+6), 0, 180, INK, 4)
        brow = y-38-(7+side*4)*w["curioso"]-7*max(w["assustado"], w["surpreendido"])-side*8*w["confuso"]
        slope = 10*(w["zangado"]-w["triste"]-w["chorar"])
        pen.line((eye-side*13, brow+slope, eye+side*15, brow), "#382337", 5)
        if w["chorar"] > 0.3:
            drop = y+25+24*((time*1.5+side*0.2) % 1)
            pen.ellipse((eye-4, drop, eye+4, drop+12), "#7ad9ff")
    pen.arc((x-7, y+12, x+7, y+23), 0, 180, "#86452f", 3)
    smile = 5*(1-w["neutro"]) + 7*max(w["feliz"], w["rir"]) - 15*max(w["triste"], w["chorar"], w["zangado"])
    mouth = y+44
    width = 19 - 9*max(w["surpreendido"], w["assustado"])
    if shape:
        width, opening = {"A": (18, 0.95), "E": (23, 0.42), "O": (10, 0.92),
                          "M": (16, 0), "rest": (18, 0)}[shape]
    elif opening is None:
        opening = max(w["surpreendido"], w["assustado"], w["rir"], w["chorar"])
    if opening > 0.09:
        height = 2 + opening * 12
        pen.ellipse((x-width, mouth-height, x+width, mouth+height), "#542032")
        pen.arc((x-width+4, mouth-height+1, x+width-4, mouth+height-2), 205, 335, WHITE, 3)
    else:
        pen.line([(x+i, mouth+smile*(1-(i/width)**2)) for i in range(-int(width), int(width)+1)], INK, 4)
    return image


def draw_frame(plan, time, sampled, level):
    weights, phases, clocks, gaze = sampled
    w, p, clock = Counter(weights), Counter(phases), Counter(clocks)
    role = CHARACTER_ALIASES.get(plan["character"], plan["character"])
    jacket, pants = PALETTE[role]
    frame = Image.new("RGBA", (768, 576))
    body = Image.new("RGBA", (600, 600))
    draw = ImageDraw.Draw(body)

    def limb(points, colour, width):
        for paint, size in ((INK, width+5), (colour, width)):
            draw.line(points, paint, size, joint="curve")
            for x, y in points:
                draw.ellipse((x-size/2, y-size/2, x+size/2, y+size/2), paint)

    moving = max(w["andar"], w["correr"])
    stride = sin(2*pi*(1.05*clock["andar"]+1.85*clock["correr"])) * moving
    dance = sin(2*pi*1.2*clock["dancar"]) * w["dancar"]
    seat = max(w["sentado"], w["sentar"]*p["sentar"], w["levantar"]*(1-p["levantar"]))
    kneel = w["ajoelhar"]
    jump = p["saltar"]
    crouch = w["saltar"]*(max(0, 1-abs(jump-0.14)/0.14) + max(0, 1-abs(jump-0.86)/0.14))
    airborne = w["saltar"]*max(0, sin(pi*(jump-0.21)/0.58))
    hip = 379 + seat*58 + kneel*65 + crouch*24 - abs(stride)*4
    sway = w["balancar"]*sin(clock["balancar"]*4)
    lean = 24*w["inclinar_tronco"]+13*dance+8*sway+12*w["empurrar"]
    spin = 2*pi*p["rodopiar"]
    twist = 1-0.38*w["rodar"]-0.66*(1-abs(cos(spin)))
    chest = 300+lean
    top = hip-108+8*crouch-4*airborne
    if seat > 0.1:
        draw.rounded_rectangle((222, 444, 373, 464), 6, "#8c542e", INK, 3)
        for leg in (235, 357):
            draw.line((leg, 464, leg, 538), INK, 9)
    for side in (-1, 1):
        start = (300+side*24, hip)
        foot = (300+side*(33+stride*55+seat*24)+dance*16,
                515-max(0, side*stride)*(30+22*w["correr"])-kneel*side*16)
        knee, toe = ik(start, foot, 70, -side)
        limb([start, knee, toe], pants, 41)
        x, y = toe
        draw.rounded_rectangle((x-31, y-11, x+31, y+21), 14, BLUE, INK, 3)
        draw.rounded_rectangle((x-31, y+11, x+31, y+21), 5, WHITE, INK, 2)
    bag_shift = 5*sin(time*4-0.8)*(moving+w["dancar"])+5*sin(time*2.8)
    draw.rounded_rectangle((chest-75+bag_shift, top+5, chest+47, hip-7), 20, "#244696", INK, 4)
    radius = 57*twist
    draw.rounded_rectangle((chest-radius, top-12, chest+radius, hip+12), 20, jacket, INK, 4)
    draw.line((chest, top, chest, hip+9), WHITE if jacket!=WHITE else BLUE, 10)
    badge = {"presenter":"S", "researcher":"+", "astronaut":"*", "ecologist":"E", "maker":"M", "archivist":"A"}[role]
    draw.ellipse((chest+10, top+19, chest+32, top+41), WHITE, INK, 2)
    draw.text((chest+21, top+30), badge, fill=INK, anchor="mm")
    gx = gaze[0]+w["olhar_direita"]-w["olhar_esquerda"]+0.8*w["virar"]+0.55*w["apontar"]
    gy = gaze[1]+w["olhar_baixo"]-w["olhar_cima"]+w["baixar_cabeca"]-w["levantar_cabeca"]
    gaze = tuple(max(-1, min(1, v))*(1-w["camara"]) for v in (gx, gy))
    speech = max(w["falar"], w["explicar"], w["apresentar"])
    shape = None
    for cue, value in plan.get("visemes", []):
        if time >= cue:
            shape = value
    opening = level if speech else None
    if speech and level is None:
        opening = speech*abs(sin(11*max(clock["falar"], clock["explicar"], clock["apresentar"])))
    head = face(role, w, gaze, opening, shape, time)
    angle = 9*w["curioso"]+15*w["inclinar"]-8*w["pensativo"]+4*dance-4*sway
    head = head.rotate(angle, resample=Image.Resampling.BICUBIC)
    body.alpha_composite(head, (round(chest-120+gaze[0]*9), round(top-208+gaze[1]*8)))
    for side in (-1, 1):
        shoulder = (chest+side*(radius-4), top+23)
        point = w["apontar"] if side == 1 else 0
        wave = max(w["acenar"], w["cumprimentar"]) if side == 1 else 0
        lift = max(w["levantar_maos"]*p["levantar_maos"], w["baixar_bracos"]*(1-p["baixar_bracos"]),
                   wave, 0.5*w["dancar"]*(1+side*dance))
        gesture = max(w["apresentar"], w["explicar"]*(0.65+0.35*cos(clock["explicar"]*5)))
        reach = max(w["esticar"], point, w["empurrar"], gesture)
        grasp = max(w["segurar"], w["agarrar"], w["pegar"], w["largar"]*(1-p["largar"]))
        hold = max(w["segurar"], w["pegar"]*p["pegar"], w["largar"]*(1-p["largar"]))
        reach_down = max(w["pegar"]*(1-p["pegar"]), w["largar"]*sin(pi*p["largar"]))
        tx = shoulder[0]+side*(19+99*reach+46*lift-141*w["cruzar"]-17*grasp)
        ty = shoulder[1]+112-123*reach-211*lift-83*w["cruzar"]-66*hold
        tx += side*stride*32+wave*24*sin(12*(clock["acenar"]+clock["cumprimentar"]))
        ty += 18*gesture+8*reach_down
        elbow, hand = ik(shoulder, (tx, ty), 61, side)
        limb([shoulder, elbow, hand], jacket, 30)
        x, y = hand
        glove = BLUE if role == "astronaut" else SKIN
        if point > 0.4:
            limb([hand, (x+31, y-4)], glove, 11)
        elif max(lift, gesture) > 0.3 and grasp < 0.3:
            for finger in range(-2, 3):
                limb([hand, (x+finger*9, y-30+abs(finger)*4)], glove, 7)
        draw.ellipse((x-16, y-16, x+16, y+16), glove, INK, 3)
        if side == 1 and (hold > 0.05 or w["empurrar"] > 0.05):
            draw.rounded_rectangle((x+6, y-30, x+53, y+22), 6, "#edb243", INK, 3)
    fall = max(w["cair"]*p["cair"], w["levantar_do_chao"]*(1-p["levantar_do_chao"]))
    if fall:
        body = body.rotate(-86*fall, resample=Image.Resampling.BICUBIC)
    if spin:
        body = body.resize((round(600 * (0.14 + 0.86 * abs(cos(spin)))), 600))
        if cos(spin) < 0:
            body = body.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    x = 384+160*w["mudar_posicao"]*(2*p["mudar_posicao"]-1)
    x += 125*moving*(2*max(p["andar"], p["correr"])-1)
    x += 590*(p["sair"]-(1-p["entrar"] if "entrar" in weights else 0))
    y = 303-64*airborne+122*fall
    frame.alpha_composite(body, (round(x-body.width/2), round(y-body.height/2)))
    if "desaparecer" in weights:
        frame.putalpha(frame.getchannel("A").point(lambda value: value*(1-p["desaparecer"])))
    return frame
