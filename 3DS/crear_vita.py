"""Arma 5omeday.vpk (juego completo: 5 días, logros, polvo, con menús, 4 guardados, galería por finales y táctil) con tu copia del juego y eboot_safe.bin de Lua Player Plus Vita."""
import html
import io
import json
import re
import struct
import textwrap
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps, ImageDraw, ImageFont

DESCARGAS = Path.home() / "Downloads"
EXTRAIDO = DESCARGAS / "5omeday_extraido"
SALIDA = DESCARGAS / "5omeday.vpk"
ARTE = DESCARGAS  # aquí se buscan icon0.png, bg.png, startup.png y pic0.png (opcionales)


def firmar(datos, texto="Port by TheDarknessZs", izquierda=False):
    """Escribe la firma del port en la esquina inferior derecha de una imagen."""
    im = Image.open(io.BytesIO(datos)).convert("RGBA")
    ImageDraw.Draw(im).text((40 if izquierda else im.width - 40, im.height - 14), texto,
                            anchor="ls" if izquierda else "rs",
                            font=ImageFont.load_default(size=24), fill=(255, 255, 255, 255),
                            stroke_width=2, stroke_fill=(0, 0, 0, 255))
    salida = io.BytesIO()
    im.save(salida, "PNG")
    return salida.getvalue()


def imagenes_vita(archivos, propias):
    """Añade icono y banner, convertidos al PNG de 8 bits que exige la Vita."""
    destinos = {"icon0.png": ("sce_sys/icon0.png", (128, 128)),
                "pic0.png": ("sce_sys/pic0.png", (960, 544)),
                "bg.png": ("sce_sys/livearea/contents/bg.png", (840, 500)),
                "startup.png": ("sce_sys/livearea/contents/startup.png", (280, 158))}
    for nombre, (destino, medida) in destinos.items():
        fuente = Image.open(ARTE / nombre) if (ARTE / nombre).is_file() else propias.get(nombre)
        if fuente:
            im = ImageOps.fit(fuente.convert("RGB"), medida)
            salida = io.BytesIO()
            im.quantize(256).save(salida, "PNG")
            archivos[destino] = salida.getvalue()
    bg, inicio = (f"sce_sys/livearea/contents/{n}.png" in archivos for n in ("bg", "startup"))
    if bg and inicio:
        archivos["sce_sys/livearea/contents/template.xml"] = (
            b'<?xml version="1.0" encoding="utf-8"?>\n'
            b'<livearea style="a1" format-ver="01.00" content-rev="1">\n'
            b'<livearea-background><image>bg.png</image></livearea-background>\n'
            b'<gate><startup-image>startup.png</startup-image></gate>\n'
            b'</livearea>\n')
    elif bg or inicio:
        archivos.pop("sce_sys/livearea/contents/bg.png", None)
        archivos.pop("sce_sys/livearea/contents/startup.png", None)
        print("Aviso: el banner necesita bg.png y startup.png juntos.")

# Número de expresión -> (archivo, id), según la lista Faces del juego
S0, S2 = "sharedassets0.assets", "sharedassets2.assets"
FACES = [(S0, 338), (S0, 326), (S2, 194), (S2, 197), (S2, 191), (S0, 325), (S2, 204),
         (S2, 190), (S0, 336), (S2, 206), (S2, 202), (S2, 196), (S2, 203), (S2, 195),
         (S2, 188), (S2, 193), (S2, 198), (S2, 189), (S2, 192), (S2, 199), (S2, 205)]
# Archivo al que apunta cada FileID en la escena del juego
ARCHIVOS = {2: S0, 3: S2, 5: "sharedassets1.assets"}


def buscar(carpeta, archivo, ident):
    encontrados = sorted((EXTRAIDO / carpeta).glob(f"*__{archivo}_{ident}.*"))
    if not encontrados:
        raise SystemExit(f"Missing game file in {carpeta}: {archivo} {ident}")
    return encontrados[0]


