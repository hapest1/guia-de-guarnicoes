# Gera as máscaras do avatar (etapa A3 do "Avante, Tropa!") a partir da arte do soldado do minijogo (tropa/dq-soldado-*.webp, 384 px).
# Cada pixel recebe uma classe: 0 nada, 1 pele, 2 cabelo, 3 farda escura (verde), 4 farda clara, 5 boina.
# Saída: av-<pose>.png (tons de cinza: classe*50), do mesmo tamanho da arte. Só precisa rodar de novo se a arte do soldado mudar.
# Uso (na pasta bizu): python tropa_mascara.py tropa tropa      (precisa de numpy e Pillow)
import sys, numpy as np
from PIL import Image
ORIG, SAIDA = sys.argv[1], sys.argv[2]
# cabeça de cada pose (centro x, centro y, raio x, raio y) em 384 px: dentro dela verde é boina e marrom é cabelo
CABECA = {'frente': (194, 105, 62, 62), 'parado': (194, 105, 62, 62), 'arremesso': (180, 105, 64, 62)}
OLHOS = (179, 209)
def hls(a):
    r, g, b = [a[..., i].astype(float) / 255 for i in range(3)]
    mx, mn = np.maximum(np.maximum(r, g), b), np.minimum(np.minimum(r, g), b)
    l = (mx + mn) / 2; d = mx - mn
    s = np.where(d == 0, 0, d / np.where(l > .5, 2 - mx - mn, mx + mn + 1e-9))
    h = np.zeros_like(l); dd = np.where(d == 0, 1, d)
    h = np.where(mx == r, ((g - b) / dd) % 6, np.where(mx == g, (b - r) / dd + 2, (r - g) / dd + 4)) * 60
    return np.where(d == 0, 0, h), l, s
def faz(pose):
    im = Image.open('%s/dq-soldado-%s.webp' % (ORIG, pose)).convert('RGBA'); a = np.array(im)
    H, W = a.shape[:2]; h, l, s = hls(a); al = a[..., 3] > 128
    yy, xx = np.mgrid[0:H, 0:W]; cx, cy, rx, ry = CABECA[pose]
    cab = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1
    bota = yy > H * .835
    cor = al & (l > .075) & (s > .28)
    pele = cor & (h >= 12) & (h <= 46) & (l >= .44)
    marrom = cor & (h >= 5) & (h < 47) & (l < .44)
    verde = cor & (h >= 47) & (h <= 125) & (l < .44)
    claro = cor & (h >= 36) & (h < 58) & (l >= .30) & (l < .60) & ~pele
    m = np.zeros((H, W), np.uint8)
    m[pele] = 1
    topo = cab & (yy < 128)                       # só a parte de cima da cabeça é boina; a gola é farda
    cabelo = cab & marrom
    if pose == 'frente':
        cabelo &= yy < 113                        # de frente: cabelo e sobrancelha; nariz, boca e orelha ficam como estão
        for ox in OLHOS:
            olho = ((xx - ox) / 11.0) ** 2 + ((yy - 119) / 12.0) ** 2 <= 1
            m[olho & (l < .6)] = 0; cabelo &= ~olho   # íris e brilho do olho não mudam de cor
    m[cabelo] = 2
    m[~topo & (verde | (marrom & ~cab)) & ~bota] = 3
    m[~topo & claro & ~bota & (m != 2)] = 4
    m[topo & (verde | claro | (cor & (h >= 47) & (h <= 125) & (l < .7)))] = 5
    Image.fromarray(m * 50, 'L').save('%s/av-%s.png' % (SAIDA, pose), optimize=True)
    return a, m
if __name__ == '__main__':
    for p in CABECA:
        a, m = faz(p); print(p, [int((m == k).sum()) for k in range(6)])
