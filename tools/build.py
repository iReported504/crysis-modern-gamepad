# -*- coding: utf-8 -*-
"""
Builds the controller mod for Crysis 1.2.1 ("Mando Moderno" in Spanish, "Modern Gamepad" in English)
in four variants: Xbox or PlayStation controller, each one for the Spanish or the English game.

Usage:  python -I build.py "<Crysis folder>" "<output folder>"

Reads the original game files (without changing them) and writes to <output>/<Controller>_<LANG>
(Xbox_ES, Xbox_EN, PlayStation_ES, PlayStation_EN) what the player copies into the Crysis folder:
  Game/ZZ_MandoModerno.pak                 button layout, gamepad screen and game settings
  Game/Localized/Spanish2.pak|English2.pak hints and tutorials showing each controller's buttons
  Bin32|Bin64/xinput1_3.dll                controller filter: one-tap sprint (filter/build.bat)
  MandoModerno.ini, uninstaller and readme in the right language (from package/es and package/en)

The PlayStation variants also swap the controller picture in the menu (package/playstation/*.dds,
made with tools/ps_controller_image.py) and redraw the lines that link it to the labels (ps_menu.py).
"""
import os
import re
import shutil
import sys
import zipfile
import xml.etree.ElementTree as ET

# python -I leaves the script's folder off sys.path, and the helper modules live next to this file.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ps_menu  # noqa: E402
from swf_shape import compress_swf, decompress_swf, first_tag_offset, read_tags  # noqa: E402

GAME = sys.argv[1]
OUT = sys.argv[2]
G = os.path.join(GAME, 'Game')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILTER_DIR = os.path.join(ROOT, 'filter')
PACKAGE_DIR = os.path.join(ROOT, 'package')
CONTROLLERS = ('Xbox', 'PlayStation')

# What depends on the game's language
LANGUAGES = {
    # hint texts: which .pak they come from and which column the game reads
    #   (Spanish: the translation, column 19; English: the original text, column 4)
    'ES': {'text_pak': 'Localized/spanish.pak', 'column': 19, 'localized_pak': 'Spanish2.pak',
           'readme': ('LEEME_%s.txt', 'MandoModerno_LEEME.txt'),
           'uninstaller': 'Desinstalador_Mod_Mando_Moderno.bat'},
    'EN': {'text_pak': 'Localized/English.pak', 'column': 4, 'localized_pak': 'English2.pak',
           'readme': ('README_%s.txt', 'ModernGamepad_README.txt'),
           'uninstaller': 'Uninstall_Modern_Gamepad_Mod.bat'},
}

# File that marks the mod's .pak files (the uninstaller looks for this name).
PAK_MARKER = 'MandoModerno.txt'
PAK_MARKER_TEXT = b'Mando Moderno / Modern Gamepad mod for Crysis. This file marks the .pak as part of the mod.\r\n'

# Bump this number whenever the button layout changes: the game throws away the controls saved
# in the profile (Documents\My Games\Crysis\Profiles) when their version doesn't match.
# 20 = original, 21 = mod v1.0, 22 = v1.1 (one-press LT, B no longer opens voice chat)
# v1.2 and v1.3 didn't change any buttons. 23 = v1.4 (LT back on "xi_zoom", see REMAP).
# v1.5 (PlayStation version) uses the same buttons, so it stays at 23.
PROFILE_VERSION = '23'


def read_pak(pak, name):
    with zipfile.ZipFile(os.path.join(G, pak)) as z:
        return z.read(name)


