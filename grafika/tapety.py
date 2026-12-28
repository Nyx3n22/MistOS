#!/usr/bin/env python3
"""Generuje tapety MistOS. Wymaga: python3-opencv python3-numpy.  Uzycie: python3 grafika/tapety.py"""
import os, cv2, numpy as np
W, H = 2560, 1440
CEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'rootfs-overlay', 'usr', 'share', 'backgrounds', 'mistos')
# nazwa: (ziarno, niebo gora, niebo dol, blask, tarcza, mgla, 5 warstw gor, pozycja tarczy x/y)
P = {
 '1-mgla':   (11, (8,22,33), (120,188,190), (70,74,60), (236,250,246), (150,206,205), [(112,170,174),(70,128,136),(38,88,98),(18,54,65),(7,24,33)], (.68,.36)),
 '2-swit':   (23, (92,124,176), (255,205,178), (90,60,30), (255,244,226), (255,214,196), [(222,168,178),(186,128,156),(136,92,134),(88,62,106),(48,38,72)], (.32,.44)),
 '3-noc':    (37, (6,8,26), (58,62,132), (46,46,84), (232,234,255), (112,118,196), [(76,80,152),(52,56,122),(34,38,92),(20,23,62),(9,11,34)], (.76,.24)),
 '4-zachod': (52, (52,28,84), (255,138,92), (110,64,10), (255,226,160), (255,158,124), [(206,92,104),(156,62,98),(104,42,84),(62,28,62),(30,15,38)], (.56,.47)),
 '5-las':    (71, (22,48,44), (196,220,168), (56,62,30), (250,252,226), (188,216,176), [(130,170,132),(84,134,104),(48,98,78),(26,64,54),(12,34,30)], (.24,.30)),
 '7-neon':   (101, (20,6,44), (255,60,172), (90,20,90), (255,236,120), (190,60,214), [(150,40,190),(104,28,160),(66,20,124),(38,14,86),(18,8,48)], (.5,.42)),
 '8-lod':    (117, (96,150,206), (232,246,255), (40,50,60), (255,255,255), (236,248,255), [(196,222,242),(156,194,226),(112,158,204),(74,120,172),(44,84,134)], (.30,.27)),
 '9-pustynia':(131, (64,110,150), (255,214,150), (100,70,30), (255,250,226), (250,206,150), [(232,170,112),(208,132,82),(172,98,64),(126,66,50),(78,40,38)], (.74,.30)),
 'a-ocean':  (149, (4,20,52), (40,168,206), (30,70,90), (222,250,255), (76,180,214), [(40,132,178),(26,100,150),(16,70,118),(10,46,86),(5,24,52)], (.38,.32)),
 'b-wisnia': (163, (120,72,112), (255,198,214), (80,40,50), (255,246,248), (255,204,220), [(232,150,180),(198,108,150),(152,76,122),(104,50,92),(58,28,58)], (.62,.28)),
 'c-zorza':  (177, (4,14,30), (28,120,100), (20,110,80), (220,255,240), (54,190,150), [(34,128,120),(24,94,100),(16,64,78),(10,40,56),(5,20,32)], (.80,.20)),
 '6-grafit': (88, (20,22,26), (132,140,150), (50,50,50), (242,244,246), (166,174,184), [(116,124,134),(82,90,100),(56,62,72),(34,39,47),(18,21,27)], (.70,.33)),
}
def rysuj(seed, gora, dol, blask, tarcza, mgla, warstwy, poz):
    rng = np.random.default_rng(seed); f32 = np.float32; mgla = np.array(mgla, f32)
    t = np.clip(np.linspace(0, 1, H, dtype=f32) * 1.25, 0, 1)[:, None] ** 1.7
    img = np.repeat((np.array(gora, f32) * (1 - t) + np.array(dol, f32) * t)[:, None, :], W, 1)
    yy, xx = np.mgrid[0:H // 4, 0:W // 4].astype(f32)
    g = np.exp(-(((xx - W / 4 * poz[0]) / 150) ** 2 + ((yy - H / 4 * (poz[1] + .04)) / 110) ** 2))
    img += cv2.resize(g, (W, H), interpolation=cv2.INTER_CUBIC)[..., None] * np.array(blask, f32)
    m = np.zeros((H, W), np.uint8); cv2.circle(m, (int(W * poz[0]), int(H * poz[1])), 74, 255, -1, cv2.LINE_AA)
    m = m.astype(f32)[..., None] / 255 * .88; img = img * (1 - m) + np.array(tarcza, f32) * m
    x, Y = np.arange(W, dtype=f32), np.arange(H, dtype=f32)[:, None]
    for i, ((b, a), c) in enumerate(zip([(.50, 95), (.60, 120), (.70, 125), (.81, 120), (.93, 95)], warstwy)):
        h = np.zeros(W, f32)
        for o in range(8):
            n = int(3 * 1.9 ** o) + 4; v = np.interp(x, np.linspace(0, W, n), rng.uniform(-1, 1, n)).astype(f32)
            h += v * .56 ** o if o > 1 else cv2.GaussianBlur(v[None], (0, 0), 90)[0] * .6 ** o
        top = H * b - h * a * .8; maska = np.clip(Y - top[None], 0, 1)[..., None]; k = .62 - .1 * i
        d = np.clip((Y - top[None]) / (H * .24), 0, 1)[..., None]; mg = mgla * (1 - i * .17)
        img = img * (1 - maska) + (np.array(c, f32) * (1 - d * k) + mg * d * k) * maska
        if i < 4:
            nz = cv2.resize(rng.random((6, 14)).astype(f32), (W // 4, H // 4), interpolation=cv2.INTER_CUBIC)
            yb = np.exp(-((np.arange(H // 4, dtype=f32)[:, None] - H / 4 * (b + .115)) / 22) ** 2)
            q = cv2.resize(np.clip(nz, 0, 1) * yb, (W, H), interpolation=cv2.INTER_CUBIC)[..., None] * .5
            img = img * (1 - q) + mg * 1.1 * q
    img += rng.normal(0, 1.1, (H, W, 1)).astype(f32)
    return np.clip(img, 0, 255).astype(np.uint8)[..., ::-1]
# Klasyczne: miekkie fale w bieli, szarosci i czerni. Te same wzory rysuje ruchomy ekran hasla (fale.js), wiec zmiany robic w obu miejscach.
FALE = [(.34, .115, .4, 2.1), (.46, .105, 2.3, .6), (.58, .100, 4.4, 3.4), (.70, .090, .9, 5.2), (.83, .075, 3.2, 1.5)]   # wysokosc, amplituda, fazy
K = {  # nazwa: (tlo gora, tlo dol, grzbiet, glebia, moc cienia)
 '0-klasyczna-jasna': ((252, 252, 253), (226, 226, 230), (255, 255, 255), (208, 208, 213), .17),
 '0-klasyczna-szara': ((150, 151, 156), (112, 113, 118), (186, 187, 192), (98, 99, 104), .26),
 '0-klasyczna-ciemna': ((30, 30, 32), (16, 16, 18), (78, 78, 83), (17, 17, 19), .55),
}
def klasyczna(gora, dol, grzbiet, glebia, cien):
    f32 = np.float32; Y = np.arange(H, dtype=f32)[:, None]; x = np.arange(W, dtype=f32) / W / 1.4 * 2 * np.pi; img = (np.array(gora, f32) * (1 - Y / H) + np.array(dol, f32) * Y / H)[:, None, :].repeat(W, 1)
    for b, a, f1, f2 in FALE:
        kr = (H * (b + a * (.62 * np.sin(x + f1) + .38 * np.sin(2 * x + f2))))[None]; d = Y - kr
        img *= (1 - cien * np.exp(np.minimum(d, 0) / (.055 * H)))[..., None]; m = np.clip(d, 0, 1)[..., None]; k = np.clip(d / (.42 * H), 0, 1)[..., None] ** .72
        img = img * (1 - m) + (np.array(grzbiet, f32) * (1 - k) + np.array(glebia, f32) * k) * m
    return np.clip(img + np.random.default_rng(5).normal(0, .8, (H, W, 1)).astype(f32), 0, 255).astype(np.uint8)[..., ::-1]
if __name__ == '__main__':
    os.makedirs(CEL, exist_ok=True)
    os.makedirs(os.path.join(CEL, 'mini'), exist_ok=True)   # miniatury do Ustawien
    for n, f, a in [(n, rysuj, a) for n, a in P.items()] + [(n, klasyczna, a) for n, a in K.items()]:
        o = f(*a); cv2.imwrite(os.path.join(CEL, n + '.jpg'), o, [cv2.IMWRITE_JPEG_QUALITY, 94])
        cv2.imwrite(os.path.join(CEL, 'mini', n + '.jpg'), cv2.resize(o, (480, 270), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print('tapety gotowe')
