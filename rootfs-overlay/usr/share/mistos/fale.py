"""Plynace fale MistOS do okien GTK (te same co na tapecie). Warstwy rysuja sie raz na rozmiar, potem tylko sie przesuwaja."""
import cairo, math
from wspolne import Ruchome

FALE = ((.34, .115, .4, 2.1, 90), (.46, .105, 2.3, .6, -76), (.58, .100, 4.4, 3.4, 62), (.70, .090, .9, 5.2, -52), (.83, .075, 3.2, 1.5, 44))
CIEMNE = ((30, 30, 32), (16, 16, 18), (84, 84, 90), (17, 17, 19), .55); JASNE = ((252, 252, 253), (226, 226, 230), (255, 255, 255), (208, 208, 213), .17)
class FaleTlo(Ruchome):
    def __init__(self, barwy=CIEMNE, **kw): self.b = barwy; self.roz = None; self.w = []; super().__init__(hexpand=True, vexpand=True, **kw)
    def warstwy(self, W, H):
        gora, dol, gr, gl, cien = self.b; self.roz = (W, H); self.tlo = cairo.LinearGradient(0, 0, 0, H); self.w = []
        for x, k in ((0, gora), (1, dol)): self.tlo.add_color_stop_rgb(x, *(v / 255 for v in k))
        okres = max(2, int(W * 1.4))
        for b, a, f1, f2, cz in FALE:
            y0 = int(H * (b - a - .11)); h = max(1, H - y0 + 14); p = cairo.ImageSurface(cairo.FORMAT_ARGB32, okres + W, h); c = cairo.Context(p); ys = [(x, H * (b + a * (.62 * math.sin(6.28319 * x / okres + f1) + .38 * math.sin(12.56637 * x / okres + f2))) - y0) for x in range(-2, okres + W + 14, 12)]
            def ksztalt(d):
                c.move_to(-2, h + 2); [c.line_to(x, y + d) for x, y in ys]; c.line_to(okres + W + 14, h + 2); c.close_path()
            for i in range(30, 0, -1): ksztalt(-i * H * .0045); c.set_source_rgba(0, 0, 0, cien * .0037 * (31 - i) ** .95); c.fill()
            for i in range(56): ksztalt(H * .42 * (i / 56) ** 1.3); k = i / 55; c.set_source_rgb(*((gr[j] * (1 - k) + gl[j] * k) / 255 for j in range(3))); c.fill()
            self.w.append((p, y0, okres, okres / cz, f1))
    def rysuj(self, _x, c, w, h):
        if self.roz != (w, h): self.warstwy(w, h)
        c.set_source(self.tlo); c.paint()
        for p, y0, okres, v, f in self.w: c.set_source_surface(p, -round((self.t * v) % okres), y0 + round(6 * math.sin(self.t * .45 + f))); c.paint()