# --------------------------------------------------------------------------
# 1. Button layout (Libs/Config/defaultProfile.xml). The same for both controllers: a
#    PlayStation controller reaches the game as an Xbox one (through DS4Windows or Steam).
# --------------------------------------------------------------------------
# (actionmap, action): (gamepad keys to remove, gamepad keys to add)
REMAP = {
    # LT goes on "xi_zoom", the original game's gamepad aim action (in vehicles it is the
    # secondary weapon). Whether it is held or toggled with a tap is up to the game's
    # hud_ctrlZoomMode, which the mod sets from MandoModerno.ini (see AUTOEXEC).
    ('default', 'xi_zoom'):      (['xi_shoulderr'], ['xi_triggerl_btn']),   # LT aim
    ('default', 'xi_voice_chat_talk'): (['xi_b'], []),                      # B used to open voice chat
    ('default', 'hud_suit_mod'): (['xi_triggerl_btn'], ['xi_shoulderl']),   # LB suit menu
    ('default', 'firemode'):     (['xi_dpad_up'], ['xi_dpad_left']),        # D-pad left: fire mode
    ('player', 'crouch'):        (['xi_thumbl'], ['xi_b']),                 # B crouch
    ('player', 'sprint'):        (['xi_shoulderl'], ['xi_thumbl']),         # L3 sprint
    ('player', 'nextitem'):      (['xi_dpad_left'], ['xi_y']),              # Y switch weapon
    ('player', 'previtem'):      ([], ['xi_dpad_right']),                   # D-pad right: previous weapon
    ('player', 'zoom_in'):       (['xi_shoulderr'], ['xi_y']),              # Y zoom in (like the mouse wheel)
    ('player', 'zoom_out'):      (['xi_shoulderl'], ['xi_dpad_right']),     # D-pad right: zoom out
    ('player', 'grenade'):       ([], []),
    ('player', 'xi_grenade'):    (['xi_y'], ['xi_shoulderr']),              # RB grenade
    ('player', 'xi_handgrenade'): (['xi_y'], ['xi_shoulderr']),             # RB (hold: grenade type)
    ('player', 'binoculars'):    ([], ['xi_dpad_up']),                      # D-pad up: binoculars
    ('vehicle', 'v_lights'):     (['xi_thumbl'], ['xi_dpad_right']),        # L3 is kept for boost
    ('landvehicle', 'v_boost'):  (['xi_shoulderl'], ['xi_thumbl']),
    ('seavehicle', 'v_boost'):   (['xi_shoulderl'], ['xi_thumbl']),
    ('helicopter', 'v_boost'):   (['xi_shoulderl'], ['xi_thumbl']),
    ('vtol', 'v_boost'):         (['xi_shoulderl'], ['xi_thumbl']),
}


def build_profile():
    src = read_pak('ZPatch1.pak', 'Libs/Config/defaultProfile.xml').decode('utf-8')
    root = ET.fromstring(src)
    done = set()
    for am in root.iter('actionmap'):
        am.set('version', PROFILE_VERSION)
        for act in am.iter('action'):
            k = (am.get('name'), act.get('name'))
            if k not in REMAP:
                continue
            rem, add = REMAP[k]
            for key in list(act.findall('key')):
                if key.get('name') in rem:
                    act.remove(key)
            have = {key.get('name') for key in act.findall('key')}
            for name in add:
                if name not in have:
                    ET.SubElement(act, 'key', {'name': name})
            done.add(k)
    missing = set(REMAP) - done
    if missing:
        raise SystemExit('Actions not found: %s' % sorted(missing))
    ET.indent(root, '\t')
    return ('<!-- Crysis - Mod Mando Moderno -->\n' + ET.tostring(root, encoding='unicode') + '\n').encode('utf-8')


# --------------------------------------------------------------------------
# 2. Console variables the mod sets at startup (autoexec.cfg)
# --------------------------------------------------------------------------
# Defaults (one-tap crouch and aim). Then it runs the .cfg that the controller filter
# (xinput1_3.dll) writes at startup from the settings in MandoModerno.ini.
#   cl_crouchToggle:  1 = tap to crouch, 0 = hold
#   hud_ctrlZoomMode: 0 = gamepad aim works like the mouse (one tap), 1 = aiming stops on release
AUTOEXEC = (b'-- Mando Moderno / Modern Gamepad mod (MandoModerno)\r\n'
            b'-- Defaults; MandoModerno.ini changes them (Game\\MandoModerno_options.cfg).\r\n'
            b'cl_crouchToggle = 1\r\n'
            b'hud_ctrlZoomMode = 0\r\n'
            b'exec MandoModerno_options.cfg\r\n')


# --------------------------------------------------------------------------
# 3. Button names for each controller and language
# --------------------------------------------------------------------------
_XBOX = {'A': 'A', 'B': 'B', 'X': 'X', 'Y': 'Y', 'LB': 'LB', 'RB': 'RB', 'LT': 'LT', 'RT': 'RT',
         'BACK': 'BACK', 'START': 'START'}
