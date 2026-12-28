"""Primera prueba de 5omeday para 3DS (día 1) usando tu copia extraída del juego."""
import array
import json
import os
import shutil
import subprocess
import textwrap
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

DESCARGAS = Path.home() / "Downloads"
EXTRAIDO = DESCARGAS / "5omeday_extraido"
PROYECTO = DESCARGAS / "5omeday_3ds"
DKP = Path(r"C:\devkitPro")

S0, S2 = "sharedassets0.assets", "sharedassets2.assets"
FACES = [(S0, 338), (S0, 326), (S2, 194), (S2, 197), (S2, 191), (S0, 325), (S2, 204),
         (S2, 190), (S0, 336), (S2, 206), (S2, 202), (S2, 196), (S2, 203), (S2, 195),
         (S2, 188), (S2, 193), (S2, 198), (S2, 189), (S2, 192), (S2, 199), (S2, 205)]
ARCHIVOS = {2: S0, 3: S2, 5: "sharedassets1.assets"}


def buscar(carpeta, archivo, ident):
    hallados = sorted((EXTRAIDO / carpeta).glob(f"*__{archivo}_{ident}.*"))
    if not hallados:
        raise SystemExit(f"Falta en {carpeta}: {archivo} {ident}")
    return hallados[0]


def sprite(archivo, ident):
    return Image.open(buscar("Sprite", archivo, ident)).convert("RGBA")


def pantalla(imagen, destino):
    """Guarda la imagen en el formato de la pantalla de la 3DS (girada, BGR)."""
    r, g, b = imagen.convert("RGB").transpose(Image.Transpose.ROTATE_270).split()
    destino.write_bytes(Image.merge("RGB", (b, g, r)).tobytes())


def sonido(origen, destino):
    """WAV -> PCM mono de 16 bits, a unos 22 kHz. Devuelve la frecuencia."""
    with wave.open(str(origen), "rb") as w:
        canales, ancho, frecuencia = w.getnchannels(), w.getsampwidth(), w.getframerate()
        if ancho != 2:
            raise SystemExit(f"Audio no compatible: {origen.name}")
        muestras = array.array("h", w.readframes(w.getnframes()))
    salto = 2 if frecuencia >= 44100 else 1
    destino.write_bytes(muestras[::canales * salto].tobytes())
    return frecuencia // salto


def boton(ident):
    im = sprite(S0, ident)
    im = im.crop(im.getbbox())
    return im.resize((70, round(im.height * 70 / im.width)))


