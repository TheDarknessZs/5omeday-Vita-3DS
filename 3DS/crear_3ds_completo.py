"""5omeday para 3DS: 5 días. Necesita crear_3ds.py y crear_vita.py en la misma carpeta."""
import json
import re
import shutil
import subprocess
import textwrap
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

import crear_3ds as d
import crear_vita as v

NEGROS = set("""Talk1 Talk3D0 Talk3DBend1 End8 End61 End71 End91 EndTwelve End101 End12 End13 End22 End31
End4 End5 EndEleven EndEleven3 EndEleven4 EndEleven5 EndEleven6 EndEleven7 EndBend2
HiddenEnd1Text2 HiddenEnd2Text2""".split())
CG = {"End13": (0, 330), "End22": (4, None), "EndEleven3": (0, 339), "EndEleven4": (0, 329),
      "EndEleven5": (0, 333), "EndEleven6": (0, 328), "EndBend2": (4, 332)}
PULSADOS = {"End6", "End7", "End9", "End10", "HiddenEnd1Text1", "HiddenEnd2Text1"}


def dia_de(b):
    m = re.match(r"Talk(\d)D", b)
    if m:
        return int(m[1])
    if b.startswith("Talk"):
        return 1
    fijos = {"End6": 1, "End61": 1, "HiddenEnd1Text1": 1, "HiddenEnd1Text2": 1, "End7": 2, "End71": 2,
             "HiddenEnd2Text1": 2, "HiddenEnd2Text2": 2, "End8": 3, "End9": 4, "End91": 4, "EndTwelve": 4}
    return fijos.get(b, 5)


romfs = d.PROYECTO / "romfs"
shutil.rmtree(d.PROYECTO, ignore_errors=True)
romfs.mkdir(parents=True)
datos = d.EXTRAIDO / "Datos"
escena = json.loads(next(datos.glob("*level2_387.json")).read_text(encoding="utf-8"))
letra = ImageFont.load_default(size=17)
hechas = {}


def guardar(clave, crear):
    """Cada imagen distinta se guarda una sola vez y recibe un número."""
    if clave not in hechas:
        hechas[clave] = len(hechas)
        d.pantalla(crear(), romfs / f"i{hechas[clave]}.bin")
    return hechas[clave]


