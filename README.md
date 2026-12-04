<div align="center">

# Mando Moderno / Modern Gamepad

Mod de mando para Crysis (2007)<br>
Controller mod for Crysis (2007)

[Español](#espanol) | [English](#english)

</div>

<a id="espanol"></a>

## Español

Cambia los botones del mando de Crysis (PC, versión 1.2.1) a la distribución de un shooter actual:
LT apuntar, RT disparar, B agacharse y L3 correr (en PlayStation: L2, R2, Círculo y L3). Correr,
apuntar y agacharse funcionan tocando el botón una sola vez. El menú del mando y las ayudas del juego
muestran los botones nuevos.

La versión PlayStation solo sirve para que el menú del mando y las ayudas en pantalla muestren los
botones de PlayStation. No añade compatibilidad con mandos de PlayStation: para conectar el mando,
mira [Mando de PlayStation](#mando-de-playstation).

| Xbox | PlayStation |
|---|---|
| ![Distribución con mando de Xbox](docs/menu_xbox_es.png) | ![Distribución con mando de PlayStation](docs/menu_playstation_es.png) |

### Compatibilidad

- Probado en la versión de GOG (1.2.1), en 32 y 64 bits.
- La versión PlayStation fue probada con un mando de PS4 (DualShock 4).
- No probado con las versiones de Steam, EA App o disco, ni con versiones anteriores a la 1.2.1.
- No sirve para Crysis Warhead ni para Crysis Remastered.
- No me he pasado el juego entero con esta versión, así que puede haber errores. Si encuentras
  alguno, avísame en [Issues](https://github.com/iReported504/crysis-modern-gamepad/issues).

### Descargas

Cuatro zips en [Releases](https://github.com/iReported504/crysis-modern-gamepad/releases/latest), según el mando y el idioma del juego:

| Zip | Mando | Juego en |
|---|---|---|
| `MandoModerno_v1.5_Xbox_ES.zip` | Xbox | español |
| `MandoModerno_v1.5_PlayStation_ES.zip` | PlayStation | español |
| `ModernGamepad_v1.5_Xbox_EN.zip` | Xbox | inglés |
| `ModernGamepad_v1.5_PlayStation_EN.zip` | PlayStation | inglés |

### Mando de PlayStation

Crysis solo reconoce mandos tipo Xbox. Conecta el mando con un programa que lo haga pasar por uno de
Xbox: DS4Windows (mandos de PS4 y PS5), DSX / DualSenseX (mandos de PS5) o Steam Input. Usa solo uno a la
vez.

Con un mando de PS5 (DualSense) debería funcionar igual, pero no está probado.

### Instalación

Con el juego cerrado, copia todo el contenido del zip en la carpeta de Crysis (la que tiene `Bin32`,
`Bin64` y `Game`).

### Opciones

Las opciones están en `MandoModerno.ini`, en la carpeta de Crysis. Ábrelo con el Bloc de notas,
cambia el número y guarda. Los cambios se aplican la próxima vez que abras el juego.

| Opción | Con `1` (por defecto) | Con `0` |
|---|---|---|
| `CorrerConUnToque` | Un toque en L3 para correr, y te mantienes corriendo | Hay que mantener L3 presionado para correr, igual que en el juego original |
| `ApuntarConUnToque` | Un toque en LT (L2) para apuntar, y vuelves a presionarlo para dejar de apuntar | Hay que mantener LT (L2) presionado para apuntar; cuando lo sueltas, dejas de apuntar |
| `AgacharseConUnToque` | Un toque en B (Círculo) para agacharte, y otro para levantarte | Debes mantener presionado B (Círculo) para mantenerte agachado; cuando lo sueltas, te levantas |

Ajustes de correr con un toque (no hace falta cambiarlos):

| Ajuste | Por defecto | Qué hace |
|---|---|---|
| `MantenerMs` | `400` | Si mantienes L3 más de este tiempo (en milisegundos), al soltarlo dejas de correr. `0` = nunca. |
| `UmbralAvance` | `25` | Cuánto hay que empujar el stick izquierdo hacia delante para seguir corriendo, de `0` a `100`. |
| `SoltarMs` | `250` | Cuánto espera (en milisegundos) antes de pararte cuando dejas de ir hacia delante. |

### Desinstalación

Con el juego cerrado, ejecuta `Desinstalador_Mod_Mando_Moderno.bat`. Borra solo los archivos del mod
y deja el juego como estaba.

### Compilar

Requiere Python 3.9 o superior y Visual Studio 2022 con las herramientas de C++.

```bat
filter\build.bat
python tools\build.py "C:\ruta\de\Crysis" Mod
python tools\prepare_release.py
```

### Aviso legal

Este es un mod gratuito, no oficial y sin fines de lucro, sin afiliación, patrocinio ni respaldo de Crytek GmbH ni de Electronic Arts Inc. *Crysis*, sus activos y marcas relacionadas son propiedad exclusiva de Crytek GmbH y Electronic Arts Inc.

Este proyecto no distribuye el juego y requiere una copia legítima de *Crysis* (2007) para funcionar. El código fuente original de este repositorio se publica bajo la licencia MIT ([`LICENSE`](LICENSE)); cualquier recurso o elemento perteneciente al juego sigue siendo propiedad de sus respectivos titulares.

Este software se ofrece «tal cual», sin garantías de ningún tipo y bajo tu propia responsabilidad. PlayStation es una marca registrada de Sony Interactive Entertainment Inc., y Xbox es una marca registrada de Microsoft Corporation. Si eres titular de derechos y deseas solicitar la retirada de algún contenido, abre un issue o contáctame para atenderlo de inmediato.

<a id="english"></a>

## English

Gives Crysis (PC, version 1.2.1) the controller layout of a modern shooter: LT to aim, RT to shoot,
B to crouch and L3 to sprint (on PlayStation: L2, R2, Circle and L3). Sprinting, aiming and crouching
only take a single tap of the button. The gamepad menu and the in-game hints show the new buttons.

The PlayStation version only makes the gamepad menu and the on-screen hints show PlayStation
buttons. It doesn't add PlayStation controller support: to connect the controller, see
[PlayStation controller](#playstation-controller).

| Xbox | PlayStation |
|---|---|
| ![Layout with an Xbox controller](docs/menu_xbox_en.png) | ![Layout with a PlayStation controller](docs/menu_playstation_en.png) |

### Compatibility

- Tested on the GOG version (1.2.1), on 32-bit and 64-bit.
- The PlayStation version was tested with a PS4 controller (DualShock 4).
- Not tested with the Steam, EA App or disc versions, or with versions older than 1.2.1.
- It doesn't work with Crysis Warhead or Crysis Remastered.
- I haven't played through the whole game with this version, so you may run into bugs. If you find
  one, please report it in [Issues](https://github.com/iReported504/crysis-modern-gamepad/issues).

### Downloads

There are four zips in [Releases](https://github.com/iReported504/crysis-modern-gamepad/releases/latest), one for each controller and game language:

| Zip | Controller | Game language |
|---|---|---|
| `ModernGamepad_v1.5_Xbox_EN.zip` | Xbox | English |
| `ModernGamepad_v1.5_PlayStation_EN.zip` | PlayStation | English |
| `MandoModerno_v1.5_Xbox_ES.zip` | Xbox | Spanish |
| `MandoModerno_v1.5_PlayStation_ES.zip` | PlayStation | Spanish |

### PlayStation controller

Crysis only supports Xbox-style controllers. Connect the controller through a program that makes it
show up as an Xbox controller: DS4Windows (PS4 and PS5 controllers), DSX / DualSenseX (PS5 controllers) or
Steam Input. Use only one of them at a time.

A PS5 controller (DualSense) should work the same way, but it hasn't been tested.

### Install

With the game closed, copy everything in the zip into your Crysis folder (the one with `Bin32`,
`Bin64` and `Game`).

### Options

The options are in `MandoModerno.ini`, in your Crysis folder. Open it with Notepad, change the
number and save. Changes take effect the next time you start the game.

| Option | With `1` (default) | With `0` |
|---|---|---|
| `SprintWithOneTap` | Tap L3 to sprint, and you keep sprinting | You have to hold L3 to sprint, like in the original game |
| `AimWithOneTap` | Tap LT (L2) to aim, and press it again to stop aiming | You have to hold LT (L2) to aim; you stop aiming when you let go |
| `CrouchWithOneTap` | Tap B (Circle) to crouch, and tap it again to stand up | You have to hold B (Circle) to stay crouched; you stand up when you let go |

One-tap sprint settings (no need to change these):

| Setting | Default | What it does |
|---|---|---|
| `HoldMs` | `400` | If you hold L3 longer than this (in milliseconds), releasing it stops the sprint. `0` = never. |
| `ForwardThreshold` | `25` | How far you need to push the left stick forward to keep sprinting, from `0` to `100`. |
| `ReleaseMs` | `250` | How long it waits (in milliseconds) before stopping you when you stop moving forward. |

### Uninstall

With the game closed, run `Uninstall_Modern_Gamepad_Mod.bat`. It removes only the mod's files and
leaves the game as it was.

### Building

Requires Python 3.9 or newer and Visual Studio 2022 with the C++ tools.

```bat
filter\build.bat
python tools\build.py "C:\path\to\Crysis" Mod
python tools\prepare_release.py
```

### Legal

This is a free, unofficial, non-commercial mod and is not affiliated with, sponsored by, or endorsed by Crytek GmbH or Electronic Arts Inc. *Crysis* and all related assets and trademarks are the exclusive property of Crytek GmbH and Electronic Arts Inc.

This project does not distribute the game and requires a legitimate copy of *Crysis* (2007) to work. Original source code in this repository is licensed under the MIT License ([`LICENSE`](LICENSE)); any game-related resources or assets remain the property of their respective copyright holders.

This software is provided "as is", without warranty of any kind, at your own risk. PlayStation is a registered trademark of Sony Interactive Entertainment Inc., and Xbox is a registered trademark of Microsoft Corporation. If you are a rights holder and wish to request the removal of any content, please open an issue or contact me and it will be addressed promptly.