def abajo(texto, ident_boton):
    lienzo = Image.new("RGBA", (320, 240), (28, 26, 24, 255))
    d = ImageDraw.Draw(lienzo)
    d.rectangle((10, 12, 309, 150), fill=(8, 8, 8, 255), outline=(150, 145, 135, 255))
    d.multiline_text((22, 24), textwrap.fill(texto, 32), font=ImageFont.load_default(size=17),
                     fill=(255, 255, 255, 255), spacing=5)
    d.line((0, 170, 320, 170), fill=(90, 85, 80, 255), width=2)
    b = boton(ident_boton)
    lienzo.alpha_composite(b, (160 - b.width // 2, 205 - b.height // 2))
    return lienzo


CODIGO = r'''
#include <3ds.h>
#include <stdio.h>
#include <string.h>
#include "datos.h"

typedef struct { s16 *datos; ndspWaveBuf buf; } Sonido;
static Sonido musica, voz, efecto;
static u8 arriba_img[400 * 240 * 3], abajo_img[320 * 240 * 3];

static void cargar(const char *ruta, u8 *destino, size_t total) {
    FILE *f = fopen(ruta, "rb");
    if (!f) return;
    fread(destino, 1, total, f);
    fclose(f);
}

static void callar(Sonido *s, int canal) {
    ndspChnWaveBufClear(canal);
    svcSleepThread(20000000LL);
    if (s->datos) linearFree(s->datos);
    s->datos = NULL;
}

static void tocar(Sonido *s, int canal, const char *ruta, int frecuencia, bool repetir) {
    callar(s, canal);
    FILE *f = fopen(ruta, "rb");
    if (!f) return;
    fseek(f, 0, SEEK_END);
    long total = ftell(f);
    rewind(f);
    s->datos = (s16 *)linearAlloc(total);
    if (s->datos) {
        fread(s->datos, 1, total, f);
        DSP_FlushDataCache(s->datos, total);
        ndspChnReset(canal);
        ndspChnSetInterp(canal, NDSP_INTERP_LINEAR);
        ndspChnSetRate(canal, frecuencia);
        ndspChnSetFormat(canal, NDSP_FORMAT_MONO_PCM16);
        memset(&s->buf, 0, sizeof(s->buf));
        s->buf.data_vaddr = s->datos;
        s->buf.nsamples = total / 2;
        s->buf.looping = repetir;
        ndspChnWaveBufAdd(canal, &s->buf);
    }
    fclose(f);
}

static void mostrar(int linea, bool pulsado) {
    char ruta[32];
    snprintf(ruta, sizeof(ruta), "romfs:/t%02d.bin", linea);
    cargar(ruta, arriba_img, sizeof(arriba_img));
    if (pulsado) snprintf(ruta, sizeof(ruta), "romfs:/pulsado.bin");
    else snprintf(ruta, sizeof(ruta), "romfs:/b%02d.bin", linea);
    cargar(ruta, abajo_img, sizeof(abajo_img));
}

static void decir(int linea) {
    char ruta[32];
    mostrar(linea, false);
    callar(&voz, 1);
    if (FREC_VOZ[linea]) {
        snprintf(ruta, sizeof(ruta), "romfs:/v%02d.raw", linea);
        tocar(&voz, 1, ruta, FREC_VOZ[linea], false);
    }
}

int main(void) {
    gfxInitDefault();
    romfsInit();
    bool hay_audio = R_SUCCEEDED(ndspInit());
    int linea = 0;
    bool pulsado = false;

    if (hay_audio) tocar(&musica, 0, "romfs:/musica.raw", FREC_MUSICA, true);
    decir(linea);

    while (aptMainLoop()) {
        hidScanInput();
        u32 teclas = hidKeysDown();
        if (teclas & KEY_START) break;

        bool toque = false, en_boton = false;
        if (teclas & KEY_TOUCH) {
            touchPosition t;
            hidTouchRead(&t);
            toque = true;
            en_boton = t.px >= 115 && t.px <= 205 && t.py >= 175;
        }

        if (!pulsado && ((teclas & KEY_X) || en_boton)) {
            pulsado = true;
            callar(&musica, 0);
            callar(&voz, 1);
            tocar(&efecto, 2, "romfs:/pulsar.raw", FREC_PULSAR, false);
            mostrar(linea, true);
        } else if ((teclas & KEY_A) || (toque && !en_boton)) {
            if (pulsado) {
                pulsado = false;
                linea = 0;
                if (hay_audio) tocar(&musica, 0, "romfs:/musica.raw", FREC_MUSICA, true);
            } else {
                linea = (linea + 1) % LINEAS;
            }
            decir(linea);
        }

        memcpy(gfxGetFramebuffer(GFX_TOP, GFX_LEFT, NULL, NULL), arriba_img, sizeof(arriba_img));
        memcpy(gfxGetFramebuffer(GFX_BOTTOM, GFX_LEFT, NULL, NULL), abajo_img, sizeof(abajo_img));
        gfxFlushBuffers();
        gfxSwapBuffers();
        gspWaitForVBlank();
    }

    callar(&musica, 0);
    callar(&voz, 1);
    callar(&efecto, 2);
    if (hay_audio) ndspExit();
    romfsExit();
    gfxExit();
    return 0;
}
'''


def preparar():
    romfs = PROYECTO / "romfs"
    shutil.rmtree(PROYECTO, ignore_errors=True)
    romfs.mkdir(parents=True)

    escena = next((EXTRAIDO / "Datos").glob("*level2_387.json"))
    lineas = json.loads(escena.read_text(encoding="utf-8"))["Talk2"]
    fondo = sprite(S0, 342).resize((960, 544))
    frente = sprite(S0, 341).resize((960, 544))

    frecuencias = []
    for n, l in enumerate(lineas):
        cara = l["FaceNum"] if 0 <= l["FaceNum"] < len(FACES) else 0
        mira = sprite(*FACES[cara])
        mira = mira.resize((round(mira.width * 1360 / mira.height), 1360))
        capa = Image.new("RGBA", (960, 544))
        capa.paste(mira, ((960 - mira.width) // 2, 50))
        escena_arriba = fondo.copy()
        escena_arriba.alpha_composite(capa)
        escena_arriba.alpha_composite(frente)
        escena_arriba = ImageOps.fit(escena_arriba.convert("RGB"), (400, 240))
        pantalla(ImageEnhance.Brightness(escena_arriba).enhance(0.72), romfs / f"t{n:02d}.bin")

        texto = " ".join(l["speakEN"].split())
        pantalla(abajo(texto, 337), romfs / f"b{n:02d}.bin")

        ref = l["Voice"]
        if ref["m_PathID"]:
            origen = buscar("Audio", ARCHIVOS[ref["m_FileID"]], ref["m_PathID"])
            frecuencias.append(sonido(origen, romfs / f"v{n:02d}.raw"))
        else:
            frecuencias.append(0)

    pantalla(abajo("You pressed the button. (Test: press A to restart.)", 327), romfs / "pulsado.bin")
    musica = sonido(buscar("Audio", ARCHIVOS[5], 14), romfs / "musica.raw")
    pulsar = sonido(buscar("Audio", S0, 277), romfs / "pulsar.raw")

    (PROYECTO / "datos.h").write_text(
        f"#define LINEAS {len(lineas)}\n#define FREC_MUSICA {musica}\n#define FREC_PULSAR {pulsar}\n"
        f"static const int FREC_VOZ[LINEAS] = {{{', '.join(map(str, frecuencias))}}};\n", encoding="utf-8")
    (PROYECTO / "main.c").write_text(CODIGO, encoding="utf-8")


def compilar():
    gcc = DKP / "devkitARM" / "bin" / "arm-none-eabi-gcc.exe"
    herramientas = DKP / "tools" / "bin"
    ctru = DKP / "libctru"
    for necesario in (gcc, herramientas / "3dsxtool.exe", ctru / "include" / "3ds.h"):
        if not necesario.is_file():
            raise SystemExit(f"No encuentro {necesario}. Falta devkitPro para 3DS.")

    arquitectura = ["-march=armv6k", "-mtune=mpcore", "-mfloat-abi=hard", "-mtp=soft"]
    entorno = dict(os.environ, DEVKITPRO=DKP.as_posix(), DEVKITARM=(DKP / "devkitARM").as_posix())
    elf = PROYECTO / "5omeday.elf"
    smdh = PROYECTO / "5omeday.smdh"
    final = PROYECTO / "5omeday.3dsx"

    def ejecutar(*orden):
        subprocess.run([str(x) for x in orden], check=True, env=entorno, cwd=PROYECTO)

    ejecutar(gcc, *arquitectura, "-O2", "-mword-relocations", "-D__3DS__", f"-I{ctru / 'include'}",
             "-specs=3dsx.specs", "main.c", f"-L{ctru / 'lib'}", "-lctru", "-lm", "-o", elf)
    mira = sprite(*FACES[0])
    lado = round(mira.height * 0.23)
    x, y = (mira.width - lado) // 2, round(mira.height * 0.01)
    icono = Image.new("RGBA", (lado, lado), (25, 35, 70, 255))
    icono.alpha_composite(mira.crop((x, y, x + lado, y + lado)))
    icono.convert("RGB").resize((48, 48)).save(PROYECTO / "icon.png")
    ejecutar(herramientas / "smdhtool.exe", "--create", "5omeday",
             "Fan port by TheDarknessZs", "TheDarknessZs", "icon.png", smdh)
    ejecutar(herramientas / "3dsxtool.exe", elf, final, f"--smdh={smdh}", "--romfs=romfs")
    print("\nListo:", final)


if __name__ == "__main__":
    print("Preparando imágenes y audio...")
    preparar()
    print("Compilando...")
    compilar()