BUTTONS = {
    ('Xbox', 'ES'): _XBOX,
    ('Xbox', 'EN'): _XBOX,
    ('PlayStation', 'ES'): {'A': 'X', 'B': u'Círculo', 'X': 'Cuadrado', 'Y': u'Triángulo', 'LB': 'L1', 'RB': 'R1',
                            'LT': 'L2', 'RT': 'R2', 'BACK': 'SHARE', 'START': 'OPTIONS'},
    ('PlayStation', 'EN'): {'A': 'Cross', 'B': 'Circle', 'X': 'Square', 'Y': 'Triangle', 'LB': 'L1', 'RB': 'R1',
                            'LT': 'L2', 'RT': 'R2', 'BACK': 'SHARE', 'START': 'OPTIONS'},
}
WORDS = {
    'ES': {'DPAD_UP': 'Cruceta arriba', 'DPAD_DOWN': 'Cruceta abajo',
           'DPAD_LEFT': 'Cruceta izquierda', 'LEFT_STICK': 'stick izquierdo', 'RIGHT_STICK': 'stick derecho'},
    'EN': {'DPAD_UP': 'D-pad up', 'DPAD_DOWN': 'D-pad down',
           'DPAD_LEFT': 'D-pad left', 'LEFT_STICK': 'left stick', 'RIGHT_STICK': 'right stick'},
}


# --------------------------------------------------------------------------
# 4. "Gamepad Setup" screen (Libs/UI/FrontEnd/Options.gfx)
#    Only that screen's text fields are changed (DefineEditText, tag 37);
#    the keyboard screen (tag 12) uses the same keys and is left alone.
#    Each new key is exactly as long as the original one.
# --------------------------------------------------------------------------
# The title (141 px) only fits a little text: "MOD MANDO MODERNO" and "MODERN CONTROLLER" got cut off.
# "MANDO MODERNO" and "MODERN GAMEPAD" fit. The description (608 px) fits more.
LABELS_XBOX = {
    # original key on the screen       new key                           new text (ES)                       (EN)
    '@ui_menu_SUITMENU':              ('@ui_mmod_SUITMENU',              u'APUNTAR CON LA MIRA',              'AIM DOWN SIGHTS'),
    '@ui_menu_SPRINT':                ('@ui_mmod_SPRINT',                u'MENÚ DEL TRAJE (MANTENER)',        'SUIT MENU (HOLD)'),
    '@ui_menu_CROUCH':                ('@ui_mmod_CROUCH',                u'ESPRINTAR',                        'SPRINT'),
    '@ui_menu_FIREMODE':              ('@ui_mmod_FIREMODE',              u'PRISMÁTICOS',                      'BINOCULARS'),
    '@ui_menu_NEXTWEAPON':            ('@ui_mmod_NEXTWEAPON',            u'MODO FUEGO',                       'FIRE MODE'),
    '@ui_menu_OPEN/CLOSE PDA':        ('@ui_mmod_OPEN/CLOSE PDA',        u'ARMA ANTERIOR / MENOS ZOOM',       'PREVIOUS WEAPON / ZOOM OUT'),
    '@ui_menu_ZOOM/ALTFIRE/VIEWMODE': ('@ui_mmod_ZOOM/ALTFIRE/VIEWMODE', u'LANZAR GRANADA',                   'THROW GRENADE'),
    '@ui_menu_QUICKGRENADETHROW':     ('@ui_mmod_QUICKGRENADETHROW',     u'CAMBIAR DE ARMA',                  'SWITCH WEAPON'),
    '@ui_menu_HOLDGRENADE':           ('@ui_mmod_HOLDGRENADE',           u'(APUNTANDO: MÁS ZOOM)',            '(WHILE AIMING: ZOOM IN)'),
    '@ui_menu_BINOCULARS':            ('@ui_mmod_BINOCULARS',            u'AGACHARSE / LEVANTARSE',           'CROUCH / STAND'),
    '@ui_btn_GAMEPADSETUP':           ('@ui_mmd_GAMEPADSETUP',           u'MANDO MODERNO',                    'MODERN GAMEPAD'),
    '@ui_menu_CONTROLLERSETUP':       ('@ui_mmod_CONTROLLERSETUP',       u'CONFIGURAR MANDO - MOD MANDO MODERNO (XBOX)', 'GAMEPAD SETUP - MODERN GAMEPAD MOD (XBOX)'),
}