def arriba(cara, noche, pulsado, nombre, rojo):
    fondo = d.sprite(*((d.S2, 209) if noche else (d.S0, 342))).resize((960, 544))
    frente = d.sprite(*((d.S2, 207) if noche else (d.S0, 341))).resize((960, 544))
    mira = d.sprite(*d.FACES[cara])
    mira = mira.resize((round(mira.width * 1360 / mira.height), 1360))
    capa = Image.new("RGBA", (960, 544))
    capa.paste(mira, ((960 - mira.width) // 2, 50))
    if noche:
        r, g, b, a = capa.split()
        capa = Image.merge("RGBA", (r.point(lambda x: x * 47 // 100), g.point(lambda x: x * 51 // 100),
                                    b.point(lambda x: x * 69 // 100), a))
    fondo.alpha_composite(capa)
    fondo.alpha_composite(frente)
    ident = (200 if pulsado else 201) if noche else (327 if pulsado else 337)
    boton = d.sprite(d.S2 if noche else d.S0, ident)
    boton = boton.crop(boton.getbbox())
    boton = boton.resize((88, round(boton.height * 88 / boton.width)))
    fondo.alpha_composite(boton, (436, 484 - boton.height // 2))
    im = ImageEnhance.Brightness(ImageOps.fit(fondo, (400, 240))).enhance(0.72).convert("RGBA")
    if rojo:
        im = Image.blend(im, Image.new("RGBA", im.size, (110, 0, 0, 255)), 0.4)
    if nombre:
        t = ImageDraw.Draw(im)
        t.rectangle((4, 214, 80, 236), fill=(0, 0, 0, 255), outline=(200, 190, 170, 255))
        t.text((42, 225), nombre, anchor="mm", font=letra, fill=(255, 255, 255, 255))
    return im


def abajo(texto="", opciones=(), paso=46):
    im = Image.new("RGB", (320, 240), (28, 26, 24))
    t = ImageDraw.Draw(im)
    if opciones:
        for n, o in enumerate(opciones):
            y = 8 + n * paso
            t.rectangle((12, y, 307, y + paso - 6), fill=(70, 70, 70))
            t.multiline_text((160, y + (paso - 6) // 2), textwrap.fill(o, 34), anchor="mm", align="center",
                             font=ImageFont.load_default(size=14), fill="white")
    else:
        t.rectangle((10, 30, 309, 164), fill=(8, 8, 8), outline=(150, 145, 135))
        t.multiline_text((20, 40), textwrap.fill(texto, 32), font=letra, fill="white", spacing=4)
    return im


def con_menu(im):
    ImageDraw.Draw(im).text((8, 236), "MENU", anchor="ls", font=letra, fill="white")
    return im


def con_boton(im):
    b = d.boton(337)
    im = im.convert("RGBA")
    im.alpha_composite(b, (160 - b.width // 2, 206 - b.height // 2))
    ImageDraw.Draw(im).text((8, 6), "MENU", font=letra, fill="white")
    return im


def limpio(t):
    return " ".join(re.sub(r"<[^>]*>", "", t).split())


# La lógica sale de la versión de Vita
flujo = dict(re.findall(r"^  (\w+) = \{(.*)\},$", v.JUEGO_LUA, re.M))
bloques = [b for b in flujo if b in escena]
ident = {b: n for n, b in enumerate(bloques)}
lineas, tabla = [], []
for b in bloques:
    inicio = len(lineas)
    dia = dia_de(b)
    noche = dia in (3, 4)
    for i, l in enumerate(escena[b]):
        voz, ref, texto = 0, l["Voice"], limpio(l["speakEN"])
        if ref["m_PathID"]:
            origen = d.buscar("Audio", d.ARCHIVOS[ref["m_FileID"]], ref["m_PathID"])
            voz = d.sonido(origen, romfs / f"v{len(lineas)}.raw")
        revelado = (b in ("End1", "End11", "End12", "End13", "End2", "End21", "End22", "End3", "End31")
                    or (b == "Talk4D2" and i >= 8) or (b == "Talk4D4" and i >= 14))
        nombre = ("[Mari]" if revelado else "[???]") if voz else "Guard"
        cara = l["FaceNum"] if 0 <= l["FaceNum"] < len(d.FACES) else 0
        if b in CG and i >= CG[b][0]:
            n = CG[b][1]
            origen = ("sharedassets1.assets", 22) if n is None else (d.S0, n)
            top = guardar(("cg", origen), lambda: ImageOps.fit(d.sprite(*origen), (400, 240)))
        elif b in NEGROS:
            top = guardar("negro", lambda: Image.new("RGB", (400, 240)))
        else:
            clave = (cara, noche, b in PULSADOS, nombre, b == "EndBend4")
            top = guardar(clave, lambda: arriba(*clave))
        normal = guardar(("t", texto, b in NEGROS or b in PULSADOS),
                         lambda: abajo(texto) if b in NEGROS or b in PULSADOS else con_boton(abajo(texto)))
        lineas.append(f"{{{top},{normal},{voz},{l['HiddenEndNum']}}}")
    f = flujo[b]
    campo = lambda patron: (re.search(patron, f) or [None, None])[1]
    rutas = re.findall(r'"(\w+)"', campo(r"rutas = \{([^}]*)\}") or "")
    img, img2, img1, n_op = -1, -1, -1, 0
    if campo(r'op = "(\w+)"'):
        clave_op = campo(r'op = "(\w+)"')
        e = json.loads(next(datos.glob(f"*sharedassets2.assets_{escena[clave_op]['m_PathID']}.json")).read_text(encoding="utf-8"))
        textos = [limpio(e[f"Choice{k}"]["En"]) for k in range(1, e["ChoiceCount"] + 1)]
        n_op = len(textos)
        img = guardar(("o", tuple(textos)), lambda: con_menu(abajo(opciones=textos)))
        if b == "Talk3DEx2":
            img1 = guardar(("o1", b), lambda: con_menu(abajo(opciones=textos[1:])))
        if b == "Talk4D41":
            img2 = guardar(("o2", b), lambda: con_menu(abajo(opciones=textos[:2])))
    ir = campo(r'ir = "(\w+)"')
    dest = [ident.get(r, -2) for r in rutas] + [-1] * 3
    final = campo(r'final = "(\w+)"')
    tabla.append("{%d,%d,%d,%s,%d,{%d,%d,%d},%d,%d,%d,%d,%s,%d,%d}" % (
        inicio, len(escena[b]), ident[ir] if ir else -1, campo(r"dia = (\d)") or 0, n_op, *dest[:3],
        img, img1, img2, int(campo(r"musica = (\d)") or 0), f'"{final}"' if final else "0", dia, b in NEGROS))
    print("Listo el bloque", b)


def titulo(firma=True):
    fondo = ImageEnhance.Brightness(arriba(0, False, False, "", False)).enhance(0.3).convert("RGBA")
    t = ImageDraw.Draw(fondo)
    t.text((24, 90), "5omeday", font=ImageFont.load_default(size=44), fill="white")
    if firma:
        t.text((392, 232), "Port by TheDarknessZs", anchor="rs", font=letra, fill="white")
    return fondo


MENUS = [["New game", "Continue", "Gallery", "Achievements", "Credits", "Exit"], ["Resume", "Save data", "Load data", "Go to title"],
         ["Slot 1", "Slot 2", "Slot 3", "Slot 4", "Back"], ["Yes - end the game", "No"],
         ["Yes - return to title", "No"]]
menus = [guardar(("m", n), lambda: abajo(opciones=m, paso=38 if n == 0 else 46)) for n, m in enumerate(MENUS)]
t_titulo = guardar("titulo", titulo)
carteles = [guardar(("dia", n), lambda: abajo(f"DAY {n}  -  press A")) for n in range(1, 6)]
negro = guardar("negro", lambda: Image.new("RGB", (400, 240)))

canciones = [("sharedassets1.assets", 14), ("sharedassets1.assets", 15), ("sharedassets1.assets", 13),
             (d.S0, 278), (d.S0, 279)]
frec = [d.sonido(d.buscar("Audio", *c), romfs / f"m{n}.raw") for n, c in enumerate(canciones, 1)]
pulsar = d.sonido(d.buscar("Audio", d.S0, 277), romfs / "pulsar.raw")

LOGROS = [(f"End{n}", t) for n, t in enumerate(["5omeday", "The Same Stars", "Routine",
          "A Forgotten Star", "Condemnation", "Hasty", "Regret", "Self-righteous", "Alienation", "Grudge",
          "A Falling Star's Goodbye", "You're No Dragon", "Dawn's Falling Star"], 1)]
LOGROS += [("HiddenEnd1", "Coward"), ("HiddenEnd2", "Mercy")]
chica = ImageFont.load_default(size=11)


def lista(libres):
    im = Image.new("RGB", (320, 240), (28, 26, 24))
    t = ImageDraw.Draw(im)
    for n, (_, nombre) in enumerate(LOGROS):
        x, y = 4 + n // 8 * 158, 4 + n % 8 * 29
        t.rectangle((x, y, x + 153, y + 26), fill=(140, 30, 30) if libres else (70, 70, 70))
        t.text((x + 77, y + 13), nombre if libres else "???", anchor="mm", font=chica, fill="white")
    return im


def aviso(nombre):
    im = Image.new("RGB", (400, 240))
    t = ImageDraw.Draw(im)
    t.rectangle((60, 4, 339, 29), fill=(70, 70, 70))
    t.text((200, 16), "Achievement: " + nombre, anchor="mm", font=letra, fill="white")
    return im


limpias = ImageEnhance.Brightness(ImageOps.fit(d.sprite(d.S0, 347), (400, 240))).enhance(0.9).convert("RGBA")
estrellas = limpias.copy()
ImageDraw.Draw(estrellas).text((392, 232), "Port by TheDarknessZs", anchor="rs", font=letra, fill="white")
cuadros = [titulo(False), d.sprite(d.S0, 330), d.sprite("sharedassets1.assets", 22), d.sprite(d.S0, 339),
           d.sprite(d.S0, 329), d.sprite(d.S0, 333), d.sprite(d.S0, 328), d.sprite(d.S0, 332), limpias]
grandes = [guardar(("g", n), lambda: ImageOps.fit(c.convert("RGB"), (400, 240))) for n, c in enumerate(cuadros)]
ENTRADAS = [[0], [1], [2], [3, 4, 5], [6], [7], [8]]


def rejilla(libres):
    im = Image.new("RGB", (320, 240), (28, 26, 24))
    t = ImageDraw.Draw(im)
    for n, e in enumerate(ENTRADAS):
        x, y = 4 + n % 4 * 79, 40 + n // 4 * 60
        if libres:
            im.paste(ImageOps.fit(cuadros[e[0]].convert("RGB"), (74, 45)), (x, y))
        else:
            t.rectangle((x, y, x + 73, y + 44), fill=(70, 70, 70))
            t.text((x + 37, y + 22), "Locked", anchor="mm", font=chica, fill="white")
    t.text((160, 18), "Gallery", anchor="mm", font=letra, fill="white")
    t.text((8, 232), "BACK", anchor="ls", font=letra, fill="white")
    return im


def creditos():
    im = Image.new("RGB", (320, 240), (28, 26, 24))
    ImageDraw.Draw(im).multiline_text((10, 10), "\n".join([
        "5omeday - original game", "Scenario and programming: Indigo Ingots", "Art: polaritia",
        "Music and sound: Kazura's MUSIC", "Voice of Mari: Nako Natsuki", "Publisher: Waku Waku Games", "",
        "3DS fan port (unofficial)", "Port by: TheDarknessZs", "Built with devkitPro", "",
        "Please support the game on Steam.", "", "BACK"]), font=chica, fill="white", spacing=4)
    return im


extra = {"LOGRO_NO": guardar("l0", lambda: lista(False)), "LOGRO_SI": guardar("l1", lambda: lista(True)),
         "GAL_NO": guardar("r0", lambda: rejilla(False)), "GAL_SI": guardar("r1", lambda: rejilla(True)),
         "T_CREDITOS": guardar("cr", creditos), "T_ESTRELLAS": guardar("es", lambda: estrellas)}
avisos = [guardar(("av", f), lambda: aviso(n)) for f, n in LOGROS]

cab = "".join(f"#define B_{b} {n}\n" for b, n in ident.items())
cab += "typedef struct{int top,txt,voz,oculto;}Linea;\n"
cab += ("typedef struct{int ini,n,ir,dia_sig,nop,dest[3],img,img1,img2,musica;const char*final;"
        "int dia,negro;}Bloque;\n")
cab += "static const Linea L[]={%s};\nstatic const Bloque BL[]={%s};\n" % (",".join(lineas), ",".join(tabla))
cab += "static const int MENU_IMG[]={%s},MENU_N[]={6,4,5,2,2},CARTEL[]={%s};\n" % (
    ",".join(map(str, menus)), ",".join(map(str, carteles)))
cab += "static const int FREC_M[]={0,%s};\n#define FREC_PULSAR %d\n#define T_TITULO %d\n#define T_NEGRO %d\n" % (
    ",".join(map(str, frec)), pulsar, t_titulo, negro)
cab += "".join(f"#define {k} {n}\n" for k, n in extra.items())
cab += "static const char*FIN_ID[15]={%s};\n" % ",".join(f'"{f}"' for f, _ in LOGROS)
cab += "static const int AVISO[15]={%s},GRANDE[9]={%s};\n" % (",".join(map(str, avisos)), ",".join(map(str, grandes)))
(d.PROYECTO / "datos.h").write_text(cab, encoding="utf-8")

# Motor: reutiliza las funciones de sonido de la primera prueba
sonido_c = d.CODIGO[d.CODIGO.index("typedef struct { s16"):d.CODIGO.index("static void mostrar")]
sonido_c = sonido_c.replace("static u8 arriba_img[400 * 240 * 3], abajo_img[320 * 240 * 3];",
                            "static u8 A[400*240*3], B[320*240*3];")
motor = r'''
enum {M_TITULO, M_PAUSA, M_SLOTS, M_SALIR, M_VOLVER, JUEGO, OPCIONES, DIA, LOGROS, GALERIA, CREDITOS};
static int antes, cuadro, foto, nota, nota_cuadros, estrellado;
static u8 N[400*240*3];
static int estado, sel, blq, lin, dia, marcas, pista, guardando, volver, espera, cual_img, nvis, vis[3], salir;
enum {F1=1, F2=2, F2A=4, CASI=8, F3=16, GIRO=32, F4=64, F5=128};

static void imagen(int n, u8 *dst, size_t tam) {
    char r[32]; snprintf(r, sizeof r, "romfs:/i%d.bin", n); cargar(r, dst, tam);
}
static void arriba(int n) { imagen(n, A, sizeof A); }
static void abajo(int n) { imagen(n, B, sizeof B); }
static void musica_n(int n) {
    char r[32];
    pista = n;
    if (!n) { callar(&musica, 0); return; }
    snprintf(r, sizeof r, "romfs:/m%d.raw", n); tocar(&musica, 0, r, FREC_M[n], true);
}
static void decir(void) {
    int g = BL[blq].ini + lin; char r[32];
    estado = JUEGO; arriba(L[g].top); abajo(L[g].txt);
    callar(&voz, 1);
    if (L[g].voz) { snprintf(r, sizeof r, "romfs:/v%d.raw", g); tocar(&voz, 1, r, L[g].voz, false); }
}
static void empezar(int b) {
    blq = b; lin = 0; espera = 0; dia = BL[b].dia;
    if (b == B_Talk5) marcas |= F1;
    if (b == B_Talk2D2) marcas |= F2;
    if (b == B_Talk2DEx3) marcas |= F2A;
    if (b == B_Talk2DEx5) marcas |= CASI;
    if (b == B_Talk3D3) marcas |= F3;
    if (b == B_Talk3DBend1) { marcas |= GIRO; musica_n(0); }
    if (b == B_Talk4D2) marcas |= F4;
    if (b == B_Talk4D4) marcas |= F4 | F5;
    decir();
}
static void menu(int m) { if (estado == JUEGO || estado == OPCIONES) antes = estado; estado = m; sel = 0; callar(&voz, 1); abajo(MENU_IMG[m]); }
static bool tiene(const char *id) {
    char todo[600] = {0}, marca[24];
    FILE *f = fopen("sdmc:/3ds/5omeday/ends.txt", "r");
    if (f) { fread(todo, 1, sizeof todo - 1, f); fclose(f); }
    snprintf(marca, sizeof marca, "[%s]", id);
    return strstr(todo, marca) != NULL;
}
static void apuntar(const char *id) {
    FILE *f = fopen("sdmc:/3ds/5omeday/ends.txt", "a");
    if (f) { fprintf(f, "[%s]", id); fclose(f); }
}
static void titulo(void) {
    char ultimo[24] = "End1";
    FILE *f = fopen("sdmc:/3ds/5omeday/last.txt", "r");
    if (f) { if (fscanf(f, "%23s", ultimo) != 1) ultimo[0] = 0; fclose(f); }
    estrellado = tiene("Star") && !strcmp(ultimo, "End1");
    arriba(estrellado ? T_ESTRELLAS : T_TITULO); musica_n(1); menu(M_TITULO); }
static void cartel(int n) {
    dia = n; estado = DIA; musica_n(0); callar(&voz, 1); arriba(T_NEGRO); abajo(CARTEL[n - 1]);
}
static void comenzar_dia(void) {
    if (dia == 1) empezar(B_Talk1);
    else if (dia == 2) { musica_n(2); empezar(B_Talk2D1); }
    else if (dia == 3) empezar(B_Talk3D0);
    else if (dia == 4) {
        if (marcas & GIRO) empezar(B_Talk4DBend0); else { musica_n(2); empezar(B_Talk4D1); }
    } else {
        int amigos = !!(marcas & F1) + ((marcas & (F2 | F2A)) == (F2 | F2A)) + !!(marcas & F3);
        int b, m = 0;
        if (marcas & GIRO) b = B_EndBend3;
        else if (marcas & F5) { b = B_End1; m = 4; }
        else if ((marcas & F4) && amigos > 1) { b = B_End2; m = 4; }
        else if (marcas & F4) { b = B_End3; m = 1; }
        else if (amigos == 3) b = B_EndEleven;
        else if (amigos > 0) { b = B_End4; m = 3; }
        else { b = B_End5; m = 3; }
        musica_n(m); empezar(b);
    }
}
static void preguntar(void) {
    const Bloque *b = &BL[blq];
    int img = b->img;
    nvis = 0;
    for (int k = 0; k < b->nop; k++) vis[nvis++] = k;
    if (blq == B_Talk3DEx2 && (marcas & (F1 | F2 | F2A)) == (F1 | F2 | F2A)) { nvis = 1; vis[0] = 1; img = b->img1; }
    if (blq == B_Talk4D41 && (marcas & (F1 | F2 | F2A | F3)) != (F1 | F2 | F2A | F3)) { nvis = 2; img = b->img2; }
    estado = OPCIONES; sel = 0; cual_img = img; callar(&voz, 1); abajo(img);
}
static void terminar(const char *final) {
    if (!tiene(final)) {
        apuntar(final);
        for (int n = 0; n < 15; n++)
            if (!strcmp(final, FIN_ID[n])) { nota_cuadros = 240; imagen(AVISO[n], N, sizeof N); }
    }
    if (!strcmp(final, "End1") && !tiene("Star")) {
        bool todos = true;
        for (int n = 0; n < 13; n++) todos = todos && tiene(FIN_ID[n]);
        if (todos) apuntar("Star");
    }
    FILE *f = fopen("sdmc:/3ds/5omeday/last.txt", "w");
    if (f) { fputs(final, f); fclose(f); }
    titulo();
}
static void avanzar(void) {
    const Bloque *b = &BL[blq];
    if (lin + 1 < b->n) { lin++; decir(); return; }
    if (b->ir >= 0) {
        if (blq == B_Talk1) musica_n(1);
        if (blq == B_Talk3D0) musica_n(1);
        if (b->musica) musica_n(b->musica);
        empezar(b->ir);
    } else if (b->nop) preguntar();
    else if (b->dia_sig) cartel(b->dia_sig);
    else if (blq == B_Talk3D1) empezar((marcas & CASI) ? B_Talk3DEx1 : B_Talk3DEx2);
    else if (b->final) terminar(b->final);
}
static void pulsar(void) {
    int oculto = L[BL[blq].ini + lin].oculto;
    if (BL[blq].negro || blq == B_EndBend4) return;
    if (dia == 5 && blq != B_End1 && blq != B_End2 && blq != B_End21 && blq != B_End3 && blq != B_EndBend3) return;
    musica_n(0); tocar(&efecto, 2, "romfs:/pulsar.raw", FREC_PULSAR, false);
    if (oculto == 1) empezar(B_HiddenEnd1Text1);
    else if (oculto == 2) empezar(B_HiddenEnd2Text1);
    else if (dia == 5) empezar((marcas & GIRO) ? B_EndBend4 : B_End10);
    else if (dia == 1) empezar(B_End6);
    else if (dia == 2) empezar(B_End7);
    else if (dia == 4 && (marcas & GIRO)) empezar(B_EndTwelve);
    else if (dia == 4 && (marcas & F4)) empezar(B_End9);
    else empezar(B_End8);
}
static bool es_boton_final(void) {
    return blq == B_End6 || blq == B_End7 || blq == B_End9 || blq == B_End10
        || blq == B_HiddenEnd1Text1 || blq == B_HiddenEnd2Text1;
}
static void guardar(int n) {
    char r[48]; snprintf(r, sizeof r, "sdmc:/3ds/5omeday/save%d.txt", n);
    FILE *f = fopen(r, "w");
    if (f) { fprintf(f, "%d %d %d %d %d", blq, lin, marcas, pista, espera); fclose(f); }
}
static bool leer(int n) {
    char r[48]; int b, l, m, p, e;
    snprintf(r, sizeof r, "sdmc:/3ds/5omeday/save%d.txt", n);
    FILE *f = fopen(r, "r");
    if (!f) return false;
    bool ok = fscanf(f, "%d %d %d %d %d", &b, &l, &m, &p, &e) == 5;
    fclose(f);
    if (!ok || b < 0 || b >= (int)(sizeof BL / sizeof *BL) || l < 0 || l >= BL[b].n) return false;
    blq = b; lin = l; marcas = m; dia = BL[b].dia; musica_n(p); decir(); espera = e;
    return true;
}
static void ver_galeria(void);
static void ver_logros(void);
static void elegir(int k) {
    if (estado == OPCIONES) {
        int dest = BL[blq].dest[vis[k]];
        if (dest == -2) { decir(); espera = 1; } else empezar(dest);
    } else if (estado == M_TITULO) {
        if (k == 0) { marcas = 0; cartel(1); }
        else if (k == 1) { volver = M_TITULO; guardando = 0; menu(M_SLOTS); }
        else if (k == 2) ver_galeria();
        else if (k == 3) ver_logros();
        else if (k == 4) { estado = CREDITOS; abajo(T_CREDITOS); }
        else menu(M_SALIR);
    } else if (estado == M_PAUSA) {
        if (k == 0) { if (antes == OPCIONES) preguntar(); else decir(); }
        else if (k == 3) menu(M_VOLVER);
        else { guardando = k == 1; volver = M_PAUSA; menu(M_SLOTS); }
    } else if (estado == M_SLOTS) {
        if (k == 4) menu(volver);
        else if (guardando) { guardar(k + 1); decir(); }
        else leer(k + 1);
    } else if (estado == M_SALIR) { if (k == 0) salir = 1; else menu(M_TITULO); }
    else if (estado == M_VOLVER) { if (k == 0) titulo(); else menu(M_PAUSA); }
}
static void copiar(u8 *dst, const u8 *src, int x0, int y0, int w, int h) {
    for (int x = x0; x < x0 + w; x++) {
        size_t p = (x * 240 + 240 - y0 - h) * 3;
        memcpy(dst + p, src + p, h * 3);
    }
}
static bool libre(int n) {
    static const char *const req[7] = {0, "End1", "End2", "End11", "End11", "End13", "Star"};
    return !req[n] || tiene(req[n]);
}
static const int PRIMERO[7] = {0, 1, 2, 3, 6, 7, 8};
static void ver(int n) {
    foto = n; cuadro = 0;
    arriba(libre(n) ? GRANDE[PRIMERO[n]] : T_NEGRO);
}
static void ver_galeria(void) {
    static u8 si[320*240*3];
    estado = GALERIA; abajo(GAL_NO); imagen(GAL_SI, si, sizeof si);
    for (int n = 0; n < 7; n++) if (libre(n)) copiar(B, si, 4 + n % 4 * 79, 40 + n / 4 * 60, 74, 45);
    ver(0);
}
static void ver_logros(void) {
    static u8 si[320*240*3];
    estado = LOGROS; abajo(LOGRO_NO); imagen(LOGRO_SI, si, sizeof si);
    for (int n = 0; n < 15; n++) if (tiene(FIN_ID[n])) copiar(B, si, 4 + n / 8 * 158, 4 + n % 8 * 29, 154, 27);
}
static void punto(u8 *fb, int x, int y, int lado, int b, int g, int r, int alfa) {
    for (int i = x; i < x + lado; i++)
        for (int j = y; j < y + lado; j++)
            if (i >= 0 && i < 400 && j >= 0 && j < 240) {
                u8 *p = fb + (i * 240 + 239 - j) * 3;
                p[0] += (b - p[0]) * alfa / 255; p[1] += (g - p[1]) * alfa / 255; p[2] += (r - p[2]) * alfa / 255;
            }
}
static void polvo(u8 *fb, int cuantos, bool rojo) {
    static int tiempo;
    tiempo++;
    for (int n = 0; n < cuantos; n++) {
        int v = rojo ? 12 : 1;
        int x = (n * 137 + tiempo * v * (n % 3 - 1) / 8 + 40000) % 400;
        int y = 239 - (n * 91 + tiempo * v * (1 + n % 3) / 8) % 240;
        if (!rojo) punto(fb, x, y, 1 + n % 2, 215, 240, 255, 110);
        else if (n % 2) punto(fb, x, y, 3, 10, 10, 190, 220);
        else punto(fb, x, y, 3, 0, 0, 15, 220);
    }
}
static void fugaces(u8 *fb) {
    static int t;
    t++;
    for (int m = 0; m < 3; m++) {
        int a = (t * (3 + m) + m * 260) % 700;
        int x = 520 - a + m * 60, y = -60 + a / 2 + m * 25;
        for (int k = 0; k < 24; k++) punto(fb, x + k * 2, y - k, k < 6 ? 2 : 1, 255, 230, 210, 250 - k * 10);
    }
}
static void marco(u8 *fb, int y0, int alto) {
    for (int x = 12; x <= 307; x++)
        for (int y = y0; y <= y0 + alto; y++)
            if (x < 15 || x > 304 || y < y0 + 3 || y > y0 + alto - 3) {
                u8 *p = fb + (x * 240 + 239 - y) * 3; p[0] = 0; p[1] = 0; p[2] = 220;
            }
}

int main(void) {
    gfxInitDefault();
    romfsInit();
    bool hay_audio = R_SUCCEEDED(ndspInit());
    mkdir("sdmc:/3ds/5omeday", 0777);
    titulo();
    while (aptMainLoop() && !salir) {
        hidScanInput();
        u32 k = hidKeysDown();
        touchPosition t = {0};
        bool toque = k & KEY_TOUCH;
        if (toque) hidTouchRead(&t);
        if (estado == JUEGO) {
            bool menu_t = toque && t.px < 70 && t.py < 28;
            bool boton = toque && t.px >= 115 && t.px <= 205 && t.py >= 175;
            if ((k & KEY_START) || menu_t) menu(M_PAUSA);
            else if (((k & KEY_X) || boton) && !es_boton_final()) pulsar();
            else if (!espera && ((k & KEY_A) || toque)) avanzar();
        } else if (estado == DIA) {
            if ((k & KEY_A) || toque) comenzar_dia();
        } else if (estado == LOGROS || estado == CREDITOS) {
            if ((k & (KEY_A | KEY_B)) || toque) menu(M_TITULO);
        } else if (estado == GALERIA) {
            if ((k & KEY_B) || (toque && t.px < 70 && t.py > 205)) { arriba(estrellado ? T_ESTRELLAS : T_TITULO); menu(M_TITULO); }
            if (estado == GALERIA) {
                if (k & KEY_RIGHT) ver((foto + 1) % 7);
                if (k & KEY_LEFT) ver((foto + 6) % 7);
                if (toque && t.py >= 40 && t.py < 160) {
                    int n = (t.py - 40) / 60 * 4 + (t.px - 4) / 79;
                    if (n >= 0 && n < 7) { if (n == foto) k |= KEY_A; else ver(n); }
                }
                if ((k & KEY_A) && foto == 3 && libre(3)) { cuadro = (cuadro + 1) % 3; arriba(GRANDE[3 + cuadro]); }
            }
        } else if (estado == OPCIONES && ((k & KEY_START) || (toque && t.px < 70 && t.py > 205))) {
            menu(M_PAUSA);
        } else {
            int n = estado == OPCIONES ? nvis : MENU_N[estado];
            int paso = estado == M_TITULO ? 38 : 46;
            if (k & KEY_UP) sel = (sel + n - 1) % n;
            if (k & KEY_DOWN) sel = (sel + 1) % n;
            if (toque && t.py >= 8 && (t.py - 8) / paso < n) elegir((t.py - 8) / paso);
            else if (k & KEY_A) elegir(sel);
        }
        u8 *abajo_fb = gfxGetFramebuffer(GFX_BOTTOM, GFX_LEFT, NULL, NULL);
        u8 *arriba_fb = gfxGetFramebuffer(GFX_TOP, GFX_LEFT, NULL, NULL);
        memcpy(arriba_fb, A, sizeof A);
        memcpy(abajo_fb, B, sizeof B);
        if (estado == GALERIA) {
            int x = 2 + foto % 4 * 79, y = 38 + foto / 4 * 60;
            for (int i = x; i < x + 78; i++) { punto(abajo_fb, i, y, 2, 0, 0, 220, 255); punto(abajo_fb, i, y + 47, 2, 0, 0, 220, 255); }
        } else if (estado < JUEGO || estado == OPCIONES) {
            int paso = estado == M_TITULO ? 38 : 46;
            marco(abajo_fb, 8 + sel * paso, paso - 6);
        }
        if ((estado == JUEGO || estado == OPCIONES) && !BL[blq].negro) {
            if (blq == B_EndBend4) polvo(arriba_fb, 150, true); else polvo(arriba_fb, 30, false);
        }
        if (estrellado && (estado == M_TITULO || estado == M_SALIR)) fugaces(arriba_fb);
        if (nota_cuadros > 0) { nota_cuadros--; copiar(arriba_fb, N, 60, 4, 280, 26); }
        gfxFlushBuffers(); gfxSwapBuffers(); gspWaitForVBlank();
    }
    callar(&musica, 0); callar(&voz, 1); callar(&efecto, 2);
    if (hay_audio) ndspExit();
    romfsExit(); gfxExit();
    return 0;
}
'''
inicio = '#include <3ds.h>\n#include <stdio.h>\n#include <string.h>\n#include <sys/stat.h>\n#include "datos.h"\n'
(d.PROYECTO / "main.c").write_text(inicio + sonido_c + motor, encoding="utf-8")
# Permisos tomados de la plantilla LiamPlaysDK/3DS_Homebrew_Template
RSF = r'''BasicInfo:
  Title: "5omeday"
  CompanyCode: "00"
  ProductCode: "CTR-P-5OMD"
  ContentType: Application
  Logo: Homebrew
RomFs:
  RootPath: "romfs"
TitleInfo:
  UniqueId: 0xF5D0A
  Category: Application
CardInfo:
  MediaSize: 128MB
  MediaType: Card1
  CardDevice: None
Option:
  UseOnSD: true
  FreeProductCode: true
  MediaFootPadding: false
  EnableCrypt: false
  EnableCompress: true
AccessControlInfo:
  FileSystemAccess:
   - Debug
   - DirectSdmc
   - DirectSdmcWrite
  IdealProcessor: 0
  AffinityMask: 1
  Priority: 16
  MaxCpu: 0x9E
  DisableDebug: false
  EnableForceDebug: false
  CanWriteSharedPage: false
  CanUsePrivilegedPriority: false
  CanUseNonAlphabetAndNumber: false
  PermitMainFunctionArgument: false
  CanShareDeviceMemory: false
  RunnableOnSleep: false
  SpecialMemoryArrange: false
  CoreVersion: 2
  DescVersion: 2
  ReleaseKernelMajor: "02"
  ReleaseKernelMinor: "33"
  MemoryType: Application
  HandleTableSize: 512
  SystemModeExt: Legacy
  CpuSpeed: 804MHz
  EnableL2Cache: true
  CanAccessCore2: true
  IORegisterMapping:
   - 1ff50000-1ff57fff
   - 1ff70000-1ff77fff
  MemoryMapping:
   - 1f000000-1f5fffff:r
  SystemCallAccess:
    ArbitrateAddress: 34
    Break: 60
    CancelTimer: 28
    ClearEvent: 25
    ClearTimer: 29
    CloseHandle: 35
    ConnectToPort: 45
    ControlMemory: 1
    CreateAddressArbiter: 33
    CreateEvent: 23
    CreateMemoryBlock: 30
    CreateMutex: 19
    CreateSemaphore: 21
    CreateThread: 8
    CreateTimer: 26
    DuplicateHandle: 39
    ExitProcess: 3
    ExitThread: 9
    GetCurrentProcessorNumber: 17
    GetHandleInfo: 41
    GetProcessId: 53
    GetProcessIdOfThread: 54
    GetProcessIdealProcessor: 6
    GetProcessInfo: 43
    GetResourceLimit: 56
    GetResourceLimitCurrentValues: 58
    GetResourceLimitLimitValues: 57
    GetSystemInfo: 42
    GetSystemTick: 40
    GetThreadContext: 59
    GetThreadId: 55
    GetThreadIdealProcessor: 15
    GetThreadInfo: 44
    GetThreadPriority: 11
    MapMemoryBlock: 31
    OutputDebugString: 61
    QueryMemory: 2
    ReleaseMutex: 20
    ReleaseSemaphore: 22
    SendSyncRequest1: 46
    SendSyncRequest2: 47
    SendSyncRequest3: 48
    SendSyncRequest4: 49
    SendSyncRequest: 50
    SetThreadPriority: 12
    SetTimer: 27
    SignalEvent: 24
    SleepThread: 10
    UnmapMemoryBlock: 32
    WaitSynchronization1: 36
    WaitSynchronizationN: 37
  ServiceAccessControl:
   - APT:U
   - $hioFIO
   - $hostio0
   - $hostio1
   - ac:u
   - boss:U
   - cam:u
   - ir:rst
   - cfg:u
   - dlp:FKCL
   - dlp:SRVR
   - dsp::DSP
   - frd:u
   - fs:USER
   - gsp::Gpu
   - hid:USER
   - http:C
   - mic:u
   - ndm:u
   - news:s
   - nwm::UDS
   - ptm:u
   - pxi:dev
   - soc:U
   - gsp::Lcd
   - y2r:u
   - ldr:ro
   - ir:USER
   - ir:u
   - csnd:SND
   - am:u
   - ns:s
SystemControlInfo:
  SaveDataSize: 0K
  RemasterVersion: 0
  StackSize: 0x40000
  Dependency:
    ac: 0x0004013000002402L
    am: 0x0004013000001502L
    boss: 0x0004013000003402L
    camera: 0x0004013000001602L
    cecd: 0x0004013000002602L
    cfg: 0x0004013000001702L
    codec: 0x0004013000001802L
    csnd: 0x0004013000002702L
    dlp: 0x0004013000002802L
    dsp: 0x0004013000001a02L
    friends: 0x0004013000003202L
    gpio: 0x0004013000001b02L
    gsp: 0x0004013000001c02L
    hid: 0x0004013000001d02L
    http: 0x0004013000002902L
    i2c: 0x0004013000001e02L
    ir: 0x0004013000003302L
    mcu: 0x0004013000001f02L
    mic: 0x0004013000002002L
    ndm: 0x0004013000002b02L
    news: 0x0004013000003502L
    nim: 0x0004013000002c02L
    nwm: 0x0004013000002d02L
    pdn: 0x0004013000002102L
    ps: 0x0004013000003102L
    ptm: 0x0004013000002202L
    ro: 0x0004013000003702L
    socket: 0x0004013000002e02L
    spi: 0x0004013000002302L
    ssl: 0x0004013000002f02L
'''


def crear_cia():
    """Empaqueta el .cia si makerom.exe y bannertool.exe están junto a este programa."""
    aqui = Path(__file__).resolve().parent
    makerom, bannertool = aqui / "makerom.exe", aqui / "bannertool.exe"
    if not (makerom.is_file() and bannertool.is_file()):
        print("Sin .cia: faltan makerom.exe o bannertool.exe")
        return
    p = d.PROYECTO
    titulo(False).convert("RGB").resize((256, 128)).save(p / "banner.png")
    with wave.open(str(p / "banner.wav"), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(44100)
        w.writeframes(bytes(44100 * 4))
    (p / "app.rsf").write_text(RSF, encoding="utf-8")
    subprocess.run([str(bannertool), "makebanner", "-i", "banner.png", "-a", "banner.wav", "-o", "banner.bnr"],
                   check=True, cwd=p)
    subprocess.run([str(makerom), "-f", "cia", "-o", "5omeday.cia", "-rsf", "app.rsf", "-target", "t",
                    "-exefslogo", "-elf", "5omeday.elf", "-icon", "5omeday.smdh", "-banner", "banner.bnr"],
                   check=True, cwd=p)
    print("Listo:", p / "5omeday.cia")


print("Compilando...")
if __name__ == "__main__":
    d.compilar()
    crear_cia()