def param_sfo():
    """Ficha que la Vita necesita para instalar la aplicación."""
    datos = {
        "APP_VER": "01.00", "ATTRIBUTE": 0x8000, "ATTRIBUTE2": 0, "ATTRIBUTE_MINOR": 0x10,
        "BOOT_FILE": "", "CATEGORY": "gd", "CONTENT_ID": "", "EBOOT_APP_MEMSIZE": 0,
        "EBOOT_ATTRIBUTE": 0, "EBOOT_PHY_MEMSIZE": 0, "LAREA_TYPE": 0,
        "NP_COMMUNICATION_ID": "", "PARENTAL_LEVEL": 0, "PSP2_DISP_VER": "00.000",
        "PSP2_SYSTEM_VER": 0, "STITLE": "5omeday", "TITLE": "5omeday",
        "TITLE_ID": "FDAY00001", "VERSION": "00.00",
    }
    claves, valores, indice = b"", b"", b""
    for k in sorted(datos):
        v = datos[k]
        if isinstance(v, int):
            crudo, tipo = struct.pack("<I", v), 0x0404
        else:
            crudo, tipo = v.encode() + b"\0", 0x0204
        hueco = (len(crudo) + 3) // 4 * 4
        indice += struct.pack("<HHIII", len(claves), tipo, len(crudo), hueco, len(valores))
        claves += k.encode() + b"\0"
        valores += crudo.ljust(hueco, b"\0")
    claves = claves.ljust((len(claves) + 3) // 4 * 4, b"\0")
    inicio_claves = 20 + len(indice)
    cabecera = struct.pack("<4sIIII", b"\0PSF", 0x101, inicio_claves,
                           inicio_claves + len(claves), len(datos))
    return cabecera + indice + claves + valores


ALTO_MIRA = 1360  # acercamiento de Mira (más grande = más cerca)
ARRIBA_MIRA = 50  # más grande = Mira más abajo
BRILLO = 0.72     # el juego de PC se ve más oscuro


def png(imagen):
    imagen = ImageEnhance.Brightness(imagen).enhance(BRILLO)
    salida = io.BytesIO()
    imagen.save(salida, "PNG")
    return salida.getvalue()


def lua(texto):
    texto = re.sub(r"</?(color|size|b|i)[^>]*>", "", texto).strip()
    return '"' + texto.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


JUEGO_LUA = r'''
local blanco = Color.new(255, 255, 255)
local oscuro = Color.new(0, 0, 0, 190)
local gris = Color.new(70, 70, 70, 235)
local marcado = Color.new(140, 30, 30, 245)

local fondo = Graphics.loadImage("app0:/fondo.png")
local frente = Graphics.loadImage("app0:/frente.png")
local boton0 = Graphics.loadImage("app0:/boton0.png")
local boton1 = Graphics.loadImage("app0:/boton1.png")
local fondo_n = Graphics.loadImage("app0:/fondo_n.png")
local frente_n = Graphics.loadImage("app0:/frente_n.png")
local boton0_n = Graphics.loadImage("app0:/boton0_n.png")
local boton1_n = Graphics.loadImage("app0:/boton1_n.png")
local TINTE_NOCHE = Color.new(120, 130, 175)
local marcas = {f1 = false, f2 = false, f2a = false, casi = false, f3 = false, giro = false, f4 = false, f5 = false}
local ORDEN = {"f1", "f2", "f2a", "casi", "f3", "giro", "f4", "f5"}
local MARCA_AL_ENTRAR = {Talk5 = "f1", Talk2D2 = "f2", Talk2DEx3 = "f2a", Talk2DEx5 = "casi",
  Talk3D3 = "f3", Talk3DBend1 = "giro", Talk4D2 = "f4", Talk4D4 = "f4"}
local caras = {}
for _, b in pairs(B) do
  for _, l in ipairs(b) do
    if not caras[l.c] then caras[l.c] = Graphics.loadImage(l.c) end
  end
end

-- Qué pasa al terminar cada bloque de diálogo
local FLUJO = {
  Talk1 = {ir = "Talk2", musica = 1},
  Talk2 = {op = "Choice01_01", rutas = {"Talk3", "Talk4"}},
  Talk3 = {dia = 2},
  Talk4 = {op = "Choice01_02", rutas = {"Talk5", "Talk6"}},
  Talk5 = {dia = 2},
  Talk6 = {dia = 2},
  Talk2D1 = {op = "Choice02_01", rutas = {"Talk2D2", "Talk2D3"}},
  Talk2D2 = {ir = "Talk2DEx1"},
  Talk2D3 = {ir = "Talk2DEx1"},
  Talk2DEx1 = {op = "Choice02_Ex01", rutas = {"Talk2DEx2", "Talk2DEx3", "Talk2DEx4"}},
  Talk2DEx2 = {dia = 3},
  Talk2DEx3 = {dia = 3},
  Talk2DEx4 = {op = "Choice02_Ex02", rutas = {"Talk2DEx5", "Talk2DEx6"}},
  Talk2DEx5 = {dia = 3},
  Talk2DEx6 = {dia = 3},
  Talk3D0 = {ir = "Talk3D1", musica = 1},
  Talk3D1 = {segun = "casi", si = "Talk3DEx1", no = "Talk3DEx2"},
  Talk3DEx1 = {op = "Choice03_Ex01", rutas = {"Talk3DBend1", "Talk3DEx2"}},
  Talk3DEx2 = {op = "Choice03_01", rutas = {"Talk3D2", "Talk3D3"}},
  Talk3D2 = {dia = 4},
  Talk3D3 = {dia = 4},
  Talk3DBend1 = {dia = 4},
  End8 = {fin = "END 8", final = "End8"},
  Talk4D1 = {op = "Choice04_00", rutas = {"Talk4D41", "Talk4D42"}},
  Talk4D41 = {op = "Choice04_01", rutas = {"Talk4D2", "Talk4D3", "Talk4D4"}},
  Talk4D2 = {dia = 5},
  Talk4D3 = {dia = 5},
  Talk4D4 = {dia = 5},
  Talk4D42 = {dia = 5},
  Talk4DBend0 = {dia = 5},
  End9 = {ir = "End91"},
  End91 = {fin = "END 9", final = "End9"},
  EndTwelve = {fin = "END 12", final = "End12"},
  End1 = {op = "ChoiceEnd01", rutas = {"End11"}},
  End11 = {ir = "End12"},
  End12 = {ir = "End13"},
  End13 = {fin = "END 1", final = "End1"},
  End2 = {op = "ChoiceEnd02", rutas = {"End21"}},
  End21 = {ir = "End22"},
  End22 = {fin = "END 2", final = "End2"},
  End3 = {ir = "End31"},
  End31 = {fin = "END 3", final = "End3"},
  End4 = {fin = "END 4", final = "End4"},
  End5 = {fin = "END 5", final = "End5"},
  EndEleven = {ir = "EndEleven3"},
  EndEleven3 = {ir = "EndEleven4"},
  EndEleven4 = {ir = "EndEleven5"},
  EndEleven5 = {ir = "EndEleven6"},
  EndEleven6 = {ir = "EndEleven7"},
  EndEleven7 = {fin = "END 11", final = "End11"},
  EndBend3 = {op = "ChoiceEndBend01_01", rutas = {"ESPERA", "ESPERA", "ESPERA"}},
  EndBend4 = {ir = "EndBend2", musica = 5},
  EndBend2 = {fin = "END 13", final = "End13"},
  End10 = {ir = "End101"},
  End101 = {fin = "END 10", final = "End10"},
  End6 = {ir = "End61"},
  End61 = {fin = "END 6", final = "End6"},
  End7 = {ir = "End71"},
  End71 = {fin = "END 7", final = "End7"},
  HiddenEnd1Text1 = {ir = "HiddenEnd1Text2"},
  HiddenEnd1Text2 = {fin = "HIDDEN END 1", final = "HiddenEnd1"},
  HiddenEnd2Text1 = {ir = "HiddenEnd2Text2"},
  HiddenEnd2Text2 = {fin = "HIDDEN END 2", final = "HiddenEnd2"},
}

Sound.init()
local musica, voz, efecto = nil, nil, nil
local bloque, i, opciones, elegida, cartel, pulsado, cara, dia
local pista, esperando = 0, false
local PULSABLE5 = {End1 = true, End2 = true, End21 = true, End3 = true, EndBend3 = true}
-- imagen que aparece a partir de cierta línea en los finales
local CG_DE = {End13 = {1, "cg1"}, End22 = {5, "cg2"}, EndEleven3 = {1, "cg3"}, EndEleven4 = {1, "cg4"},
  EndEleven5 = {1, "cg5"}, EndEleven6 = {1, "cg6"}, EndBend2 = {5, "cg7"}}

local function callar()
  if voz then Sound.close(voz); voz = nil end
end

local function parar_musica()
  if musica then Sound.close(musica); musica = nil end
  pista = 0
end

local function tocar_musica(n)
  parar_musica()
  musica = Sound.open(MUSICA[n])
  pista = n
  Sound.play(musica, true)
end

local function decir()
  callar()
  local l = B[bloque][i]
  cara = caras[l.c]
  if l.v then voz = Sound.open(l.v); Sound.play(voz, false) end
end

local function empezar(nombre)
  bloque, i, opciones, cartel, esperando = nombre, 1, nil, nil, false
  if MARCA_AL_ENTRAR[nombre] then marcas[MARCA_AL_ENTRAR[nombre]] = true end
  if nombre == "Talk4D4" then marcas.f5 = true end
  if nombre == "Talk3DBend1" then parar_musica() end
  decir()
end

local function preguntar(paso)
  callar()
  opciones = {textos = OP[paso.op], rutas = paso.rutas}
  -- como en PC: con ciertas respuestas anteriores solo queda la segunda opción
  if paso.op == "Choice03_01" and marcas.f1 and marcas.f2 and marcas.f2a then
    opciones = {textos = {OP[paso.op][2]}, rutas = {paso.rutas[2]}}
  end
  if paso.op == "Choice04_01" and not (marcas.f1 and marcas.f2 and marcas.f2a and marcas.f3) then
    local t = OP[paso.op]
    opciones = {textos = {t[1], t[2]}, rutas = {paso.rutas[1], paso.rutas[2]}}
  end
  elegida = 1
end

local function mostrar(texto, luego)
  callar()
  opciones, esperando = nil, false
  cartel = {texto = texto, luego = luego}
end

-- El último día depende de las respuestas, igual que en PC
local function empezar_final()
  local amigos = (marcas.f1 and 1 or 0) + ((marcas.f2 and marcas.f2a) and 1 or 0) + (marcas.f3 and 1 or 0)
  local nombre, cancion
  if marcas.giro then nombre = "EndBend3"
  elseif marcas.f5 then nombre, cancion = "End1", 4
  elseif marcas.f4 and amigos > 1 then nombre, cancion = "End2", 4
  elseif marcas.f4 then nombre, cancion = "End3", 1
  elseif amigos == 3 then nombre = "EndEleven"
  elseif amigos > 0 then nombre, cancion = "End4", 3
  else nombre, cancion = "End5", 3 end
  if cancion then tocar_musica(cancion) else parar_musica() end
  empezar(nombre)
end

local function empezar_dia(n)
  dia, pulsado = n, false
  parar_musica()
  callar()
  if n == 1 then
    for _, m in ipairs(ORDEN) do marcas[m] = false end
  end
  mostrar("DAY " .. n, function()
    if n == 1 then
      empezar("Talk1")
    elseif n == 3 then
      empezar("Talk3D0")
    elseif n == 5 then
      empezar_final()
    elseif n == 4 then
      if marcas.giro then
        empezar("Talk4DBend0")
      else
        tocar_musica(2)
        empezar("Talk4D1")
      end
    else
      tocar_musica(2)
      empezar("Talk2D1")
    end
  end)
end

local pantalla, menu, galeria, imagen_cg, aviso = "titulo", nil, 1, nil, ""
local ir_a_titulo -- se define más abajo
local volver = "titulo" -- desde dónde se abrió la lista de partidas

local CARPETA = "ux0:/data/5omeday"

local function leer(ruta)
  if not System.doesFileExist(ruta) then return nil end
  local f = System.openFile(ruta, FREAD)
  local datos = System.readFile(f, System.sizeFile(f))
  System.closeFile(f)
  return datos
end

local function escribir(ruta, datos)
  System.createDirectory(CARPETA)
  if System.doesFileExist(ruta) then System.deleteFile(ruta) end
  local f = System.openFile(ruta, FCREATE)
  System.writeFile(f, datos, string.len(datos))
  System.closeFile(f)
end

local function tiene(final)
  local datos = leer(CARPETA .. "/ends.txt") or ""
  return string.find(datos, "[" .. final .. "]", 1, true) ~= nil
end

local LOGROS = {
  {"End1", "5omeday"}, {"End2", "The Same Stars"}, {"End3", "Routine"},
  {"End4", "A Forgotten Star"}, {"End5", "Condemnation"}, {"End6", "Hasty"},
  {"End7", "Regret"}, {"End8", "Self-righteous"}, {"End9", "Alienation"},
  {"End10", "Grudge"}, {"End11", "A Falling Star's Goodbye"}, {"End12", "You're No Dragon"},
  {"End13", "Dawn's Falling Star"}, {"HiddenEnd1", "Coward"}, {"HiddenEnd2", "Mercy"},
}
local nota, nota_cuadros = "", 0
local iconos = {}

local function desbloquear(final)
  if not tiene(final) then
    for _, logro in ipairs(LOGROS) do
      if logro[1] == final then
        nota, nota_cuadros = "Achievement unlocked: " .. logro[2], 240
      end
    end
    local datos = leer(CARPETA .. "/ends.txt") or ""
    escribir(CARPETA .. "/ends.txt", datos .. "[" .. final .. "]")
  end
  if final == "End1" then
    local todos = true
    for n = 1, 13 do todos = todos and tiene("End" .. n) end
    if todos and not tiene("Star") then
      escribir(CARPETA .. "/ends.txt", leer(CARPETA .. "/ends.txt") .. "[Star]")
    end
  end
end

-- Como en PC: se ve mientras el último final conseguido sea el verdadero
local titulo_especial = nil
local function estrella()
  if titulo_especial == nil then
    titulo_especial = tiene("Star") and (leer(CARPETA .. "/last.txt") or "End1") == "End1"
  end
  return titulo_especial
end

local function reiniciar()
  ir_a_titulo()
end

local function avanzar()
  if i < #B[bloque] then
    i = i + 1
    decir()
    return
  end
  local paso = FLUJO[bloque]
  if paso.ir then
    if paso.musica then tocar_musica(paso.musica) end
    empezar(paso.ir)
  elseif paso.segun then
    empezar(marcas[paso.segun] and paso.si or paso.no)
  elseif paso.op then
    preguntar(paso)
  elseif paso.dia then
    empezar_dia(paso.dia)
  else
    parar_musica()
    if paso.final then
      desbloquear(paso.final)
      escribir(CARPETA .. "/last.txt", paso.final)
      titulo_especial = nil
    end
    mostrar(paso.fin, reiniciar)
  end
end

local function se_puede_pulsar()
  return not cartel and not opciones and not pulsado and not NEGRO[bloque]
    and bloque ~= "EndBend4" and (dia ~= 5 or PULSABLE5[bloque])
end

local function pulsar()
  local oculto = B[bloque][i].h
  pulsado = true
  parar_musica()
  if efecto then Sound.close(efecto) end
  efecto = Sound.open(PULSAR)
  Sound.play(efecto, false)
  if oculto == 1 then
    empezar("HiddenEnd1Text1")
  elseif oculto == 2 then
    empezar("HiddenEnd2Text1")
  elseif dia == 5 and marcas.giro then
    pulsado = false
    empezar("EndBend4")
  elseif dia == 5 then
    empezar("End10")
  elseif dia == 1 then
    empezar("End6")
  elseif dia == 2 then
    empezar("End7")
  elseif dia == 4 and marcas.giro then
    empezar("EndTwelve")
  elseif dia == 4 and marcas.f4 then
    empezar("End9")
  else
    empezar("End8")
  end
end

local titulo = Graphics.loadImage("app0:/titulo.png")
local titulo_estrellas = Graphics.loadImage("app0:/estrellas.png")
local tinta = Color.new(0, 0, 0)
local papel = Color.new(170, 165, 158)
local elegido_papel = Color.new(230, 150, 140)

local function ruta(n)
  local r = CARPETA .. "/save" .. n .. ".txt"
  -- la partida de la versión anterior pasa a ser el espacio 1
  if n == 1 and not System.doesFileExist(r) and System.doesFileExist(CARPETA .. "/save.txt") then
    return CARPETA .. "/save.txt"
  end
  return r
end

local function partida(n)
  local datos = leer(ruta(n))
  if not datos then return nil end
  local b, linea, d, p, o, bits, cancion =
    string.match(datos, "^(%w+) (%d+) (%d+) (%d) (%d) ?(%d*) ?(%d*)")
  if not b or not B[b] or not B[b][tonumber(linea)] then return nil end
  return b, tonumber(linea), tonumber(d), p == "1", o == "1", bits, tonumber(cancion)
end

local function guardar(n)
  local bits = ""
  for _, m in ipairs(ORDEN) do bits = bits .. (marcas[m] and "1" or "0") end
  escribir(CARPETA .. "/save" .. n .. ".txt",
    string.format("%s %d %d %d %d %s %d", bloque, i, dia, pulsado and 1 or 0, opciones and 1 or 0, bits, pista))
end

local function cargar(n)
  local b, linea, d, p, o, bits, cancion = partida(n)
  if not b then return false end
  parar_musica()
  for k, m in ipairs(ORDEN) do marcas[m] = string.sub(bits, k, k) == "1" end
  bloque, i, dia, pulsado = b, linea, d, p
  opciones, cartel, esperando = nil, nil, false
  if (not cancion or cancion == 0) and dia < 5 and not pulsado and not NEGRO[bloque] then
    cancion = (dia == 2 or dia == 4) and 2 or 1
  end
  if cancion and cancion > 0 then tocar_musica(cancion) end
  if o and FLUJO[bloque].op then
    cara = caras[B[bloque][i].c]
    preguntar(FLUJO[bloque])
  else
    decir()
  end
  pantalla = "juego"
  return true
end

local function abrir(nombre, opts, pregunta)
  menu = {textos = opts, sel = 1, pregunta = pregunta}
  pantalla = nombre
  aviso = ""
end

local function lista_espacios()
  local textos = {}
  for n = 1, 4 do
    local b, linea, d = partida(n)
    textos[n] = "Slot " .. n .. (b and ("  -  DAY " .. d .. ", line " .. linea) or "  -  Empty")
  end
  textos[5] = "Back"
  return textos
end

ir_a_titulo = function()
  callar()
  opciones, cartel = nil, nil
  tocar_musica(1)
  abrir("titulo", {"New game", "Continue", "Gallery", "Achievements", "Credits", "Exit"})
end

local function abrir_pausa()
  callar()
  abrir("pausa", {"Resume", "Save data", "Load data", "Go to title"})
end

-- Las 7 entradas de la galería y el final que abre cada una
local GALERIA = {
  {cuadros = {"titulo"}, libre = function() return true end},
  {cuadros = {"cg1"}, libre = function() return tiene("End1") end},
  {cuadros = {"cg2"}, libre = function() return tiene("End2") end},
  {cuadros = {"cg3", "cg4", "cg5"}, libre = function() return tiene("End11") end},
  {cuadros = {"cg6"}, libre = function() return tiene("End11") end},
  {cuadros = {"cg7"}, libre = function() return tiene("End13") end},
  {cuadros = {"estrellas"}, libre = function() return tiene("Star") end},
}
local imagenes = {titulo = Graphics.loadImage("app0:/titulo_g.png"),
  estrellas = Graphics.loadImage("app0:/estrellas_g.png")}
for n = 1, 7 do imagenes["cg" .. n] = Graphics.loadImage("app0:/cg" .. n .. ".png") end
local viendo, cuadro = nil, 1

local function celda(n)
  local col, fila = (n - 1) % 4, math.floor((n - 1) / 4)
  return 30 + col * 232, 110 + fila * 180
end

local function caja(n)
  -- posición de cada botón según la pantalla: x1, x2, y, alto
  if pantalla == "titulo" then return 50, 350, 300 + (n - 1) * 40, 34 end
  if pantalla == "confirmar_salir" or pantalla == "confirmar_titulo" then
    return 230 + (n - 1) * 270, 460 + (n - 1) * 270, 310, 64
  end
  if pantalla == "guardar" or pantalla == "cargar" then
    return 230, 730, 70 + (n - 1) * 80, 64
  end
  return 320, 640, 120 + (n - 1) * 80, 64
end

local function dibujar_menu()
  for n, texto in ipairs(menu.textos) do
    local x1, x2, y, alto = caja(n)
    if pantalla == "titulo" then
      Graphics.fillRect(x1, x2, y, y + alto, n == menu.sel and elegido_papel or papel)
      Graphics.debugPrint((x1 + x2) / 2 - #texto * 5, y + 7, texto, tinta)
    else
      Graphics.fillRect(x1, x2, y, y + alto, n == menu.sel and marcado or gris)
      Graphics.debugPrint(x1 + 25, y + alto / 2 - 10, texto, blanco)
    end
  end
end

local function dibujar_galeria()
  if viendo then
    Graphics.drawImage(0, 0, imagenes[GALERIA[viendo].cuadros[cuadro]])
  else
    for n, entrada in ipairs(GALERIA) do
      local x, y = celda(n)
      if n == galeria then Graphics.fillRect(x - 5, x + 205, y - 5, y + 118, marcado) end
      if entrada.libre() then
        Graphics.drawScaleImage(x, y, imagenes[entrada.cuadros[1]], 200 / 960, 113 / 544)
      else
        Graphics.fillRect(x, x + 200, y, y + 113, gris)
        Graphics.debugPrint(x + 65, y + 45, "Locked", blanco)
      end
    end
    Graphics.debugPrint(420, 40, "Gallery", blanco)
  end
  Graphics.fillRect(10, 110, 8, 48, oscuro)
  Graphics.debugPrint(30, 18, "BACK", blanco)
end

local POLVO = {}
for n = 1, 160 do
  POLVO[n] = {x = math.random(0, 960), y = math.random(0, 544),
    vx = (math.random() - 0.5) * 0.4, vy = math.random() * 0.25 + 0.05, r = math.random(1, 2)}
end
local polvo_dia = Color.new(255, 245, 215, 80)
local polvo_noche = Color.new(200, 215, 255, 110)
local polvo_rojo = Color.new(190, 10, 10, 210)
local polvo_negro = Color.new(15, 0, 0, 220)
local sombra_roja = Color.new(60, 0, 0, 90)

local function mover_polvo(cuantos, color, rapidez, tam)
  for n = 1, cuantos do
    local p = POLVO[n]
    p.x = (p.x + p.vx * rapidez) % 960
    p.y = (p.y - p.vy * rapidez) % 544
    local c = color or (n % 2 == 0 and polvo_rojo or polvo_negro)
    Graphics.fillCircle(p.x, p.y, p.r * tam, c)
  end
end

local function dibujar_juego()
  if cartel then
    Graphics.debugPrint(360, 250, cartel.texto, blanco)
    Graphics.debugPrint(380, 320, "X / touch", blanco)
  elseif CG_DE[bloque] and i >= CG_DE[bloque][1] then
    Graphics.drawImage(0, 0, imagenes[CG_DE[bloque][2]])
    Graphics.fillRect(40, 920, 420, 530, oscuro)
    Graphics.debugPrint(60, 440, B[bloque][i].t, blanco)
  elseif NEGRO[bloque] then
    Graphics.debugPrint(200, 230, B[bloque][i].t, blanco)
  else
    local l = B[bloque][i]
    -- noche en los días 3 y 4; el día 5 es de día
    local noche = dia == 3 or dia == 4
    if noche then
      Graphics.drawImage(0, 0, fondo_n)
      Graphics.drawImage(0, 0, cara, TINTE_NOCHE)
      Graphics.drawImage(0, 0, frente_n)
      Graphics.drawImage(0, 0, pulsado and boton1_n or boton0_n)
    else
      Graphics.drawImage(0, 0, fondo)
      Graphics.drawImage(0, 0, cara)
      Graphics.drawImage(0, 0, frente)
      Graphics.drawImage(0, 0, pulsado and boton1 or boton0)
    end
    if bloque == "EndBend4" then
      Graphics.fillRect(0, 960, 0, 544, sombra_roja)
      mover_polvo(160, nil, 6, 3)
    else
      mover_polvo(30, polvo_dia, 1, 1)
    end
    if opciones then
      for n, texto in ipairs(opciones.textos) do
        local y = 100 + (n - 1) * 95
        Graphics.fillRect(180, 780, y, y + 75, n == elegida and marcado or gris)
        Graphics.debugPrint(205, y + 27, texto, blanco)
      end
    elseif not esperando then
      local x = l.v and 590 or 55
      Graphics.fillRect(x, x + 320, 75, 235, oscuro)
      Graphics.debugPrint(x + 15, 90, l.t, blanco)
    end
  end
  if not cartel then
    Graphics.fillRect(10, 110, 8, 48, oscuro)
    Graphics.debugPrint(30, 18, "MENU", blanco)
  end
end

local METEOROS = {{x = 900, y = 40, v = 9}, {x = 700, y = -120, v = 7}, {x = 1150, y = 150, v = 11}}
local estela = {}
for k = 1, 8 do estela[k] = Color.new(210, 230, 255, 255 - (k - 1) * 30) end

local function fugaces()
  for _, m in ipairs(METEOROS) do
    m.x, m.y = m.x - m.v, m.y + m.v * 0.5
    if m.x < -150 or m.y > 500 then
      m.x, m.y = math.random(500, 1300), math.random(-200, 120)
    end
    for k = 8, 1, -1 do
      for p = 0, 3 do
        local d = (k - 1) * 14 + p * 3.5
        Graphics.fillCircle(m.x + d, m.y - d * 0.5, k < 3 and 2 or 1, estela[k])
      end
    end
  end
end

local CREDITOS = {
  "5omeday - Original game",
  "Planning, scenario and programming: Indigo Ingots",
  "Art: polaritia",
  "Music and sound: Kazura's MUSIC",
  "Voice of Mari: Nako Natsuki",
  "Publisher: Waku Waku Games",
  "",
  "PS Vita fan port (unofficial)",
  "Port by: TheDarknessZs",
  "Lua Player Plus Vita by Rinnegatamante",
  "",
  "Please support the original game on Steam.",
}

local function dibujar()
  Graphics.initBlend()
  Screen.clear()
  if pantalla == "juego" then
    dibujar_juego()
  elseif pantalla == "galeria" then
    dibujar_galeria()
  elseif pantalla == "creditos" then
    for n, linea in ipairs(CREDITOS) do
      Graphics.debugPrint(180, 70 + n * 30, linea, blanco)
    end
    Graphics.fillRect(10, 110, 8, 48, oscuro)
    Graphics.debugPrint(30, 18, "BACK", blanco)
  elseif pantalla == "logros" then
    local total = 0
    for n, logro in ipairs(LOGROS) do
      local x = n <= 8 and 40 or 500
      local y = 90 + ((n - 1) % 8) * 52
      local libre = tiene(logro[1])
      if libre then total = total + 1 end
      if iconos[n] == nil then
        local ruta = "app0:/logro" .. n .. ".png"
        iconos[n] = System.doesFileExist(ruta) and Graphics.loadImage(ruta) or false
      end
      Graphics.fillRect(x, x + 420, y, y + 44, libre and marcado or gris)
      if libre and iconos[n] then Graphics.drawImage(x + 2, y + 2, iconos[n]) end
      Graphics.debugPrint(x + 52, y + 12, libre and logro[2] or "???", blanco)
    end
    Graphics.debugPrint(360, 40, "Achievements " .. total .. "/" .. #LOGROS, blanco)
    Graphics.fillRect(10, 110, 8, 48, oscuro)
    Graphics.debugPrint(30, 18, "BACK", blanco)
  else
    local desde_titulo = pantalla == "titulo" or pantalla == "confirmar_salir"
      or (pantalla == "cargar" and volver == "titulo")
    if desde_titulo then
      Graphics.drawImage(0, 0, estrella() and titulo_estrellas or titulo)
      if estrella() then fugaces() end
    else
      dibujar_juego()
      Graphics.fillRect(0, 960, 0, 544, oscuro)
    end
    if menu.pregunta then
      Graphics.fillRect(140, 820, 170, 400, gris)
      Graphics.debugPrint(170, 210, menu.pregunta, blanco)
    end
    dibujar_menu()
    Graphics.debugPrint(330, 500, aviso, blanco)
  end
  if nota_cuadros > 0 then
    nota_cuadros = nota_cuadros - 1
    Graphics.fillRect(260, 700, 10, 60, gris)
    Graphics.debugPrint(285, 25, nota, blanco)
  end
  Graphics.termBlend()
  Screen.flip()
  Screen.waitVblankStart()
end

ir_a_titulo()
local antes = Controls.read()
local tocaba = Controls.readTouch() ~= nil
local salir = false
while not salir do
  dibujar()
  local ahora = Controls.read()
  local tx, ty = Controls.readTouch()
  local function nuevo(b)
    return Controls.check(ahora, b) and not Controls.check(antes, b)
  end
  local toque = tx ~= nil and not tocaba
  local esquina = toque and tx <= 130 and ty <= 65

  if pantalla == "juego" then
    if not cartel and (esquina or nuevo(SCE_CTRL_START)) then
      abrir_pausa()
    elseif cartel then
      if nuevo(SCE_CTRL_CROSS) or toque then cartel.luego() end
    elseif opciones then
      local total = #opciones.textos
      if nuevo(SCE_CTRL_UP) then elegida = (elegida - 2) % total + 1 end
      if nuevo(SCE_CTRL_DOWN) then elegida = elegida % total + 1 end
      local confirmar = nuevo(SCE_CTRL_CROSS)
      if toque and tx >= 180 and tx <= 780 then
        for n = 1, total do
          local y = 100 + (n - 1) * 95
          if ty >= y and ty <= y + 75 then elegida, confirmar = n, true end
        end
      end
      if confirmar then
        if opciones.rutas[elegida] == "ESPERA" then
          opciones, esperando = nil, true
          callar()
        else
          empezar(opciones.rutas[elegida])
        end
      end
    else
      local en_boton = toque and tx >= 410 and tx <= 550 and ty >= 440 and ty <= 530
      if se_puede_pulsar() and (en_boton or nuevo(SCE_CTRL_TRIANGLE)) then
        pulsar()
      elseif not esperando and (nuevo(SCE_CTRL_CROSS) or (toque and not en_boton)) then
        avanzar()
      end
    end
  elseif pantalla == "creditos" or pantalla == "logros" then
    if nuevo(SCE_CTRL_CIRCLE) or esquina then
      abrir("titulo", {"New game", "Continue", "Gallery", "Achievements", "Credits", "Exit"})
    end
  elseif pantalla == "galeria" then
    local atras = nuevo(SCE_CTRL_CIRCLE) or esquina
    if viendo then
      if atras then
        viendo = nil
      elseif nuevo(SCE_CTRL_CROSS) or toque then
        cuadro = cuadro + 1
        if cuadro > #GALERIA[viendo].cuadros then viendo = nil end
      end
    elseif atras then
      abrir("titulo", {"New game", "Continue", "Gallery", "Achievements", "Credits", "Exit"})
    else
      if nuevo(SCE_CTRL_RIGHT) then galeria = galeria % 7 + 1 end
      if nuevo(SCE_CTRL_LEFT) then galeria = (galeria - 2) % 7 + 1 end
      local abrir_n = nuevo(SCE_CTRL_CROSS) and galeria or nil
      if toque then
        for n = 1, 7 do
          local x, y = celda(n)
          if tx >= x and tx <= x + 200 and ty >= y and ty <= y + 113 then galeria, abrir_n = n, n end
        end
      end
      if abrir_n and GALERIA[abrir_n].libre() then viendo, cuadro = abrir_n, 1 end
    end
  else
    local total = #menu.textos
    if nuevo(SCE_CTRL_UP) or nuevo(SCE_CTRL_LEFT) then menu.sel = (menu.sel - 2) % total + 1 end
    if nuevo(SCE_CTRL_DOWN) or nuevo(SCE_CTRL_RIGHT) then menu.sel = menu.sel % total + 1 end
    local elegido = nuevo(SCE_CTRL_CROSS) and menu.sel or nil
    if toque then
      for n = 1, total do
        local x1, x2, y, alto = caja(n)
        if tx >= x1 and tx <= x2 and ty >= y and ty <= y + alto then elegido = n end
      end
    end
    local atras = nuevo(SCE_CTRL_CIRCLE)

    if pantalla == "titulo" then
      if elegido == 1 then
        pantalla = "juego"
        empezar_dia(1)
      elseif elegido == 2 then
        volver = "titulo"
        abrir("cargar", lista_espacios())
      elseif elegido == 3 then
        pantalla, galeria, viendo = "galeria", 1, nil
      elseif elegido == 4 then
        pantalla = "logros"
      elseif elegido == 5 then
        pantalla = "creditos"
      elseif elegido == 6 then
        abrir("confirmar_salir", {"Yes", "No"}, "Are you sure you want to end the game?")
      end
    elseif pantalla == "pausa" then
      if atras or elegido == 1 then
        pantalla = "juego"
      elseif elegido == 2 then
        abrir("guardar", lista_espacios())
      elseif elegido == 3 then
        volver = "pausa"
        abrir("cargar", lista_espacios())
      elseif elegido == 4 then
        abrir("confirmar_titulo", {"Yes", "No"}, "Are you sure you want to return to the title screen?")
      end
    elseif pantalla == "guardar" then
      if elegido == 5 or atras then
        abrir_pausa()
      elseif elegido then
        guardar(elegido)
        abrir("guardar", lista_espacios())
        menu.sel = elegido
        aviso = "Game saved."
      end
    elseif pantalla == "cargar" then
      if elegido == 5 or atras then
        if volver == "pausa" then
          abrir_pausa()
        else
          abrir("titulo", {"New game", "Continue", "Gallery", "Achievements", "Credits", "Exit"})
        end
      elseif elegido then
        if not cargar(elegido) then aviso = "No save data." end
      end
    elseif pantalla == "confirmar_salir" then
      if elegido == 1 then
        salir = true
      elseif elegido == 2 or atras then
        abrir("titulo", {"New game", "Continue", "Gallery", "Achievements", "Credits", "Exit"})
      end
    else
      if elegido == 1 then
        ir_a_titulo()
      elseif elegido == 2 or atras then
        abrir_pausa()
      end
    end
  end

  antes = ahora
  tocaba = tx ~= nil
end

callar()
parar_musica()
if efecto then Sound.close(efecto) end
System.wait(300000) -- dar tiempo a que el audio termine antes de salir
System.exit()
'''


def dato(sufijo):
    ruta = next((EXTRAIDO / "Datos").glob("*" + sufijo))
    return json.loads(ruta.read_text(encoding="utf-8"))


NOMBRES_LOGROS = ["5omeday", "The Same Stars", "Routine", "A Forgotten Star", "Condemnation", "Hasty",
                  "Regret", "Self-righteous", "Alienation", "Grudge", "A Falling Star's Goodbye",
                  "You're No Dragon", "Dawn's Falling Star", "Coward", "Mercy"]


def iconos_logros(archivos):
    """Toma los iconos oficiales de tu página de logros de Steam guardada con Ctrl+S."""
    hallados = {}
    for pagina in sorted(ARTE.glob("*.htm*")):
        texto = pagina.read_text(encoding="utf-8", errors="replace")
        if "3030980" not in texto:
            continue
        for etiqueta in re.findall(r"<img\b[^>]*>", texto):
            datos = {k: html.unescape(v) for k, v in re.findall(r'(\w+)="([^"]*)"', etiqueta)}
            nombre, src = datos.get("alt", "").replace("\u2019", "'").strip(), datos.get("src", "")
            if nombre in NOMBRES_LOGROS and src:
                origen = src if src.startswith("http") else pagina.parent / urllib.parse.unquote(src)
                hallados[NOMBRES_LOGROS.index(nombre) + 1] = origen
    for n in range(1, 16):
        propio = ARTE / "logros" / f"{n}.png"
        origen = propio if propio.is_file() else hallados.get(n)
        if not origen:
            continue
        try:
            if isinstance(origen, str):
                with urllib.request.urlopen(origen, timeout=30) as respuesta:
                    origen = io.BytesIO(respuesta.read())
            salida = io.BytesIO()
            Image.open(origen).convert("RGB").resize((40, 40)).save(salida, "PNG")
            archivos[f"logro{n}.png"] = salida.getvalue()
        except OSError:
            print("Aviso: no pude leer el icono", n)
    total = sum(f"logro{n}.png" in archivos for n in range(1, 16))
    print(f"Iconos de logros: {total}/15")
    for n in range(1, 16):
        if f"logro{n}.png" not in archivos:
            print("  Falta el", n, "-", NOMBRES_LOGROS[n - 1])


def main():
    eboot = DESCARGAS / "eboot_safe.bin"
    if not eboot.is_file():
        raise SystemExit("No encuentro eboot_safe.bin en Descargas.")

    escena = dato("level2_387.json")
    archivos = {"eboot.bin": eboot.read_bytes(), "sce_sys/param.sfo": param_sfo()}

    def capa(ident):
        im = Image.open(buscar("Sprite", S0, ident)).convert("RGBA")
        return im.resize((960, 544))

    def boton(ident):
        im = Image.open(buscar("Sprite", S0, ident)).convert("RGBA")
        im = im.crop(im.getbbox())
        im = im.resize((88, round(im.height * 88 / im.width)))
        lienzo = Image.new("RGBA", (960, 544))
        lienzo.paste(im, (480 - 44, 484 - im.height // 2))
        return lienzo

    archivos["fondo.png"] = png(capa(342))
    archivos["frente.png"] = png(capa(341))
    archivos["boton0.png"] = png(boton(337))
    archivos["boton1.png"] = png(boton(327))

    def oscurecer(im, factor):
        return ImageEnhance.Brightness(im).enhance(factor)

    def con_logo(im):
        logo = sorted((EXTRAIDO / "Sprite").glob("logo_en__*.png"))
        if logo:
            letras = Image.open(logo[0]).convert("RGBA")
            letras = letras.crop(letras.getbbox())
            letras.thumbnail((240, 130))
            im.alpha_composite(letras, (80, 290 - letras.height))
        return im

    def crudo(im):
        salida = io.BytesIO()
        im.save(salida, "PNG")
        return salida.getvalue()

    # Título normal: la celda a oscuras con la silueta de Mira
    celda = oscurecer(capa(342), 0.22)
    mira = Image.open(buscar("Sprite", *FACES[0])).convert("RGBA")
    mira = mira.resize((round(mira.width * ALTO_MIRA / mira.height), ALTO_MIRA))
    sombra = Image.new("RGBA", (960, 544))
    negro = Image.new("RGBA", mira.size, (0, 0, 0, 255))
    negro.putalpha(mira.getchannel("A").point(lambda v: v * 55 // 100))
    sombra.paste(negro, ((960 - mira.width) // 2, ARRIBA_MIRA))
    celda.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(3)))
    delante = capa(341)
    delante.alpha_composite(boton(337))
    celda.alpha_composite(oscurecer(delante, 0.22))
    archivos["titulo.png"] = crudo(con_logo(celda.copy()))
    archivos["estrellas.png"] = crudo(con_logo(capa(347)))

    # Galería: las mismas imágenes que usa el juego de PC
    s1 = "sharedassets1.assets"
    cuadros = [(S0, 330), (s1, 22), (S0, 339), (S0, 329), (S0, 333), (S0, 328), (S0, 332)]
    for n, (archivo, ident) in enumerate(cuadros, 1):
        im = Image.open(buscar("Sprite", archivo, ident)).convert("RGBA").resize((960, 544))
        archivos[f"cg{n}.png"] = crudo(im)

    s2 = "sharedassets2.assets"

    def de_noche(ident):
        return Image.open(buscar("Sprite", s2, ident)).convert("RGBA")

    archivos["fondo_n.png"] = png(de_noche(209).resize((960, 544)))
    archivos["frente_n.png"] = png(de_noche(207).resize((960, 544)))
    for n, ident in ((0, 201), (1, 200)):
        im = de_noche(ident)
        im = im.crop(im.getbbox())
        im = im.resize((88, round(im.height * 88 / im.width)))
        lienzo = Image.new("RGBA", (960, 544))
        lienzo.paste(im, (480 - 44, 484 - im.height // 2))
        archivos[f"boton{n}_n.png"] = png(lienzo)

    def audio(nombre, file_id, path_id):
        origen = buscar("Audio", ARCHIVOS[file_id], path_id)
        archivos[nombre + origen.suffix] = origen.read_bytes()
        return "app0:/" + nombre + origen.suffix

    def bloque(clave, ancho=30):
        filas = []
        for i, l in enumerate(escena[clave]):
            cara = l["FaceNum"] if 0 <= l["FaceNum"] < len(FACES) else 0
            nombre_cara = f"cara{cara}.png"
            if nombre_cara not in archivos:
                im = Image.open(buscar("Sprite", *FACES[cara])).convert("RGBA")
                im = im.resize((round(im.width * ALTO_MIRA / im.height), ALTO_MIRA))
                lienzo = Image.new("RGBA", (960, 544))
                lienzo.paste(im, ((960 - im.width) // 2, ARRIBA_MIRA))
                archivos[nombre_cara] = png(lienzo)
            voz, ref = "nil", l["Voice"]
            if ref["m_PathID"]:
                voz = lua(audio(f"voz_{clave}_{i}", ref["m_FileID"], ref["m_PathID"]))
            texto = re.sub(r"</?(color|size|b|i)[^>]*>", "", l["speakEN"])
            texto = textwrap.fill(" ".join(texto.split()), ancho)
            filas.append(f'{{t={lua(texto)}, c={lua("app0:/" + nombre_cara)}, v={voz}, h={l["HiddenEndNum"]}}},')
        return f"B.{clave} = {{\n" + "\n".join(filas) + "\n}\n"

    datos = "local B = {}\n"
    negros = ("Talk1", "End12", "End13", "End22", "End31", "End4", "End5", "End101", "EndEleven",
              "EndEleven3", "EndEleven4", "EndEleven5", "EndEleven6", "EndEleven7", "EndBend2", "End91", "EndTwelve", "Talk3D0", "Talk3DBend1", "End8", "End61", "End71", "HiddenEnd1Text2", "HiddenEnd2Text2")
    for clave in negros:
        datos += bloque(clave, 56)
    for clave in ("Talk2", "Talk3", "Talk4", "Talk5", "Talk6", "Talk2D1", "Talk2D2", "Talk2D3",
                  "Talk2DEx1", "Talk2DEx2", "Talk2DEx3", "Talk2DEx4", "Talk2DEx5", "Talk2DEx6",
                  "Talk3D1", "Talk3D2", "Talk3D3", "Talk3DEx1", "Talk3DEx2",
                  "Talk4D1", "Talk4D2", "Talk4D3", "Talk4D4", "Talk4D41", "Talk4D42", "Talk4DBend0", "End9",
                  "End1", "End11", "End2", "End21", "End3", "End10", "EndBend3", "EndBend4",
                  "End6", "End7", "HiddenEnd1Text1", "HiddenEnd2Text1"):
        datos += bloque(clave)
    datos += "local NEGRO = {" + ", ".join(f"{c}=true" for c in negros) + "}\n"

    datos += "local OP = {}\n"
    for clave in ("Choice01_01", "Choice01_02", "Choice02_01", "Choice02_Ex01", "Choice02_Ex02",
                  "Choice03_01", "Choice03_Ex01",
                  "Choice04_00", "Choice04_01",
                  "ChoiceEnd01", "ChoiceEnd02", "ChoiceEndBend01_01"):
        eleccion = dato(f'sharedassets2.assets_{escena[clave]["m_PathID"]}.json')
        textos = [lua(eleccion[f"Choice{i}"]["En"]) for i in range(1, eleccion["ChoiceCount"] + 1)]
        datos += f"OP.{clave} = {{{', '.join(textos)}}}\n"

    datos += f'local MUSICA = {{{lua(audio("musica1", 5, 14))}, {lua(audio("musica2", 5, 15))}}}\n'
    for n, clip in ((3, 2), (4, 3), (5, 5)):
        ref = escena["BGM_Clips"][clip]
        archivo = ARCHIVOS.get(ref["m_FileID"]) or {2: S0, 4: "sharedassets1.assets"}[ref["m_FileID"]]
        origen = buscar("Audio", archivo, ref["m_PathID"])
        archivos[f"musica{n}{origen.suffix}"] = origen.read_bytes()
        datos += f'MUSICA[{n}] = "app0:/musica{n}{origen.suffix}"\n'
    datos += f'local PULSAR = {lua(audio("pulsar", 2, 277))}\n'

    archivos["index.lua"] = (datos + JUEGO_LUA).encode("utf-8")

    for nombre in ("titulo.png", "estrellas.png"):
        archivos[nombre[:-4] + "_g.png"] = archivos[nombre]  # galería sin firma
        archivos[nombre] = firmar(archivos[nombre])
    # Icono y banner hechos con el arte del juego, si no pones los tuyos
    mira = Image.open(buscar("Sprite", *FACES[0])).convert("RGBA")
    lado = round(mira.height * 0.23)
    x, y = (mira.width - lado) // 2, round(mira.height * 0.01)
    icono = Image.new("RGBA", (lado, lado), (25, 35, 70, 255))
    icono.alpha_composite(mira.crop((x, y, x + lado, y + lado)))
    banner = Image.open(io.BytesIO(firmar(archivos["titulo.png"], "Game by Indigo Ingots", True)))
    inicio = Image.new("RGBA", (280, 158), (25, 35, 70, 255))
    logo = sorted((EXTRAIDO / "Sprite").glob("logo_en__*.png"))
    if logo:
        letras = Image.open(logo[0]).convert("RGBA")
        letras = letras.crop(letras.getbbox())
        letras.thumbnail((250, 130))
        inicio.alpha_composite(letras, ((280 - letras.width) // 2, (158 - letras.height) // 2))
    iconos_logros(archivos)
    imagenes_vita(archivos, {"icon0.png": icono, "bg.png": banner, "startup.png": inicio})
    with zipfile.ZipFile(SALIDA, "w", zipfile.ZIP_DEFLATED) as z:
        for n, contenido in archivos.items():
            z.writestr(n, contenido)
    print("Created:", SALIDA)


if __name__ == "__main__":
    main()