# PlayStation: the D-pad is on top and the left stick below it, so the labels on the left
# switch places; on the right, Cross and Square end up above the stick.
# The order follows the lines in ps_menu.py (rows from top to bottom).
LABELS_PS = dict(LABELS_XBOX)
LABELS_PS.update({
    '@ui_menu_PLAYERMOVE':            ('@ui_mmod_PLAYERMOVE',            u'PRISMÁTICOS',                      'BINOCULARS'),
    '@ui_menu_CROUCH':                ('@ui_mmod_CROUCH',                u'MODO FUEGO',                       'FIRE MODE'),
    '@ui_menu_FIREMODE':              ('@ui_mmod_FIREMODE',              u'MENÚ DE PERSONALIZACIÓN',          'CUSTOMIZATION MENU'),
    '@ui_menu_NEXTWEAPON':            ('@ui_mmod_NEXTWEAPON',            u'ARMA ANTERIOR / MENOS ZOOM',       'PREVIOUS WEAPON / ZOOM OUT'),
    '@ui_menu_CUSTOMIZATIONMENU':     ('@ui_mmod_CUSTOMIZATIONMENU',     u'MOVIMIENTO DEL JUGADOR',           'PLAYER MOVEMENT'),
    '@ui_menu_OPEN/CLOSE PDA':        ('@ui_mmod_OPEN/CLOSE PDA',        u'ESPRINTAR',                        'SPRINT'),
    '@ui_menu_WEAPONMELEEATTACK':     ('@ui_mmod_WEAPONMELEEATTACK',     u'ESTAR DE PIE / SALTAR',            'STAND UP / JUMP'),
    '@ui_menu_STANDUP/JUMP':          ('@ui_mmod_STANDUP/JUMP',          u'RECARGAR / UTILIZAR',              'RELOAD / USE'),
    '@ui_menu_RELOAD/USE':            ('@ui_mmod_RELOAD/USE',            u'VISTA DEL JUGADOR',                'PLAYER VIEW'),
    '@ui_menu_PLAYERVIEW':            ('@ui_mmod_PLAYERVIEW',            u'ATACAR CON EL ARMA',               'WEAPON MELEE ATTACK'),
    '@ui_menu_CONTROLLERSETUP':       ('@ui_mmod_CONTROLLERSETUP',       u'CONFIGURAR MANDO - MOD MANDO MODERNO (PLAYSTATION)', 'GAMEPAD SETUP - MODERN GAMEPAD MOD (PLAYSTATION)'),
})

LABELS = {'Xbox': LABELS_XBOX, 'PlayStation': LABELS_PS}


def patch_flash(data, labels, ps_shape=False):
    """Swap the label keys and, with ps_shape, redraw the menu lines for the PlayStation controller."""
    if data[:3] not in (b'CWS', b'CFX'):
        raise SystemExit('Unexpected Flash format: %r' % data[:3])
    body = bytearray(decompress_swf(data))
    tags = read_tags(bytes(body), first_tag_offset(body), len(body))
    count = {}
    for old, (new, _, _) in labels.items():
        assert len(old) == len(new), (old, new)
        ob, nb = old.encode(), new.encode()
        for m in re.finditer(re.escape(ob) + rb'(?![A-Za-z0-9_])', bytes(body)):
            tag = next((t for t in tags if t[2] <= m.start() < t[2] + t[3]), None)
            if tag and tag[0] == 37:
                body[m.start():m.end()] = nb
                count[old] = count.get(old, 0) + 1
    for old in labels:
        if count.get(old) != 1:
            raise SystemExit('Label %s found %s times (expected 1)' % (old, count.get(old)))
    body = bytes(body)
    if ps_shape:
        body, _ = ps_menu.ps_shape(body)
    return compress_swf(body)


# --------------------------------------------------------------------------
# 5. Hints and tutorials (Languages/game_text_messages.xml for the game's language)
#    {A}, {B}, {LB}... are replaced with the button's name for each controller and language.
# --------------------------------------------------------------------------
PAD = {
    'default:use': '{X}', 'default:attack1': '{RT}', 'default:zoom': '{LT}',
    'default:firemode': '{DPAD_LEFT}', 'default:hud_suit_menu': '{LB}',
    'player:special': 'R3', 'player:crouch': '{B}', 'player:jump': '{A}',
    'player:reload': '{X}', 'player:sprint': 'L3', 'player:hud_weapon_mod': '{DPAD_DOWN}',
    'player:binoculars': '{DPAD_UP}', 'player:grenade': '{RB}', 'player:handgrenade': '{RB}',
    'vehicle:v_changeview': '{B}',
    'vtol:v_moveforward': '{LEFT_STICK}', 'vtol:v_moveback': '{LEFT_STICK}',
    'vtol:v_moveup': '{DPAD_UP}', 'vtol:v_movedown': '{DPAD_DOWN}',
    'vtol:v_rotatedir': '{RIGHT_STICK}', 'vtol:v_rotatepitch': '{RIGHT_STICK}',
    'vtol:v_boost': 'L3',
}

# Whole texts that can't be fixed just by appending the button.
# (Crouch is worded without "hold" or "press": it works both with a tap and held down.)
OVERRIDE = {
    'ES': {
        'Tutorial.Move': u'[ %[player:moveforward] ], [ %[player:moveleft] ], [ %[player:moveback] ] y [ %[player:moveright] ] (mando: stick izquierdo) para moverte.',
        'Tutorial.Suit_menu_select': u'Mantener presionado [ %[default:hud_suit_menu] / {LB} ] + mueve el ratón (o el stick derecho) en la dirección deseada para seleccionar un modo de traje. Suelta [ %[default:hud_suit_menu] / {LB} ] para confirmar.',
        'Tutorial.Objectives': u'[ %[default:hud_show_multiplayer_scoreboard] / mantener {BACK} ] - Ver objetivos y mapa',
        'Tutorial.Crouch': u'[ %[player:crouch] / {B} ] - Agacharse',
        'Tutorial.CrouchForward': u'[ %[player:crouch] / {B} ] + [ %[player:moveforward] / stick izquierdo ] - Avanzar agachado',
        'Tutorial.UseLadder': u'[ %[default:use] / {X} ] - Utilizar escaleras.  [ %[player:moveforward] ], [ %[player:moveback] ] (stick izquierdo) para subir y bajar',
        'Tutorial.Weapon_modification2': u'[ %[default:attack1] / stick derecho + {A} ] - Seleccionar dispositivos del arma en el modo de modificación',
        'Tutorial.GrenadeSwitch': u'[ %[player:handgrenade] / mantener {RB} ] - Cambiar tipo de granada',
        'Tutorial.Vehicle_seat_change': u'[ %[vehicle:v_changeseat1] ], [ %[vehicle:v_changeseat2] ], [ %[vehicle:v_changeseat3] ], [ %[vehicle:v_changeseat4] ], [ %[vehicle:v_changeseat5] ] (mando: {Y}) - Cambiar asiento',
        'Ascension.Strafe': u'[ %[vtol:v_strafeleft] ], [ %[vtol:v_straferight] ] (mando: stick izquierdo) - Desplazamiento lateral a izquierda y derecha',
        'gm_tab_to_open_objectives': u'Pulsa TAB (mando: mantén {BACK}) para ver tus objetivos',
        # the original text is missing the closing bracket
        'Tutorial.Strength_jump': u'[ %[player:jump] / {A} ] en el modo fuerza del traje - Salto potente',
    },
    'EN': {
        'Tutorial.Move': '[ %[player:moveforward] ], [ %[player:moveleft] ], [ %[player:moveback] ] and [ %[player:moveright] ] (controller: left stick) to move',
        'Tutorial.Suit_menu_select': 'Hold [ %[default:hud_suit_menu] / {LB} ] + move the mouse (or the right stick) in the desired direction to select a suit mode.  Release [ %[default:hud_suit_menu] / {LB} ] to confirm',
        'Tutorial.Objectives': '[ %[default:hud_show_multiplayer_scoreboard] / hold {BACK} ] - View objectives and map',
        'Tutorial.Crouch': '[ %[player:crouch] / {B} ] - Crouch',
        'Tutorial.CrouchForward': '[ %[player:crouch] / {B} ] + [ %[player:moveforward] / left stick ] - Move forward while crouched',
        'Tutorial.UseLadder': '[ %[default:use] / {X} ] - Use ladders.  [ %[player:moveforward] ], [ %[player:moveback] ] (left stick) to climb',
        'Tutorial.Weapon_modification2': '[ %[default:attack1] / right stick + {A} ] - Select weapon attachments while in modification mode',
        'Tutorial.GrenadeSwitch': '[ %[player:handgrenade] / hold {RB} ] - Change grenade type',
        'Tutorial.Vehicle_seat_change': '[ %[vehicle:v_changeseat1] ], [ %[vehicle:v_changeseat2] ], [ %[vehicle:v_changeseat3] ], [ %[vehicle:v_changeseat4] ], [ %[vehicle:v_changeseat5] ] (controller: {Y}) - Change seat',
        'Ascension.Strafe': '[ %[vtol:v_strafeleft] ], [ %[vtol:v_straferight] ] (controller: left stick) - Strafe left and right',
        'gm_tab_to_open_objectives': 'Press TAB (controller: hold {BACK}) to view your objectives',
    },
}

# New rows for the menu labels. The Spanish game reads the translation (column 19);
# the English game reads the original text (column 4).
ROW = {
    'ES': ('   <Row>\r\n'
           '    <Cell ss:StyleID="s113"/>\r\n'
           '    <Cell ss:StyleID="s153"><Data ss:Type="String">{key}</Data></Cell>\r\n'
           '    <Cell ss:StyleID="s154"/>\r\n'
           '    <Cell ss:StyleID="s154"><Data ss:Type="String">{en}</Data></Cell>\r\n'
           '    <Cell ss:Index="19" ss:StyleID="s23"><Data ss:Type="String">{es}</Data></Cell>\r\n'
           '   </Row>\r\n'),
    'EN': ('   <Row>\r\n'
           '    <Cell ss:StyleID="s21"/>\r\n'
           '    <Cell ss:StyleID="s68"><Data ss:Type="String">{key}</Data></Cell>\r\n'
           '    <Cell ss:StyleID="s68"/>\r\n'
           '    <Cell ss:StyleID="s68"><Data ss:Type="String">{en}</Data></Cell>\r\n'
           '   </Row>\r\n'),
}

_CELL = re.compile(r'<Cell([^>]*?)(?:/>|>(.*?)</Cell>)', re.S)


def xml_esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def _texts_by_column(row):
    """{column: (start, end, text)} for the cells that hold data (positions inside the row)."""
    out = {}
    col = 0
    for m in _CELL.finditer(row):
        im = re.search(r'ss:Index="(\d+)"', m.group(1))
        col = int(im.group(1)) if im else col + 1
        if m.group(2) is None:
            continue
        dm = re.search(r'<Data[^>]*>([^<]*)</Data>', m.group(2))
        if dm:
            start = m.start(2) + dm.start(1)
            out[col] = (start, start + len(dm.group(1)), dm.group(1))
    return out


def build_texts(controller, lang):
    cfg = LANGUAGES[lang]
    names = dict(BUTTONS[(controller, lang)], **WORDS[lang])
    pad = {k: v.format(**names) for k, v in PAD.items()}
    override = {k: v.format(**names) for k, v in OVERRIDE[lang].items()}
    labels = LABELS[controller]
    t = read_pak(cfg['text_pak'], 'Languages/game_text_messages.xml').decode('utf-8')
    column = cfg['column']
    changed = []

    def add_pad(text):
        def rep(m):
            lab = pad.get(m.group(1))
            return m.group(0) + (' / ' + xml_esc(lab) if lab else '')
        return re.sub(r'%\[([A-Za-z_]+:[A-Za-z0-9_]+)\]', rep, text)

    def fix_row(m):
        row = m.group(0)
        cells = _texts_by_column(row)
        if 2 not in cells or column not in cells:
            return row
        key = cells[2][2].strip()
        start, end, current = cells[column]
        if key.startswith('GamePad_Tutorial.'):
            return row
        if key in override:
            new = xml_esc(override[key])
        elif '%[' in current:
            new = add_pad(current)
        else:
            return row
        if new == current:
            return row
        changed.append(key)
        return row[:start] + new + row[end:]

    t = re.sub(r'<Row[^>]*>.*?</Row>', fix_row, t, flags=re.S)
    for k in override:
        if k not in changed:
            raise SystemExit('Text %s not found (%s)' % (k, lang))

    rows = ''.join(ROW[lang].format(key=new[1:], es=xml_esc(es), en=xml_esc(en))
                   for new, es, en in labels.values())
    i = t.rindex('</Table>')
    t = t[:i] + rows + t[i:]
    t = re.sub(r'ss:ExpandedRowCount="(\d+)"',
               lambda m: 'ss:ExpandedRowCount="%d"' % (int(m.group(1)) + len(labels)), t, count=1)
    return t.encode('utf-8'), changed


# --------------------------------------------------------------------------
def write_pak(path, files):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        os.remove(path)
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in files:
            z.writestr(name, data)
    print('  %s (%d files, %d bytes)' % (path, len(files), os.path.getsize(path)))


def copy_text(src, dst, bom=False):
    """Copy a text file from package/ with Windows line endings."""
    with open(src, 'rb') as f:
        data = f.read().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    if data.startswith(b'\xef\xbb\xbf'):
        data = data[3:]
    if bom:
        data = b'\xef\xbb\xbf' + data
    else:
        data.decode('ascii')  # .bat and .ini: ASCII only, so cmd and Windows read them correctly
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, 'wb') as f:
        f.write(data)
    print('  %s' % dst)


def clean_dir(folder):
    """Empty the output folder so no files from older versions are left behind."""
    os.makedirs(folder, exist_ok=True)
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        if os.path.isdir(path):
            shutil.rmtree(path)
        else:
            os.remove(path)


def read_bin(path):
    if not os.path.isfile(path):
        raise SystemExit('Missing file: %s' % path)
    with open(path, 'rb') as f:
        return f.read()


def main():
    profile = build_profile()
    gfx = read_pak('ZPatch1.pak', 'Libs/UI/FrontEnd/Options.gfx')
    dlls = {folder: read_bin(os.path.join(FILTER_DIR, 'build', arch, 'xinput1_3.dll'))
            for arch, folder in (('x64', 'Bin64'), ('x86', 'Bin32'))}

    # Remove the folders left by older versions (Mod/Xbox, Mod/PlayStation).
    for old in CONTROLLERS:
        if os.path.isdir(os.path.join(OUT, old)):
            shutil.rmtree(os.path.join(OUT, old))

    # Only Options.gfx goes into the pak: it is the file the game loads. The game also ships an
    # Options.swf copy of the menu, but it has the original controller pictures embedded and the
    # game never uses it, so the mod leaves it out.
    flash = {controller: patch_flash(gfx, LABELS[controller], ps_shape=controller == 'PlayStation')
             for controller in CONTROLLERS}
    for controller in CONTROLLERS:
        for lang, cfg in LANGUAGES.items():
            variant = '%s_%s' % (controller, lang)
            print('== %s' % variant)
            out = os.path.join(OUT, variant)
            clean_dir(out)
            texts, changed = build_texts(controller, lang)
            print('  texts changed: %d' % len(changed))
            files = [
                (PAK_MARKER, PAK_MARKER_TEXT),
                ('Libs/Config/defaultProfile.xml', profile),
                ('autoexec.cfg', AUTOEXEC),
                ('Libs/UI/FrontEnd/Options.gfx', flash[controller]),
                ('Languages/game_text_messages.xml', texts),
            ]
            if controller == 'PlayStation':
                for n in ('Options_Texture_01.dds', 'Options_Texture_02.dds'):
                    files.append(('Libs/UI/FrontEnd/' + n, read_bin(os.path.join(PACKAGE_DIR, 'playstation', n))))
            write_pak(os.path.join(out, 'Game', 'ZZ_MandoModerno.pak'), files)
            write_pak(os.path.join(out, 'Game', 'Localized', cfg['localized_pak']), [
                (PAK_MARKER, PAK_MARKER_TEXT),
                ('Languages/game_text_messages.xml', texts),
            ])
            for folder, dll in dlls.items():
                dst = os.path.join(out, folder, 'xinput1_3.dll')
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, 'wb') as f:
                    f.write(dll)
                print('  %s' % dst)
            lang_dir = os.path.join(PACKAGE_DIR, lang.lower())
            copy_text(os.path.join(lang_dir, 'MandoModerno.ini'), os.path.join(out, 'MandoModerno.ini'))
            copy_text(os.path.join(lang_dir, cfg['uninstaller']), os.path.join(out, cfg['uninstaller']))
            template, name = cfg['readme']
            copy_text(os.path.join(lang_dir, template % controller), os.path.join(out, name), bom=True)


if __name__ == '__main__':
    main()
