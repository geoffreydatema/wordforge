import sys
import json
import os
import random
import re
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                               QHBoxLayout, QTabWidget, QLineEdit, QPushButton, 
                               QTableWidget, QTableWidgetItem, QHeaderView, 
                               QMessageBox, QGridLayout, QFrame, QLabel, QTextEdit,
                               QSlider, QTextBrowser, QMenu, QComboBox, QDialog, QScrollArea, QFileDialog)
from PySide6.QtGui import QFont, QTextCursor, QPainter, QPixmap, QColor, QTextBlockFormat, QFontDatabase
from PySide6.QtCore import Qt, QObject, QEvent, Signal

# ===============================================================
# 
# upper case:   АЭՋОUΣЮЯИJЕУБВГΔZЬКΛМНПРСVТՑFQХԵЖЦЧШΞΘDФΨЩWGԸԷრձ
# lower case:   аэջоμδюяиეεубвгдzькλмнпрсvтhբqхեжцчшξθdфψպwgըէრც
# 
# ===============================================================

def load_spec():
    try:
        with open('tezhnor_spec.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"Failed to load tezhnor_spec.json: {e}")
        sys.exit(1)

def load_shchezheskow_spec():
    try:
        with open('shchezheskow_spec.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"Failed to load shchezheskow_spec.json: {e}")
        return {"syllables": [], "shchezheskow_to_code": {}, "code_to_shchezheskow": {}}

SHCHEZHESKOW_SPEC = load_shchezheskow_spec()
SHCHEZHESKOW_SYLLABLES = SHCHEZHESKOW_SPEC.get("syllables", [])
SHCHEZHESKOW_TO_CODE = SHCHEZHESKOW_SPEC.get("shchezheskow_to_code", {})
CODE_TO_SHCHEZHESKOW = SHCHEZHESKOW_SPEC.get("code_to_shchezheskow", {})
SORTED_SHCHEZHESKOW_CODES = sorted(CODE_TO_SHCHEZHESKOW.keys(), key=len, reverse=True)
CONSONANT_TO_SHCHEZHESKOW = {code[0]: code for code in CODE_TO_SHCHEZHESKOW.keys()}

TEZHNOR_SPEC = load_spec()
TEZHNOR_TO_CODE = TEZHNOR_SPEC["uppercase_to_code"]
CODE_TO_TEZHNOR = TEZHNOR_SPEC["code_to_uppercase"]
TEZHNOR_TO_PRONUNCIATION = TEZHNOR_SPEC["uppercase_to_pronunciation"]
VOWELS = TEZHNOR_SPEC["uppercase_vowels"]
CONSONANTS = TEZHNOR_SPEC["uppercase_consonants"]

CODE_TO_LOWERCASE = TEZHNOR_SPEC.get("code_to_lowercase", {})
TEZHNOR_LOWERCASE_MAP = {}

# Map every Uppercase char directly to its Lowercase equivalent via the romanized code
for upper_char, roman_code in TEZHNOR_TO_CODE.items():
    if roman_code in CODE_TO_LOWERCASE:
        TEZHNOR_LOWERCASE_MAP[upper_char] = CODE_TO_LOWERCASE[roman_code]

ASCII_TO_SYMBOL = TEZHNOR_SPEC.get("ascii_to_symbol", {})
SORTED_ASCII_KEYS = sorted(ASCII_TO_SYMBOL.keys(), key=len, reverse=True)
escaped_keys = [re.escape(k) for k in SORTED_ASCII_KEYS]
SYMBOL_REGEX_PATTERN = f"(<---->|\\s+|{'|'.join(escaped_keys)})" if escaped_keys else "(<---->|\\s+)"
TYPER_CHAR_TO_SYMBOL_NAME = ASCII_TO_SYMBOL.copy()
CHAR_TO_FILENAME = TEZHNOR_TO_CODE.copy()
CHAR_TO_FILENAME.update(TEZHNOR_SPEC.get("lowercase_to_code", {}))
RAW_PIXMAP_CACHE = {}
SCALED_PIXMAP_CACHE = {}

LOADED_UNICODE_FONTS = ["Arial - Regular", "Arial - Bold"]

def preload_font_pixmaps():
    """Loads all raw bitmap images into memory once at startup, avoiding disk I/O later."""
    for font_key, profile in FONT_PROFILES.items():
        font_dir = profile["dir"]
        
        mapping = CODE_TO_SHCHEZHESKOW if "shchezheskow" in font_dir.lower() else CHAR_TO_FILENAME
        for char, filename in mapping.items():
            image_path = os.path.join(font_dir, f"{filename}.png")
            if os.path.exists(image_path):
                RAW_PIXMAP_CACHE[(char, font_dir)] = QPixmap(image_path)
                
        for char, symbol_name in TYPER_CHAR_TO_SYMBOL_NAME.items():
            image_path = os.path.join(font_dir, f"{symbol_name}.png")
            if os.path.exists(image_path):
                RAW_PIXMAP_CACHE[(char, font_dir)] = QPixmap(image_path)

def load_unicode_fonts():
    """Loads custom TTF fonts and extracts exact Family + Style combinations."""
    LOADED_UNICODE_FONTS.clear()
    LOADED_UNICODE_FONTS.extend(["Arial - Regular", "Arial - Bold"])
    
    ttf_files = [
        "NotoSansTezhnor_Bold.ttf",
        "NotoSansTezhnor_Light.ttf",
        "NotoSansTezhnor_Regular.ttf",
        "NotoSerifTezhnor_Bold.ttf",
        "NotoSerifTezhnor_Light.ttf",
        "NotoSerifTezhnor_Regular.ttf"
    ]
    families = set()
    for ttf in ttf_files:
        path = ttf if os.path.exists(ttf) else os.path.join("fonts", ttf)
        if os.path.exists(path):
            font_id = QFontDatabase.addApplicationFont(path)
            if font_id != -1:
                for family in QFontDatabase.applicationFontFamilies(font_id):
                    families.add(family)
                    
    discovered = ["Arial - Regular", "Arial - Bold"]
    for family in sorted(list(families)):
        for style in QFontDatabase.styles(family):
            discovered.append(f"{family} - {style}")

    def font_sort_key(name):
        lower = name.lower()
        if "noto sans" in lower and "regular" in lower:
            return (0, lower)
        if "noto sans" in lower and "bold" in lower:
            return (1, lower)
        if "noto serif" in lower and "regular" in lower:
            return (2, lower)
        if "noto serif" in lower and "bold" in lower:
            return (3, lower)
        if lower == "arial - regular":
            return (4, lower)
        if lower == "arial - bold":
            return (5, lower)
        return (6, lower)

    LOADED_UNICODE_FONTS.clear()
    LOADED_UNICODE_FONTS.extend(sorted(discovered, key=font_sort_key))

def get_shared_pixmap(char, font_dir, scale):
    """Returns the scaled pixmap, utilizing the in-memory caches."""
    cache_key = (char, font_dir, scale)
    if cache_key in SCALED_PIXMAP_CACHE:
        return SCALED_PIXMAP_CACHE[cache_key]
    
    raw_key = (char, font_dir)
    orig_pixmap = RAW_PIXMAP_CACHE.get(raw_key)
    
    if orig_pixmap:
        target_width = int(orig_pixmap.width() * scale)
        target_height = int(orig_pixmap.height() * scale)
        
        scaled_pixmap = orig_pixmap.scaled(
            target_width, 
            target_height, 
            Qt.IgnoreAspectRatio, 
            Qt.SmoothTransformation
        )
        
        SCALED_PIXMAP_CACHE[cache_key] = scaled_pixmap
        return scaled_pixmap
        
    return None

LORE_TO_PRON = TEZHNOR_TO_CODE.copy()

FONT_PROFILES = {
    "Uppercase Bold": {
        "dir": "fonts/tezhnor_uppercase_bold",
        "text_base_pt": 28,
        "bitmap_base_scale": 0.15,
        "line_height": 440,
        "space_width": 100,
        "advance_normal": 203,
        "advance_square": 203,
        "advance_wide": 203,
        "advance_symbol": 203,
        "padding": 15,
        "bitmap_offset_x": 0,
        "bitmap_offset_y": 0,
        "bitmap_base_char_spacing": 16
    },
    "Uppercase Regular": {
        "dir": "fonts/tezhnor_uppercase_regular", 
        "text_base_pt": 28,
        "bitmap_base_scale": 0.15,
        "line_height": 440,
        "space_width": 100,
        "advance_normal": 203,
        "advance_square": 203,
        "advance_wide": 203,
        "advance_symbol": 203,
        "padding": 15,
        "bitmap_offset_x": 0,
        "bitmap_offset_y": 0,
        "bitmap_base_char_spacing": 16
    },
    "Uppercase Block Bold": {
        "dir": "fonts/tezhnor_uppercase_block_bold",
        "text_base_pt": 28,
        "bitmap_base_scale": 0.15,
        "line_height": 440,
        "space_width": 100,
        "advance_normal": 203,
        "advance_square": 203,
        "advance_wide": 203,
        "advance_symbol": 203,
        "padding": 15,
        "bitmap_offset_x": 0,
        "bitmap_offset_y": 0,
        "bitmap_base_char_spacing": 16
    },
    "Uppercase Block Regular": {
        "dir": "fonts/tezhnor_uppercase_block_regular", 
        "text_base_pt": 28,
        "bitmap_base_scale": 0.15,
        "line_height": 440,
        "space_width": 100,
        "advance_normal": 203,
        "advance_square": 203,
        "advance_wide": 203,
        "advance_symbol": 203,
        "padding": 15,
        "bitmap_offset_x": 0,
        "bitmap_offset_y": 0,
        "bitmap_base_char_spacing": 16
    },
    "Uppercase Square Bold": {
        "dir": "fonts/tezhnor_uppercase_square_bold",
        "text_base_pt": 28,
        "bitmap_base_scale": 0.15,
        "line_height": 440,
        "space_width": 100,
        "advance_normal": 254,
        "advance_square": 254,
        "advance_wide": 254,
        "advance_symbol": 254,
        "padding": 15,
        "bitmap_offset_x": 0,
        "bitmap_offset_y": 0,
        "bitmap_base_char_spacing": 16
    },
    "Uppercase Square Regular": {
        "dir": "fonts/tezhnor_uppercase_square_regular",
        "text_base_pt": 28,
        "bitmap_base_scale": 0.15,
        "line_height": 440,
        "space_width": 100,    
        "advance_normal": 254,
        "advance_square": 254,
        "advance_wide": 254,
        "advance_symbol": 254,
        "padding": 15,
        "bitmap_offset_x": 0,
        "bitmap_offset_y": 0,
        "bitmap_base_char_spacing": 16
    },
    "Lowercase Bold": {
        "dir": "fonts/tezhnor_lowercase_bold",
        "text_base_pt": 28,
        "bitmap_base_scale": 0.15,
        "line_height": 440,
        "space_width": 100,
        "advance_normal": 203,
        "advance_square": 254,
        "advance_wide": 305,
        "advance_symbol": 203,
        "padding": 15,
        "bitmap_offset_x": 0,
        "bitmap_offset_y": 0,
        "bitmap_base_char_spacing": 16
    },
    "Lowercase Regular": {
        "dir": "fonts/tezhnor_lowercase_regular",
        "text_base_pt": 28,
        "bitmap_base_scale": 0.15,
        "line_height": 440,
        "space_width": 100,
        "advance_normal": 203,
        "advance_square": 254,
        "advance_wide": 305,
        "advance_symbol": 203,
        "padding": 15,
        "bitmap_offset_x": 0,
        "bitmap_offset_y": 0,
        "bitmap_base_char_spacing": 16
    },
    "Shchezheskow Single Regular": {
        "dir": "fonts/shchezheskow_single_regular",
        "text_base_pt": 28,
        "bitmap_base_scale": 0.15,
        "line_height": 440,
        "space_width": 100,
        "advance_normal": 254,
        "advance_square": 254,
        "advance_wide": 254,
        "advance_symbol": 254,
        "padding": 15,
        "bitmap_offset_x": 0,
        "bitmap_offset_y": 0,
        "bitmap_base_char_spacing": 16
    },
    "Shchezheskow Double Bold": {
        "dir": "fonts/shchezheskow_double_bold",
        "text_base_pt": 28,
        "bitmap_base_scale": 0.15,
        "line_height": 440,
        "space_width": 100,
        "advance_normal": 254,
        "advance_square": 254,
        "advance_wide": 254,
        "advance_symbol": 254,
        "padding": 15,
        "bitmap_offset_x": 0,
        "bitmap_offset_y": 0,
        "bitmap_base_char_spacing": 16
    },
    "Shchezheskow Triple Bold": {
        "dir": "fonts/shchezheskow_triple_bold",
        "text_base_pt": 28,
        "bitmap_base_scale": 0.15,
        "line_height": 440,
        "space_width": 100,
        "advance_normal": 254,
        "advance_square": 254,
        "advance_wide": 254,
        "advance_symbol": 254,
        "padding": 15,
        "bitmap_offset_x": 0,
        "bitmap_offset_y": 0,
        "bitmap_base_char_spacing": 16
    }
}

CURRENT_FONT_KEY = "Uppercase Bold"
FONT_METRICS = FONT_PROFILES[CURRENT_FONT_KEY]

CHAR_WIDTHS = {
    CODE_TO_TEZHNOR["o"]: "advance_square",
    CODE_TO_TEZHNOR["ue"]: "advance_square",
    CODE_TO_TEZHNOR["d"]: "advance_square",
    CODE_TO_TEZHNOR["m"]: "advance_square",
    CODE_TO_TEZHNOR["zh"]: "advance_wide",
    CODE_TO_TEZHNOR["sh"]: "advance_wide",
    CODE_TO_TEZHNOR["sk"]: "advance_wide",
    CODE_TO_TEZHNOR["ts"]: "advance_square",
    CODE_TO_TEZHNOR["kv"]: "advance_square",
    CODE_TO_TEZHNOR["sv"]: "advance_square",
    CODE_TO_TEZHNOR["gr"]: "advance_wide",
}

KEYBOARD_LAYOUT = [
    [('w', CODE_TO_TEZHNOR['w']), ('e', CODE_TO_TEZHNOR['e']), ('r', CODE_TO_TEZHNOR['r']), ('t', CODE_TO_TEZHNOR['t']), ('y', CODE_TO_TEZHNOR['y']), ('u', CODE_TO_TEZHNOR['u']), ('i', CODE_TO_TEZHNOR['i']), ('o', CODE_TO_TEZHNOR['o']), ('p', CODE_TO_TEZHNOR['p'])],
    [('a', CODE_TO_TEZHNOR['a']), ('s', CODE_TO_TEZHNOR['s']), ('d', CODE_TO_TEZHNOR['d']), ('f', CODE_TO_TEZHNOR['f']), ('g', CODE_TO_TEZHNOR['g']), ('h', CODE_TO_TEZHNOR['h']), ('j', CODE_TO_TEZHNOR['j']), ('k', CODE_TO_TEZHNOR['k']), ('l', CODE_TO_TEZHNOR['l'])],
    [('z', CODE_TO_TEZHNOR['z']), ('x', CODE_TO_TEZHNOR['kh']), ('c', CODE_TO_TEZHNOR['shch']), ('v', CODE_TO_TEZHNOR['v']), ('b', CODE_TO_TEZHNOR['b']), ('n', CODE_TO_TEZHNOR['n']), ('m', CODE_TO_TEZHNOR['m'])]
]

COMBO_MAP = {
    "ay": CODE_TO_TEZHNOR['ay'], "ee": CODE_TO_TEZHNOR['ee'], "iy": CODE_TO_TEZHNOR['iy'], 
    "ow": CODE_TO_TEZHNOR['ow'], "oo": CODE_TO_TEZHNOR['oo'], "oe": CODE_TO_TEZHNOR['oe'], 
    "ue": CODE_TO_TEZHNOR['ue'],
    "zh": CODE_TO_TEZHNOR['zh'], "sh": CODE_TO_TEZHNOR['sh'], "ch": CODE_TO_TEZHNOR['ch'], 
    "th": CODE_TO_TEZHNOR['th'], "dh": CODE_TO_TEZHNOR['dh'], "ng": CODE_TO_TEZHNOR['ng'], 
    "kr": CODE_TO_TEZHNOR['kr'], "rr": CODE_TO_TEZHNOR['rr'],
    "ts": CODE_TO_TEZHNOR['ts'], "st": CODE_TO_TEZHNOR['st'],
    "ks": CODE_TO_TEZHNOR['ks'], "sk": CODE_TO_TEZHNOR['sk'],
    "kv": CODE_TO_TEZHNOR['kv'], "sv": CODE_TO_TEZHNOR['sv'], "gr": CODE_TO_TEZHNOR['gr'], 
    "dv": CODE_TO_TEZHNOR['dv']
}

DISABLED_KEYS = ['q']

class BitmapRenderer(QWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.text_to_render = ""
        
        self.font_dir = FONT_PROFILES[CURRENT_FONT_KEY]["dir"]
        self.base_scale = FONT_PROFILES[CURRENT_FONT_KEY]["bitmap_base_scale"]
        
        self.scale = self.base_scale
        self.lh_factor = 1.0
        self.char_spacing = 0

    def get_current_metrics(self):
        for profile in FONT_PROFILES.values():
            if profile["dir"] == self.font_dir:
                return profile
        return FONT_PROFILES[CURRENT_FONT_KEY]

    def update_settings(self, scale_factor, lh_factor, char_spacing):
        metrics = self.get_current_metrics()
        self.base_scale = metrics.get("bitmap_base_scale", 1.0)
        self.scale = scale_factor * self.base_scale
        self.lh_factor = lh_factor
        self.char_spacing = char_spacing
        self.update()

    def set_text(self, new_text):
        self.text_to_render = new_text
        self.update() 

    def get_pixmap(self, char, custom_scale=None):
        active_scale = custom_scale if custom_scale is not None else self.scale
        return get_shared_pixmap(char, self.font_dir, active_scale)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#2b2b2b"))
        self._draw_layout(painter)

    def export_to_pixmap(self):
        # 1. Do a dry-run to find the exact boundary size of the text
        width, height = self._draw_layout(painter=None)
        
        # 2. Create a blank image of that exact size and fill it with solid black
        export_pix = QPixmap(width, height)
        export_pix.fill(QColor("black"))
        
        # 3. Draw the exact same text layout directly onto the image
        painter = QPainter(export_pix)
        self._draw_layout(painter)
        painter.end()
        
        return export_pix

    def _draw_layout(self, painter=None):
        """Unified math engine: draws to screen if painter is provided, otherwise calculates bounding box."""
        metrics = self.get_current_metrics()
        
        dynamic_lh = (metrics["line_height"] * self.lh_factor) * self.scale
        scaled_space_width = metrics["space_width"] * self.scale
        
        PADDING_SCREEN = metrics.get("padding", 10)
        OFFSET_X = metrics.get("bitmap_offset_x", 0)
        OFFSET_Y = metrics.get("bitmap_offset_y", 0)
        
        BASE_SPACING_SCALED = metrics.get("bitmap_base_char_spacing", 0) * self.scale
        effective_char_spacing = self.char_spacing + BASE_SPACING_SCALED
        
        max_x = self.width() - (PADDING_SCREEN + OFFSET_X)
        
        cursor_x = PADDING_SCREEN + OFFSET_X
        cursor_y = PADDING_SCREEN + OFFSET_Y
        
        is_shchezheskow = "shchezheskow" in self.font_dir.lower()
        shchezheskow_dirs = {
            1: "fonts/shchezheskow_single_regular",
            2: "fonts/shchezheskow_double_bold",
            3: "fonts/shchezheskow_triple_bold",
        }
        
        iterable = []
        raw_tokens = [t for t in re.split(SYMBOL_REGEX_PATTERN, self.text_to_render) if t]
        
        for token in raw_tokens:
            if token in TYPER_CHAR_TO_SYMBOL_NAME or token == "<---->":
                iterable.append(token)
            elif token.isspace():
                iterable.extend(list(token))
            else:
                if is_shchezheskow:
                    syls = [s for s in token.split('·') if s]
                    for i in range(0, len(syls), 3):
                        iterable.append(tuple(syls[i:i+3]))
                else:
                    iterable.extend(list(token))
                    
        actual_max_x = cursor_x
        actual_max_y = cursor_y + dynamic_lh
        
        for item in iterable:
            if item == '\n':
                cursor_x = PADDING_SCREEN + OFFSET_X 
                cursor_y += dynamic_lh
                actual_max_y = max(actual_max_y, cursor_y + dynamic_lh)
                continue
                
            if item == ' ':
                cursor_x += scaled_space_width + effective_char_spacing
                if cursor_x > max_x:
                    cursor_x = PADDING_SCREEN + OFFSET_X 
                    cursor_y += dynamic_lh
                    actual_max_y = max(actual_max_y, cursor_y + dynamic_lh)
                actual_max_x = max(actual_max_x, cursor_x)
                continue

            if is_shchezheskow and isinstance(item, tuple):
                block_size = len(item)
                block_dir = shchezheskow_dirs.get(block_size, shchezheskow_dirs[1])
                raw_advance = metrics.get("advance_square", 254)
                advance = (raw_advance * self.scale) + effective_char_spacing

                if cursor_x + advance > max_x:
                    cursor_x = PADDING_SCREEN + OFFSET_X
                    cursor_y += dynamic_lh
                    actual_max_y = max(actual_max_y, cursor_y + dynamic_lh)

                square_size = raw_advance * self.scale
                slot_height = square_size / block_size
                vertical_align_offset = -(square_size - slot_height) / 2.0
                for idx, syl in enumerate(item):
                    pixmap = get_shared_pixmap(syl, block_dir, self.scale)
                    if pixmap:
                        active_y = cursor_y + vertical_align_offset + (idx * slot_height)
                        if painter:
                            painter.drawPixmap(int(cursor_x), int(active_y), pixmap)
                        actual_max_y = max(actual_max_y, active_y + pixmap.height())

                cursor_x += advance
                actual_max_x = max(actual_max_x, cursor_x)
                continue
                
            is_symbol = item in TYPER_CHAR_TO_SYMBOL_NAME
            
            if is_symbol:
                width_key = "advance_symbol"
                current_item_scale = self.scale 
            elif len(item) > 1:
                width_key = "advance_wide"
                current_item_scale = self.scale
            else:
                width_key = CHAR_WIDTHS.get(item, "advance_normal")
                current_item_scale = self.scale
                
            raw_advance = metrics.get(width_key, 103)
            advance = (raw_advance * current_item_scale) + effective_char_spacing
            
            if cursor_x + advance > max_x:
                cursor_x = PADDING_SCREEN + OFFSET_X 
                cursor_y += dynamic_lh
                actual_max_y = max(actual_max_y, cursor_y + dynamic_lh)
                
            pixmap = self.get_pixmap(item, current_item_scale)
            if pixmap:
                active_y = cursor_y
                    
                if painter:
                    painter.drawPixmap(int(cursor_x), int(active_y), pixmap)
                    
                actual_max_y = max(actual_max_y, active_y + pixmap.height())
                
            cursor_x += advance
            actual_max_x = max(actual_max_x, cursor_x)
            
        return int(actual_max_x + PADDING_SCREEN), int(actual_max_y + PADDING_SCREEN)

class RichLineEdit(QTextEdit):
    returnPressed = Signal()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setAcceptRichText(True)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setTabChangesFocus(True)
        self.setLineWrapMode(QTextEdit.NoWrap)
        self.setFixedHeight(50) 
        
        self.setStyleSheet("""
            QTextEdit {
                font-family: 'Noto Sans';  /* Force Noto Sans at the class level */
                font-size: 10pt;           /* Slightly larger for conlang clarity */
                padding-top: 15px;         /* Increased to push Noto Sans down into the center */
                padding-left: 5px;
                padding-right: 5px;
                border: 1px solid #555; 
                border-radius: 2px;
                background-color: #2b2b2b; 
                color: white;
            }
        """)

    def insertFromMimeData(self, source):
        if source.hasText():
            self.textCursor().insertText(source.text())
        else:
            super().insertFromMimeData(source)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.returnPressed.emit()
            return 
        super().keyPressEvent(event)

    def setText(self, text):
        self.setPlainText(text)
        self.moveCursor(QTextCursor.End)
        
    def text(self):
        return self.toPlainText()
        
    def insert(self, text):
        self.textCursor().insertText(text)
        
    def backspace(self):
        self.textCursor().deletePreviousChar()

    def get_prev_char(self):
        cursor = self.textCursor()
        if cursor.atBlockStart(): return None
        cursor.movePosition(QTextCursor.Left, QTextCursor.KeepAnchor)
        return cursor.selectedText()

    def get_last_n_chars(self, n):
        cursor = self.textCursor()
        if cursor.positionInBlock() < n: return None
        cursor.movePosition(QTextCursor.Left, QTextCursor.KeepAnchor, n)
        return cursor.selectedText()

class TyperTextEdit(RichLineEdit):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setMaximumHeight(16777215) 
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setLineWrapMode(QTextEdit.WidgetWidth)
        
        self.line_height_factor = 1.0
        self.char_spacing = 0
        self.font_family = "Arial"
        
        self.textChanged.connect(self.apply_block_formatting)
        self.update_font_settings(0.5, 1.0, 0, "Arial - Regular")

    def update_font_settings(self, scale_factor, lh_factor, char_spacing, font_selection="Arial - Regular"):
        self.line_height_factor = lh_factor
        self.char_spacing = char_spacing
        self.font_selection = font_selection

        self.base_pt = FONT_METRICS.get("text_base_pt", 28) 
        current_pt = max(8, int(self.base_pt * scale_factor))
        pad = FONT_METRICS.get("padding", 10) 
        
        if " - " in font_selection:
            family, style_str = font_selection.split(" - ", 1)
        else:
            family, style_str = font_selection, "Regular"
            
        # Get the exact font object directly from Qt's database
        new_font = QFontDatabase.font(family, style_str, current_pt)
        
        # Store the font so we can use it in apply_block_formatting
        self.active_custom_font = new_font 
        
        # Apply it cleanly to the widget and document
        self.setFont(new_font)
        self.document().setDefaultFont(new_font)
        
        # Only use CSS for the box styling now
        self.setStyleSheet(f"""
            QTextEdit {{
                padding: {pad}px;  
                border: 1px solid #555; 
                border-radius: 2px;
                background-color: #2b2b2b; 
                color: white;
            }}
        """)
        
        self.apply_block_formatting()

    def apply_block_formatting(self):
        self.blockSignals(True)
        
        cursor = self.textCursor()
        cursor.select(QTextCursor.Document)
        
        # 1. Apply Line Height
        block_fmt = cursor.blockFormat()
        block_fmt.setLineHeight(float(self.line_height_factor * 100), QTextBlockFormat.ProportionalHeight.value)
        cursor.setBlockFormat(block_fmt)
        
        # 2. Apply Character Spacing & Font
        char_fmt = cursor.charFormat()
        
        # --- FIX: Explicitly apply the font to the characters so old fonts don't get stuck! ---
        if hasattr(self, 'active_custom_font'):
            char_fmt.setFont(self.active_custom_font)
        
        if self.char_spacing == 0:
            char_fmt.setFontLetterSpacingType(QFont.PercentageSpacing)
            char_fmt.setFontLetterSpacing(100.0)
        else:
            char_fmt.setFontLetterSpacingType(QFont.AbsoluteSpacing)
            char_fmt.setFontLetterSpacing(float(self.char_spacing))
            
        cursor.mergeCharFormat(char_fmt)
        
        self.blockSignals(False)

    def keyPressEvent(self, event):
        QTextEdit.keyPressEvent(self, event)
        
    def insert(self, text):
        self.textCursor().insertText(text)
        
    def setText(self, text):
        self.setPlainText(text)
        self.moveCursor(QTextCursor.End)

class WordGenerator:
    @staticmethod
    def generate_word(num_syllables=3):
        word = ""
        structure_log = [] 
        pronunciation_log = []
        
        def get_c(exclude=None):
            opts = [c for c in CONSONANTS if c != exclude] if exclude else CONSONANTS
            return random.choice(opts) if opts else random.choice(CONSONANTS)

        def get_v(exclude=None):
            opts = [v for v in VOWELS if v != exclude] if exclude else VOWELS
            return random.choice(opts) if opts else random.choice(VOWELS)
        
        for i in range(num_syllables):
            structure = random.choices(
                ["V", "CV", "VC", "CVC", "CVV", "CCV", "VCC"], 
                weights=[10, 30, 10, 25, 5, 15, 5], 
                k=1
            )[0]
            
            prev_char = word[-1] if word else None
            
            if prev_char in VOWELS and structure in ["V", "VC", "VCC", "CVV"]:
                structure = random.choice(["CV", "CVC", "CCV"])
            
            structure_log.append(structure)
            syllable = ""
            
            if structure == "V":
                syllable = get_v(exclude=prev_char)
                
            elif structure == "CV":
                syllable = get_c(exclude=prev_char) + get_v()
                
            elif structure == "CVC":
                c1 = get_c(exclude=prev_char)
                v = get_v()
                c2 = get_c(exclude=v)
                syllable = c1 + v + c2
                
            elif structure == "VC":
                v = get_v(exclude=prev_char)
                syllable = v + get_c(exclude=v)
                
            elif structure == "CVV":
                c = get_c(exclude=prev_char)
                v1 = get_v()
                v2 = get_v(exclude=v1) 
                syllable = c + v1 + v2
                
            elif structure == "CCV":
                c1 = get_c(exclude=prev_char)
                c2 = get_c(exclude=c1)
                syllable = c1 + c2 + get_v()
                
            elif structure == "VCC":
                v = get_v(exclude=prev_char)
                c1 = get_c(exclude=v)
                c2 = get_c(exclude=c1)
                syllable = v + c1 + c2

            word += syllable

            pron_syl = "".join([LORE_TO_PRON.get(char, "?") for char in syllable])
            pronunciation_log.append(pron_syl)

        return word, "-".join(structure_log), "-".join(pronunciation_log)

class PhysicalKeyFilter(QObject):
    def __init__(self, parent_window):
        super().__init__()
        self.window = parent_window
        self.key_map = {}
        
        for row in KEYBOARD_LAYOUT:
            for key_id, lore_char in row:
                self.key_map[key_id] = lore_char
                
        for ascii_key in TYPER_CHAR_TO_SYMBOL_NAME.keys():
            if len(ascii_key) == 1:
                self.key_map[ascii_key.lower()] = ascii_key

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress:
            key_text = event.text().lower()
            
            if event.modifiers() & Qt.ControlModifier: 
                return False

            if event.key() == Qt.Key_Backspace:
                obj.backspace() 
                return True 
                
            if event.key() == Qt.Key_Space:
                obj.insertPlainText(" ") 
                return True

            if key_text in DISABLED_KEYS: 
                return True 
            
            if key_text in self.key_map:
                lore_char = self.key_map[key_text]
                self.window.handle_keypress(key_text, lore_char, target=obj)
                return True 
                
        return super().eventFilter(obj, event)

class CoordinateMapWidget(QWidget):
    MIN_VAL = -32768
    MAX_VAL = 32767
    pointChanged = Signal(int, int)
    pointDragFinished = Signal(int, int)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setMinimumHeight(260)
        self.point = None
        self.point_label = ""
        self._dragging = False
        self._plot_rect = (0, 0, 1)

    def set_point(self, x, y, label=""):
        self.point = (float(x), float(y))
        self.point_label = label
        self.update()

    def clear_point(self):
        self.point = None
        self.point_label = ""
        self._dragging = False
        self.update()

    def _point_to_screen(self, px, py):
        left, top, plot_size = self._plot_rect
        span = float(self.MAX_VAL - self.MIN_VAL)
        nx = max(0.0, min(1.0, (px - self.MIN_VAL) / span))
        ny = max(0.0, min(1.0, (self.MAX_VAL - py) / span))
        return left + nx * plot_size, top + ny * plot_size

    def _screen_to_point(self, sx, sy):
        left, top, plot_size = self._plot_rect
        span = float(self.MAX_VAL - self.MIN_VAL)
        nx = max(0.0, min(1.0, (sx - left) / plot_size))
        ny = max(0.0, min(1.0, (sy - top) / plot_size))
        x = int(round(self.MIN_VAL + nx * span))
        y = int(round(self.MAX_VAL - ny * span))
        x = max(self.MIN_VAL, min(self.MAX_VAL, x))
        y = max(self.MIN_VAL, min(self.MAX_VAL, y))
        return x, y

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.point is not None:
            dx, dy = self._point_to_screen(self.point[0], self.point[1])
            pos = event.position()
            if (pos.x() - dx) ** 2 + (pos.y() - dy) ** 2 <= 14 ** 2:
                self._dragging = True
                self.setCursor(Qt.ClosedHandCursor)
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging:
            pos = event.position()
            x, y = self._screen_to_point(pos.x(), pos.y())
            self.point = (float(x), float(y))
            self.update()
            self.pointChanged.emit(x, y)
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            self.unsetCursor()
            if self.point is not None:
                self.pointDragFinished.emit(int(round(self.point[0])), int(round(self.point[1])))
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton and self.point is None:
            left, top, plot_size = self._plot_rect
            pos = event.position()
            if left <= pos.x() <= left + plot_size and top <= pos.y() <= top + plot_size:
                x, y = self._screen_to_point(pos.x(), pos.y())
                self.point = (float(x), float(y))
                self.update()
                self.pointDragFinished.emit(x, y)
                return
        super().mouseDoubleClickEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor("#2b2b2b"))

        w = self.width()
        h = self.height()
        margin_x = 85
        margin_y = 32
        plot_size = max(40, min(w - 2 * margin_x, h - 2 * margin_y))
        left = (w - plot_size) / 2
        top = (h - plot_size) / 2
        cx = left + plot_size / 2
        cy = top + plot_size / 2
        self._plot_rect = (left, top, plot_size)

        # Alphabet grid inside quadrants
        half = plot_size / 2
        pad_x = 4   # horizontal inset from quadrant edges
        pad_y = 4   # vertical inset from quadrant edges
        inner_w = max(1.0, half - 2 * pad_x)
        inner_h = max(1.0, half - 2 * pad_y)

        quadrant_layouts = [
            (left, top, ["БВГΔZЬКΛМ", "НПРСVТՑFQ", "АЭՋОU"]),     # top-left
            (cx, top,   ["ХԵЖЦЧШΞΘD", "ФΨЩWGԸԷრձ", "АЭՋОU"]),     # top-right
            (left, cy,  ["БВГΔZЬКΛМ", "НПРСVТՑFQ", "ЯИJЕУ"]),     # bottom-left
            (cx, cy,    ["ХԵЖЦЧШΞΘD", "ФΨЩWGԸԷრձ", "ЯИJЕУ"]),     # bottom-right
        ]
        painter.setPen(QColor("#555555"))
        painter.setFont(QFont("Noto Sans", 8))
        q_fm = painter.fontMetrics()
        for qx, qy, row_strings in quadrant_layouts:
            num_rows = len(row_strings)
            row_h = inner_h / num_rows
            start_x = qx + pad_x
            start_y = qy + pad_y
            for r_idx, row_str in enumerate(row_strings):
                num_cols = len(row_str)
                col_w = inner_w / num_cols
                for c_idx, ch in enumerate(row_str):
                    tx = start_x + c_idx * col_w + (col_w - q_fm.horizontalAdvance(ch)) / 2
                    ty = start_y + r_idx * row_h + (row_h + q_fm.ascent()) / 2 - 1
                    painter.drawText(int(tx), int(ty), ch)

        # Outer border
        painter.setPen(QColor("#555555"))
        painter.drawRect(int(left), int(top), int(plot_size), int(plot_size))

        # Crosshair axes
        painter.setPen(QColor("#666666"))
        painter.drawLine(int(left), int(cy), int(left + plot_size), int(cy))
        painter.drawLine(int(cx), int(top), int(cx), int(top + plot_size))

        # Axis labels
        painter.setPen(QColor("#cccccc"))
        font = QFont("Arial", 10, QFont.Bold)
        painter.setFont(font)
        fm = painter.fontMetrics()

        top_text = "engineered"
        painter.drawText(int(cx - fm.horizontalAdvance(top_text) / 2), int(top - 8), top_text)

        bottom_text = "emergent"
        painter.drawText(int(cx - fm.horizontalAdvance(bottom_text) / 2), int(top + plot_size + fm.ascent() + 6), bottom_text)

        left_text = "matter"
        painter.drawText(int(left - fm.horizontalAdvance(left_text) - 8), int(cy + fm.ascent() / 2 - 1), left_text)

        right_text = "information"
        painter.drawText(int(left + plot_size + 8), int(cy + fm.ascent() / 2 - 1), right_text)

        # Selected point
        if self.point is not None:
            dx, dy = self._point_to_screen(self.point[0], self.point[1])

            painter.setBrush(QColor("#4fc3f7"))
            painter.setPen(QColor("#ffffff"))
            r = 6
            painter.drawEllipse(int(dx - r), int(dy - r), r * 2, r * 2)

class CoordinateLineEdit(QLineEdit):
    editFinished = Signal(str)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setAlignment(Qt.AlignCenter)
        self.setReadOnly(True)
        self._previous_text = ""
        self.setStyleSheet("""
            QLineEdit {
                color: #4fc3f7;
                font-size: 13pt;
                font-weight: bold;
                padding: 6px;
                background-color: #2b2b2b;
                border: 1px solid transparent;
            }
            QLineEdit:focus {
                border: 1px solid #4fc3f7;
            }
        """)
        self.returnPressed.connect(self._commit_edit)

    def mouseDoubleClickEvent(self, event):
        if self.isReadOnly():
            self._previous_text = self.text()
            self.setReadOnly(False)
            self.selectAll()
            self.setFocus()
        else:
            super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event):
        if not self.isReadOnly() and event.key() == Qt.Key_Escape:
            self.setText(self._previous_text)
            self.setReadOnly(True)
            self.clearFocus()
            return
        super().keyPressEvent(event)

    def _commit_edit(self):
        if not self.isReadOnly():
            self.setReadOnly(True)
            self.clearFocus()
            self.editFinished.emit(self.text().strip())

class Wordforge(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Word Forge")
        self.resize(1200, 750)
        font = QFont("Arial", 12)
        self.setFont(font)
        self.filename = "dictionary.json"
        self.tables = {} 
        self.data = self.load_data()
        self.categories = list(self.data.keys())

        preload_font_pixmaps()
        load_unicode_fonts()
        
        self.key_to_lore = {}
        for row in KEYBOARD_LAYOUT:
            for k, char in row:
                self.key_to_lore[k] = char
        
        self.setup_ui()
        self.key_filter = PhysicalKeyFilter(self)
        self.input_conlang.installEventFilter(self.key_filter)
        self.typer_input.installEventFilter(self.key_filter)

    def load_data(self):
        default_data = {}
        if not os.path.exists(self.filename): return default_data
        try:
            with open(self.filename, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                data = json.loads(content) if content else default_data
                return data if isinstance(data, dict) else default_data
        except: return default_data

    def save_data(self):
        with open(self.filename, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, indent=4, ensure_ascii=False)

    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        
        self.top_tabs = QTabWidget()
        tab_font = QFont("Arial", 14, QFont.Normal)
        self.top_tabs.setFont(tab_font)
        main_layout.addWidget(self.top_tabs)

        # ==========================================
        # 1. WORDFORGE TAB
        # ==========================================
        wordforge_top_tab = QWidget()
        wf_top_layout = QHBoxLayout(wordforge_top_tab)

        # --- LEFT PANEL: Tools ---
        left_panel = QWidget()
        left_panel.setFixedWidth(550) 
        forge_layout = QVBoxLayout(left_panel)
        
        gen_group = QFrame()
        gen_group.setStyleSheet("background-color: #2b2b2b; border-radius: 8px; padding: 10px;")
        gen_layout = QVBoxLayout(gen_group)
        self.gen_result_display = QLabel("...")
        self.gen_result_display.setAlignment(Qt.AlignCenter)
        self.gen_result_display.setFixedHeight(80) 
        self.gen_result_display.setStyleSheet("color: white; margin-top: 10px; font-size: 32px;") 
        self.gen_result_display.setTextInteractionFlags(Qt.TextSelectableByMouse)
        gen_layout.addWidget(self.gen_result_display)
        
        self.gen_pron_display = QLabel("")
        self.gen_pron_display.setAlignment(Qt.AlignCenter)
        self.gen_pron_display.setStyleSheet("color: #4fc3f7; font-size: 16px; font-weight: bold; margin-bottom: 5px;")
        self.gen_pron_display.setTextInteractionFlags(Qt.TextSelectableByMouse)
        gen_layout.addWidget(self.gen_pron_display)

        self.gen_structure_display = QLabel("")
        self.gen_structure_display.setAlignment(Qt.AlignCenter)
        self.gen_structure_display.setFixedHeight(30)
        self.gen_structure_display.setStyleSheet("color: #888; font-size: 14px; font-style: italic; margin-bottom: 10px;")
        gen_layout.addWidget(self.gen_structure_display)
        
        slider_container = QHBoxLayout()
        self.syllable_label = QLabel("Syllables: 3")
        self.syllable_label.setStyleSheet("color: #bbb; font-weight: bold;")
        
        self.syllable_slider = QSlider(Qt.Horizontal)
        self.syllable_slider.setMinimum(1)
        self.syllable_slider.setMaximum(8)
        self.syllable_slider.setValue(3)
        self.syllable_slider.setTickPosition(QSlider.TicksBelow)
        self.syllable_slider.setTickInterval(1)
        self.syllable_slider.setStyleSheet("""
            QSlider::groove:horizontal { border: 1px solid #555; height: 8px; background: #333; margin: 2px 0; border-radius: 4px; }
            QSlider::handle:horizontal { background: #0277bd; border: 1px solid #0277bd; width: 18px; height: 18px; margin: -7px 0; border-radius: 9px; }
        """)
        self.syllable_slider.valueChanged.connect(self.update_slider_label)
        
        slider_container.addWidget(self.syllable_label)
        slider_container.addWidget(self.syllable_slider)
        gen_layout.addLayout(slider_container)

        btn_generate = QPushButton("Generate Random Word")
        btn_generate.clicked.connect(self.run_generator)
        btn_generate.setStyleSheet("QPushButton { background-color: #0277bd; color: white; padding: 8px; border-radius: 4px; font-weight: bold; } QPushButton:hover { background-color: #039be5; } QPushButton:pressed { background-color: #01579b; }")
        gen_layout.addWidget(btn_generate)
        # --- Tool Subtabs (Mapping / Generator) ---
        self.forge_tool_tabs = QTabWidget()

        mapping_tab = QWidget()
        mapping_layout = QVBoxLayout(mapping_tab)
        mapping_layout.setContentsMargins(0, 0, 0, 0)
        self.coord_map = CoordinateMapWidget()
        self.coord_map.pointChanged.connect(self.on_coordinate_dragged)
        self.coord_map.pointDragFinished.connect(self.on_coordinate_drag_finished)
        mapping_layout.addWidget(self.coord_map)
        self.coord_label = CoordinateLineEdit("")
        self.coord_label.editFinished.connect(self.save_coordinate_edit)
        mapping_layout.addWidget(self.coord_label)
        self.forge_tool_tabs.addTab(mapping_tab, "Mapping")

        gen_tab = QWidget()
        gen_tab_layout = QVBoxLayout(gen_tab)
        gen_tab_layout.setContentsMargins(0, 0, 0, 0)
        gen_tab_layout.addWidget(gen_group)
        self.forge_tool_tabs.addTab(gen_tab, "Generator")

        self.forge_tool_tabs.setCurrentIndex(0)
        forge_layout.addWidget(self.forge_tool_tabs)
        forge_layout.addSpacing(10)

        # MANUAL ENTRY
        form_layout = QGridLayout()
        self.input_conlang = RichLineEdit()
        self.input_conlang.returnPressed.connect(self.add_entry)
        self.input_conlang.setPlaceholderText("New Word")
        
        # English Def Field
        self.input_english = QLineEdit()
        self.input_english.setPlaceholderText("English Definition")
        self.input_english.setFixedHeight(50)
        self.input_english.setStyleSheet("font-size: 11pt; padding: 5px;")
        self.input_english.returnPressed.connect(self.add_entry)

        # Notes Field
        self.input_notes = QLineEdit()
        self.input_notes.setPlaceholderText("Notes")
        self.input_notes.setFixedHeight(50)
        self.input_notes.setStyleSheet("font-size: 11pt; padding: 5px;")
        self.input_notes.returnPressed.connect(self.add_entry)
        
        form_layout.addWidget(QLabel("Word:"), 0, 0)
        form_layout.addWidget(self.input_conlang, 0, 1)
        form_layout.addWidget(QLabel("Def:"), 1, 0)
        form_layout.addWidget(self.input_english, 1, 1)
        form_layout.addWidget(QLabel("Notes:"), 2, 0)
        form_layout.addWidget(self.input_notes, 2, 1)
        forge_layout.addLayout(form_layout)
        
        self.add_button = QPushButton("Save to Dictionary")
        self.add_button.setMinimumHeight(45)
        self.add_button.setStyleSheet("QPushButton { background-color: #2e7d32; color: white; font-weight: bold; border-radius: 4px; font-size: 16px; } QPushButton:hover { background-color: #388e3c; } QPushButton:pressed { background-color: #1b5e20; }")
        self.add_button.clicked.connect(self.add_entry)
        forge_layout.addWidget(self.add_button)
        forge_layout.addSpacing(15)
        
        kbd_header_layout = QHBoxLayout()
        kbd_header_layout.addWidget(QLabel("Touch Keyboard:"))
        kbd_header_layout.addStretch()
        forge_layout.addLayout(kbd_header_layout)
        
        keyboard = self.create_keyboard()
        forge_layout.addWidget(keyboard)
        forge_layout.addStretch()
        
        wf_top_layout.addWidget(left_panel)

        # --- RIGHT PANEL: Dictionary ---
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        self.tabs = QTabWidget() 
        for category in self.categories:
            tab = QWidget()
            t_layout = QVBoxLayout(tab)
            table = QTableWidget()
            table.setColumnCount(4)
            table.setHorizontalHeaderLabels(["Lore Word", "Definition", "Notes", ""])
            
            table.setContextMenuPolicy(Qt.CustomContextMenu)
            table.customContextMenuRequested.connect(lambda pos, t=table, c=category: self.show_table_context_menu(pos, t, c))
            table.cellClicked.connect(lambda row, col, c=category: self.on_dictionary_row_selected(c, row))
            table.itemSelectionChanged.connect(lambda t=table, c=category: self.on_dictionary_selection_changed(t, c))
            table.itemChanged.connect(lambda item, c=category: self.on_dictionary_item_changed(item, c))
            
            header = table.horizontalHeader()
            header.setSectionResizeMode(0, QHeaderView.ResizeToContents) 
            header.setSectionResizeMode(1, QHeaderView.Stretch)
            header.setSectionResizeMode(2, QHeaderView.Stretch)
            header.setSectionResizeMode(3, QHeaderView.Fixed)
            table.setColumnWidth(3, 40)
            
            self.tables[category] = table
            t_layout.addWidget(table)
            self.tabs.addTab(tab, category.title())
            
        right_layout.addWidget(self.tabs)
        self.stats_label = QLabel("Total Words: 0")
        right_layout.addWidget(self.stats_label)
        
        wf_top_layout.addWidget(right_panel)
        self.top_tabs.addTab(wordforge_top_tab, "Wordforge")

        # ==========================================
        # 3. SPECS TAB
        # ==========================================
        specs_tab = QWidget()
        specs_layout = QVBoxLayout(specs_tab)
        
        self.specs_subtabs = QTabWidget()
        
        # --- TEZHNOR SUBTAB ---
        def_tab = QWidget()
        def_layout = QVBoxLayout(def_tab)
        
        self.def_table = QTableWidget()
        self.def_table.setColumnCount(5)
        self.def_table.setHorizontalHeaderLabels(["Uppercase", "Lowercase", "Unicode", "Romanization", "Notes"])
        
        def_header = self.def_table.horizontalHeader()
        def_header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        def_header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        def_header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        def_header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        def_header.setSectionResizeMode(4, QHeaderView.Stretch)
        
        self.def_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.def_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.def_table.verticalHeader().setVisible(False)
        self.def_table.verticalHeader().setDefaultSectionSize(45) 
        self.def_table.setStyleSheet("background-color: #2b2b2b; color: white; gridline-color: #444;")
        
        self.def_table.setRowCount(len(TEZHNOR_TO_CODE))
        row_idx = 0
        
        # Uppercase Font Profile
        definition_font = "Uppercase Bold" 
        current_font_dir = FONT_PROFILES[definition_font]["dir"]
        base_scale = FONT_PROFILES[definition_font]["bitmap_base_scale"]
        table_icon_scale = base_scale * 0.65 

        # Lowercase Font Profile
        lower_font = "Lowercase Bold"
        lower_font_dir = FONT_PROFILES[lower_font]["dir"]
        lower_base_scale = FONT_PROFILES[lower_font]["bitmap_base_scale"]
        lower_icon_scale = lower_base_scale * 0.4 
        
        for char, code in TEZHNOR_TO_CODE.items():
            # Column 0: Uppercase Bitmap
            lbl = QLabel()
            pixmap = get_shared_pixmap(char, current_font_dir, table_icon_scale)
            if pixmap: lbl.setPixmap(pixmap)
            lbl.setAlignment(Qt.AlignCenter)
            
            # Column 1: Lowercase Bitmap
            lower_lbl = QLabel()
            lower_char = TEZHNOR_LOWERCASE_MAP.get(char, char.lower())
            lower_pixmap = get_shared_pixmap(lower_char, lower_font_dir, lower_icon_scale)
            if lower_pixmap: lower_lbl.setPixmap(lower_pixmap)
            lower_lbl.setAlignment(Qt.AlignCenter)
            
            # Column 2: Unicode
            char_item = QTableWidgetItem(char)
            char_item.setTextAlignment(Qt.AlignCenter)
            char_item.setFont(QFont("Arial", 16))
            
            # Column 3: Romanization
            code_item = QTableWidgetItem(code)
            code_item.setTextAlignment(Qt.AlignCenter)
            code_item.setFont(QFont("Arial", 12))
            
            # Column 4: Notes
            notes_text = TEZHNOR_TO_PRONUNCIATION.get(char, "")
            notes_item = QTableWidgetItem(notes_text)
            notes_item.setFont(QFont("Arial", 11))
            notes_item.setForeground(QColor("#bbb"))
            
            self.def_table.setCellWidget(row_idx, 0, lbl)
            self.def_table.setCellWidget(row_idx, 1, lower_lbl)
            self.def_table.setItem(row_idx, 2, char_item)
            self.def_table.setItem(row_idx, 3, code_item)
            self.def_table.setItem(row_idx, 4, notes_item)
            row_idx += 1
            
        self.def_table.setSortingEnabled(True)
        def_layout.addWidget(self.def_table)
        self.specs_subtabs.addTab(def_tab, "Tezhnor")

        # --- SHCHEZHESKOW SUBTAB ---
        shch_tab = QWidget()
        shch_layout = QVBoxLayout(shch_tab)
        
        self.shch_table = QTableWidget()
        self.shch_table.setColumnCount(3)
        self.shch_table.setHorizontalHeaderLabels(["Character", "Tezhnor", "Romanization"])
        
        shch_header = self.shch_table.horizontalHeader()
        shch_header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        shch_header.setSectionResizeMode(1, QHeaderView.Stretch)
        shch_header.setSectionResizeMode(2, QHeaderView.Stretch)
        
        self.shch_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.shch_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.shch_table.verticalHeader().setVisible(False)
        self.shch_table.verticalHeader().setDefaultSectionSize(45)
        self.shch_table.setStyleSheet("background-color: #2b2b2b; color: white; gridline-color: #444;")
        
        self.shch_table.setRowCount(len(CODE_TO_SHCHEZHESKOW))
        s_row_idx = 0
        
        shch_font_dir = FONT_PROFILES["Shchezheskow Single Regular"]["dir"]
        shch_scale = FONT_PROFILES["Shchezheskow Single Regular"]["bitmap_base_scale"] * 0.65
        
        for tezhnor_char, roman_code in CODE_TO_SHCHEZHESKOW.items():
            lbl = QLabel()
            pixmap = get_shared_pixmap(tezhnor_char, shch_font_dir, shch_scale)
            if pixmap: lbl.setPixmap(pixmap)
            lbl.setAlignment(Qt.AlignCenter)
            
            char_item = QTableWidgetItem(tezhnor_char)
            char_item.setTextAlignment(Qt.AlignCenter)
            char_item.setFont(QFont("Arial", 16))
            
            code_item = QTableWidgetItem(roman_code)
            code_item.setTextAlignment(Qt.AlignCenter)
            code_item.setFont(QFont("Arial", 12))
            
            self.shch_table.setCellWidget(s_row_idx, 0, lbl)
            self.shch_table.setItem(s_row_idx, 1, char_item)
            self.shch_table.setItem(s_row_idx, 2, code_item)
            s_row_idx += 1
            
        self.shch_table.setSortingEnabled(True)
        shch_layout.addWidget(self.shch_table)
        self.specs_subtabs.addTab(shch_tab, "Shchezheskow")

        specs_layout.addWidget(self.specs_subtabs)
        self.top_tabs.addTab(specs_tab, "Specs")
        
        # ==========================================
        # 2. TRANSLATE TAB
        # ==========================================
        translator_tab = QWidget()
        translator_layout = QHBoxLayout(translator_tab) 

        # --- LEFT SIDE: Editors ---
        left_editors_widget = QWidget()
        left_editors_layout = QVBoxLayout(left_editors_widget)
        left_editors_layout.setContentsMargins(0, 0, 10, 0) 

        label_style = "color: #ccc; font-weight: bold; font-size: 11pt; margin-top: 5px;"

        lbl_eng = QLabel("English Source")
        lbl_eng.setStyleSheet(label_style)
        left_editors_layout.addWidget(lbl_eng)
        
        self.english_input = QTextEdit()
        self.english_input.setStyleSheet("""
            QTextEdit {
                font-size: 14pt; padding: 10px; background-color: #2b2b2b; 
                color: #81d4fa; border: 1px solid #555; border-radius: 2px;
            }
        """)
        self.english_input.textChanged.connect(self.translate_english_to_tezhnor)
        left_editors_layout.addWidget(self.english_input, stretch=1)

        # --- UPDATED: Tezhnor Typer Header with Font Dropdown ---
        tezhnor_header_layout = QHBoxLayout()
        
        lbl_tezhnor = QLabel("Tezhnor Typer")
        lbl_tezhnor.setStyleSheet(label_style)
        tezhnor_header_layout.addWidget(lbl_tezhnor)
        
        tezhnor_header_layout.addStretch()
        
        # 1. We MUST create the combo box first and attach it to 'self'
        self.unicode_font_dropdown = QComboBox()
        
        # 2. Now we can safely add the items to it!
        self.unicode_font_dropdown.addItems(LOADED_UNICODE_FONTS)
        
        self.unicode_font_dropdown.setStyleSheet("""
            QComboBox { background-color: #333; color: white; border: 1px solid #555; border-radius: 2px; padding: 2px; font-size: 10pt; }
            QComboBox::drop-down { border: none; }
        """)
        self.unicode_font_dropdown.currentTextChanged.connect(self.change_unicode_font)
        tezhnor_header_layout.addWidget(self.unicode_font_dropdown)
        
        left_editors_layout.addLayout(tezhnor_header_layout)
        
        # Typer text edit
        self.typer_input = TyperTextEdit()
        self.typer_input.textChanged.connect(self.translate_tezhnor_to_shchezheskow)
        left_editors_layout.addWidget(self.typer_input, stretch=1)
        
        lbl_lower_tezhnor = QLabel("Lowercase Tezhnor (Drafting)")
        lbl_lower_tezhnor.setStyleSheet(label_style)
        left_editors_layout.addWidget(lbl_lower_tezhnor)
        
        self.lower_typer_input = TyperTextEdit()
        self.lower_typer_input.setReadOnly(True) # Keep it as a synchronized display
        self.lower_typer_input.setStyleSheet("""
            QTextEdit {
                font-size: 14pt; padding: 10px; background-color: #2b2b2b; 
                color: #b2ebf2; border: 1px solid #555; border-radius: 2px;
            }
        """)
        left_editors_layout.addWidget(self.lower_typer_input, stretch=1)

        # --- Shchezheskow Typer ---
        lbl_shchezheskow = QLabel("Shchezheskow Typer")
        lbl_shchezheskow.setStyleSheet(label_style)
        left_editors_layout.addWidget(lbl_shchezheskow)
        
        self.shchezheskow_input = QTextEdit()
        self.shchezheskow_input.setStyleSheet("""
            QTextEdit {
                font-size: 14pt; padding: 10px; background-color: #2b2b2b; 
                color: #ffab91; border: 1px solid #555; border-radius: 2px;
            }
        """)
        self.shchezheskow_input.textChanged.connect(lambda: self.shchezheskow_display.set_text(self.shchezheskow_input.toPlainText()))
        left_editors_layout.addWidget(self.shchezheskow_input, stretch=1)

        translator_layout.addWidget(left_editors_widget, stretch=1)

        # --- RIGHT SIDE: Displays ---
        right_displays_widget = QWidget()
        right_displays_layout = QVBoxLayout(right_displays_widget)
        right_displays_layout.setContentsMargins(10, 0, 0, 0)

        lbl_active_word = QLabel("Active Word Details")
        lbl_active_word.setStyleSheet(label_style)
        right_displays_layout.addWidget(lbl_active_word)

        self.active_word_display = QTextEdit()
        self.active_word_display.setReadOnly(True)
        self.active_word_display.setFixedHeight(80) 
        self.active_word_display.setStyleSheet("""
            QTextEdit {
                font-size: 12pt; padding: 5px; background-color: #2b2b2b; 
                color: #e0e0e0; border: 1px solid #555; border-radius: 2px;
            }
        """)
        right_displays_layout.addWidget(self.active_word_display)
        right_displays_layout.addSpacing(10)

        typer_controls_container = QVBoxLayout()
        row1_layout = QHBoxLayout()
        row2_layout = QHBoxLayout()

        slider_style = """
            QSlider::groove:horizontal { border: 1px solid #555; height: 8px; background: #333; margin: 2px 0; border-radius: 4px; }
            QSlider::handle:horizontal { background: #0277bd; border: 1px solid #0277bd; width: 18px; height: 18px; margin: -7px 0; border-radius: 9px; }
        """
        slider_label_style = "color: #bbb; font-weight: bold; font-size: 10pt;"

        self.font_dropdown = QComboBox()
        tezhnor_fonts = [k for k in FONT_PROFILES.keys() if "shchezheskow" not in k.lower()]
        self.font_dropdown.addItems(tezhnor_fonts)
        self.font_dropdown.setCurrentText("Uppercase Bold")
        self.font_dropdown.currentTextChanged.connect(self.change_font_profile)
        
        row1_layout.addWidget(QLabel("Tezhnor Font:"))
        row1_layout.addWidget(self.font_dropdown)
        row1_layout.addStretch() 
        
        size_layout = QVBoxLayout()
        self.typer_scale_label = QLabel("Size: 50%")
        self.typer_scale_label.setStyleSheet(slider_label_style)
        self.typer_scale_slider = QSlider(Qt.Horizontal)
        self.typer_scale_slider.setRange(10, 150)
        self.typer_scale_slider.setValue(50)
        self.typer_scale_slider.setStyleSheet(slider_style)
        self.typer_scale_slider.valueChanged.connect(self.update_typer_settings)
        size_layout.addWidget(self.typer_scale_label)
        size_layout.addWidget(self.typer_scale_slider)

        lh_layout = QVBoxLayout()
        self.typer_lh_label = QLabel("Line Height: 100%")
        self.typer_lh_label.setStyleSheet(slider_label_style)
        self.typer_lh_slider = QSlider(Qt.Horizontal)
        self.typer_lh_slider.setRange(50, 200)
        self.typer_lh_slider.setValue(100)
        self.typer_lh_slider.setStyleSheet(slider_style)
        self.typer_lh_slider.valueChanged.connect(self.update_typer_settings)
        lh_layout.addWidget(self.typer_lh_label)
        lh_layout.addWidget(self.typer_lh_slider)

        cs_layout = QVBoxLayout()
        self.typer_cs_label = QLabel("Char Spacing: 0")
        self.typer_cs_label.setStyleSheet(slider_label_style)
        self.typer_cs_slider = QSlider(Qt.Horizontal)
        self.typer_cs_slider.setRange(-20, 50)
        self.typer_cs_slider.setValue(1)
        self.typer_cs_slider.setStyleSheet(slider_style)
        self.typer_cs_slider.valueChanged.connect(self.update_typer_settings)
        cs_layout.addWidget(self.typer_cs_label)
        cs_layout.addWidget(self.typer_cs_slider)

        row2_layout.addLayout(size_layout)
        row2_layout.addLayout(lh_layout)
        row2_layout.addLayout(cs_layout)
        
        typer_controls_container.addLayout(row1_layout)
        typer_controls_container.addLayout(row2_layout)
        right_displays_layout.addLayout(typer_controls_container)
        
        lbl_disp_tezhnor = QLabel("Tezhnor Display")
        lbl_disp_tezhnor.setStyleSheet(label_style)
        right_displays_layout.addWidget(lbl_disp_tezhnor)
        
        self.typer_bottom = BitmapRenderer()
        self.typer_bottom.setMinimumHeight(200) 
        self.typer_input.textChanged.connect(
            lambda: self.typer_bottom.set_text(self.typer_input.toPlainText())
        )
        right_displays_layout.addWidget(self.typer_bottom, stretch=1)
        
        lbl_disp_shchezheskow = QLabel("Shchezheskow Display")
        lbl_disp_shchezheskow.setStyleSheet(label_style)
        right_displays_layout.addWidget(lbl_disp_shchezheskow)
        
        self.shchezheskow_display = BitmapRenderer()
        self.shchezheskow_display.setMinimumHeight(200)
        
        shch_prof = FONT_PROFILES["Shchezheskow Single Regular"]
        self.shchezheskow_display.font_dir = shch_prof["dir"]
        self.shchezheskow_display.base_scale = shch_prof["bitmap_base_scale"]
        self.shchezheskow_display.scale = shch_prof["bitmap_base_scale"] * 0.5 
        
        right_displays_layout.addWidget(self.shchezheskow_display, stretch=1)

        translator_layout.addWidget(right_displays_widget, stretch=1)
        
        self.top_tabs.addTab(translator_tab, "Translate")

        # ==========================================
        # 4. RENDER TAB
        # ==========================================
        render_tab = QWidget()
        render_layout = QVBoxLayout(render_tab)
        
        # --- TOP: Controls ---
        render_controls_layout = QHBoxLayout()
        
        # Bitmap Font Selector (Stacked vertically)
        font_layout = QVBoxLayout()
        self.render_font_dropdown = QComboBox()
        tezhnor_fonts = [k for k in FONT_PROFILES.keys() if "shchezheskow" not in k.lower()]
        self.render_font_dropdown.addItems(tezhnor_fonts)
        self.render_font_dropdown.setCurrentText(CURRENT_FONT_KEY)
        self.render_font_dropdown.currentTextChanged.connect(self.change_font_profile)
        
        lbl_font = QLabel("Tezhnor Font:")
        lbl_font.setStyleSheet(label_style) 
        font_layout.addWidget(lbl_font)
        font_layout.addWidget(self.render_font_dropdown)
        
        render_controls_layout.addLayout(font_layout)
        render_controls_layout.addSpacing(20)
        
        # Sliders
        size_layout = QVBoxLayout()
        self.render_scale_label = QLabel("Size: 150%")
        self.render_scale_label.setStyleSheet(slider_label_style)
        self.render_scale_slider = QSlider(Qt.Horizontal)
        self.render_scale_slider.setRange(50, 500)
        self.render_scale_slider.setValue(150)
        self.render_scale_slider.setStyleSheet(slider_style)
        self.render_scale_slider.valueChanged.connect(self.update_render_settings)
        
        size_layout.addWidget(self.render_scale_label)
        size_layout.addWidget(self.render_scale_slider)
        render_controls_layout.addLayout(size_layout)
        render_controls_layout.addSpacing(15)
        
        lh_layout = QVBoxLayout()
        self.render_lh_label = QLabel("Line Height: 100%")
        self.render_lh_label.setStyleSheet(slider_label_style)
        self.render_lh_slider = QSlider(Qt.Horizontal)
        self.render_lh_slider.setRange(50, 200)
        self.render_lh_slider.setValue(100)
        self.render_lh_slider.setStyleSheet(slider_style)
        self.render_lh_slider.valueChanged.connect(self.update_render_settings)
        
        lh_layout.addWidget(self.render_lh_label)
        lh_layout.addWidget(self.render_lh_slider)
        render_controls_layout.addLayout(lh_layout)
        render_controls_layout.addSpacing(15)
        
        cs_layout = QVBoxLayout()
        self.render_cs_label = QLabel("Char Spacing: 0")
        self.render_cs_label.setStyleSheet(slider_label_style)
        self.render_cs_slider = QSlider(Qt.Horizontal)
        self.render_cs_slider.setRange(-20, 50)
        self.render_cs_slider.setValue(1)
        self.render_cs_slider.setStyleSheet(slider_style)
        self.render_cs_slider.valueChanged.connect(self.update_render_settings)
        
        cs_layout.addWidget(self.render_cs_label)
        cs_layout.addWidget(self.render_cs_slider)
        render_controls_layout.addLayout(cs_layout)
        
        render_controls_layout.addStretch()
        
        # Export Button (Anchored to the bottom)
        self.btn_export_png = QPushButton("Render to Disk")
        self.btn_export_png.setStyleSheet("background-color: #2e7d32; color: white; font-weight: bold; padding: 6px 15px; border-radius: 4px;")
        self.btn_export_png.clicked.connect(self.export_render_to_png)
        
        render_controls_layout.addWidget(self.btn_export_png, alignment=Qt.AlignBottom)
        
        render_layout.addLayout(render_controls_layout)
        
        # --- BOTTOM: Subtabs ---
        self.render_subtabs = QTabWidget()
        
        # Tezhnor Subtab
        render_tezhnor_tab = QWidget()
        render_tezhnor_layout = QVBoxLayout(render_tezhnor_tab)
        
        self.render_tezhnor_scroll = QScrollArea()
        self.render_tezhnor_scroll.setWidgetResizable(True)
        self.render_tezhnor_display = BitmapRenderer()
        self.render_tezhnor_display.setMinimumSize(4000, 4000) 
        self.render_tezhnor_scroll.setWidget(self.render_tezhnor_display)
        
        render_tezhnor_layout.addWidget(self.render_tezhnor_scroll)
        self.render_subtabs.addTab(render_tezhnor_tab, "Tezhnor")
        
        # Shchezheskow Subtab
        render_shchezheskow_tab = QWidget()
        render_shchezheskow_layout = QVBoxLayout(render_shchezheskow_tab)
        
        self.render_shchezheskow_scroll = QScrollArea()
        self.render_shchezheskow_scroll.setWidgetResizable(True)
        self.render_shchezheskow_display = BitmapRenderer()
        self.render_shchezheskow_display.setMinimumSize(4000, 4000)
        
        self.render_shchezheskow_display.font_dir = FONT_PROFILES["Shchezheskow Single Regular"]["dir"]
        self.render_shchezheskow_display.base_scale = FONT_PROFILES["Shchezheskow Single Regular"]["bitmap_base_scale"]
        
        self.render_shchezheskow_scroll.setWidget(self.render_shchezheskow_display)
        
        render_shchezheskow_layout.addWidget(self.render_shchezheskow_scroll)
        self.render_subtabs.addTab(render_shchezheskow_tab, "Shchezheskow")
        
        render_layout.addWidget(self.render_subtabs, stretch=1)
        
        self.top_tabs.addTab(render_tab, "Render")

        # ==========================================
        # POST-SETUP OPERATIONS
        # ==========================================
        for category in self.categories:
            self.refresh_table(category)
        
        self.update_typer_settings()

    def on_dictionary_selection_changed(self, table, category):
        row = table.currentRow()
        if row >= 0:
            self.on_dictionary_row_selected(category, row)

    def on_dictionary_row_selected(self, category, row):
        if not hasattr(self, 'coord_map'):
            return
        self.selected_category = category
        self.selected_row = row
        items = self.data.get(category, [])
        if row < 0 or row >= len(items):
            self.coord_map.clear_point()
            self.coord_label.setReadOnly(True)
            self.coord_label.setText("")
            return
        entry = items[row]
        coords = entry.get("c")
        if isinstance(coords, (list, tuple)) and len(coords) >= 2:
            try:
                x = int(coords[0])
                y = int(coords[1])
                self.coord_map.set_point(x, y)
                self.coord_label.setReadOnly(True)
                self.coord_label.setText(f"[:{coords[0]}::{coords[1]}:]")
                return
            except (ValueError, TypeError):
                pass
        self.coord_map.clear_point()
        self.coord_label.setReadOnly(True)
        self.coord_label.setText("")

    def on_dictionary_item_changed(self, item, category):
        col = item.column()
        row = item.row()
        key_map = {0: "t", 1: "e", 2: "n"}
        key = key_map.get(col)
        if not key:
            return
        items = self.data.get(category, [])
        if 0 <= row < len(items):
            items[row][key] = item.text().strip()
            self.save_data()

    def _format_coord(self, val):
        return f"-{abs(val):05d}" if val < 0 else f"{val:05d}"

    def on_coordinate_dragged(self, x, y):
        if hasattr(self, 'coord_label'):
            self.coord_label.setReadOnly(True)
            self.coord_label.setText(f"[:{self._format_coord(x)}::{self._format_coord(y)}:]")

    def on_coordinate_drag_finished(self, x, y):
        category = getattr(self, "selected_category", None)
        row = getattr(self, "selected_row", -1)
        if category is None or row < 0:
            return
        items = self.data.get(category, [])
        if row >= len(items):
            return
        x_str = self._format_coord(x)
        y_str = self._format_coord(y)
        items[row]["c"] = [x_str, y_str]
        self.save_data()
        if hasattr(self, 'coord_label'):
            self.coord_label.setText(f"[:{x_str}::{y_str}:]")

    def save_coordinate_edit(self, text):
        category = getattr(self, "selected_category", None)
        row = getattr(self, "selected_row", -1)
        if category is None or row < 0:
            return
        items = self.data.get(category, [])
        if row >= len(items):
            return

        cleaned = text.strip()
        if cleaned.startswith("[:") and cleaned.endswith(":]"):
            cleaned = cleaned[2:-2].strip()
        match = re.fullmatch(r'(-?\d{1,5})(?:,\s*|\s+|::?)(-?\d{1,5})', cleaned)
        if match:
            x_str, y_str = match.group(1), match.group(2)
            x = int(x_str)
            y = int(y_str)
            if CoordinateMapWidget.MIN_VAL <= x <= CoordinateMapWidget.MAX_VAL and CoordinateMapWidget.MIN_VAL <= y <= CoordinateMapWidget.MAX_VAL:
                x_str = f"-{abs(x):05d}" if x < 0 else f"{x:05d}"
                y_str = f"-{abs(y):05d}" if y < 0 else f"{y:05d}"
                items[row]["c"] = [x_str, y_str]
                self.save_data()
                self.coord_map.set_point(x, y)
                self.coord_label.setText(f"[:{x_str}::{y_str}:]")
                return

        # Restore previous valid display if invalid input
        self.on_dictionary_row_selected(category, row)

    def show_table_context_menu(self, pos, table, category):
        row = table.rowAt(pos.y())
        col = table.columnAt(pos.x())
        
        if row < 0 or col < 0 or col == 3:
            return

        item_data = self.data[category][row]
        text_to_copy = ""
        
        if col == 0:
            text_to_copy = item_data.get('t', '')
        elif col == 1:
            text_to_copy = item_data.get('e', '')
        elif col == 2:
            text_to_copy = item_data.get('n', '')

        if not text_to_copy:
            return

        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background-color: #333; color: white; border: 1px solid #555; }
            QMenu::item:selected { background-color: #0277bd; }
        """)
        copy_action = menu.addAction("Copy")
        
        action = menu.exec(table.viewport().mapToGlobal(pos))
        
        if action == copy_action:
            QApplication.clipboard().setText(text_to_copy)

    def create_keyboard(self):
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(4)
        KEY_STYLE = "QPushButton {{ background-color: #444; color: {color}; border: 1px solid #555; border-radius: 5px; }} QPushButton:hover {{ background-color: #555; border-color: #777; }} QPushButton:pressed {{ background-color: #222; border-color: #333; }}"
        for row_data in KEYBOARD_LAYOUT:
            row = QHBoxLayout()
            row.setSpacing(4)
            row.addStretch() 
            for key_id, label in row_data:
                btn = QPushButton(label)
                btn.setFixedSize(45, 45)
                btn.setFont(QFont("Arial", 14))
                btn.clicked.connect(lambda ch=False, k=key_id, l=label: self.handle_keypress(k, l))
                text_color = "#ffab91" if label in VOWELS else "#81d4fa"
                btn.setStyleSheet(KEY_STYLE.format(color=text_color))
                row.addWidget(btn)
            row.addStretch()
            layout.addLayout(row)
        
        ctrl_row = QHBoxLayout()
        ctrl_row.addStretch()

        CTRL_STYLE = "QPushButton { background-color: #333; color: white; border: 1px solid #555; border-radius: 5px; } QPushButton:hover { background-color: #444; border-color: #777; } QPushButton:pressed { background-color: #222; border-color: #111; }"
        space_btn = QPushButton("Space")
        space_btn.setFixedSize(150, 45)
        space_btn.setStyleSheet(CTRL_STYLE)
        space_btn.clicked.connect(lambda: self.input_conlang.insertPlainText(" "))
        ctrl_row.addWidget(space_btn)
        
        back_btn = QPushButton("⌫")
        back_btn.setFixedSize(60, 45)
        back_btn.setStyleSheet(CTRL_STYLE)
        back_btn.clicked.connect(self.backspace)
        ctrl_row.addWidget(back_btn)
        
        ctrl_row.addStretch()
        layout.addLayout(ctrl_row)
        return container

    def update_slider_label(self, value):
        self.syllable_label.setText(f"Syllables: {value}")

    def handle_keypress(self, key_id, default_char, target=None):
        if target is None:
            target = self.input_conlang

        prev_char = target.get_prev_char()
        
        if prev_char:
            for combo_key, combo_val in COMBO_MAP.items():
                if combo_key.endswith(key_id) and len(combo_key) == 2:
                    prefix_key = combo_key[0] 
                    
                    if prefix_key in self.key_to_lore:
                        expected_lore_prefix = self.key_to_lore[prefix_key]
                        
                        if prev_char == expected_lore_prefix:
                            target.backspace()
                            target.insert(combo_val)
                            target.setFocus()
                            return

        target.insert(default_char)
        target.setFocus()

    def backspace(self):
        self.input_conlang.backspace()
        self.input_conlang.setFocus()

    def run_generator(self):
        syl_count = self.syllable_slider.value()
        word, structure, pron = WordGenerator.generate_word(num_syllables=syl_count)
        
        self.gen_result_display.setText(word)
        self.gen_structure_display.setText(structure)
        self.gen_pron_display.setText(pron)
        self.input_conlang.setText(word)

    def add_entry(self):
        conlang = self.input_conlang.text().strip()
        english = self.input_english.text().strip()
        notes = self.input_notes.text().strip()
        
        if not conlang or not english:
            QMessageBox.warning(self, "Missing Info", "Need word and definition.")
            return

        conflicts = []
        new_c_words = set(w.strip() for w in conlang.lower().split() if w.strip())
        new_e_clean = english.lower().replace('/', ' ')
        new_e_words = set(w.strip() for w in new_e_clean.split() if w.strip())

        for category in self.categories:
            for item in self.data[category]:
                existing_conlang = item.get("t", "").strip().lower()
                existing_english = item.get("e", "").strip().lower()

                ex_c_words = set(w.strip() for w in existing_conlang.split() if w.strip())
                ex_e_clean = existing_english.replace('/', ' ')
                ex_e_words = set(w.strip() for w in ex_e_clean.split() if w.strip())

                conlang_conflict = bool(new_c_words.intersection(ex_c_words))
                english_conflict = bool(new_e_words.intersection(ex_e_words))

                if conlang_conflict or english_conflict:
                    c_word = item.get("t", "")
                    e_word = item.get("e", "")
                    conflicts.append(f"• <b>{c_word}</b> <i>({e_word})</i>")

        if conflicts:
            dialog = QDialog(self)
            dialog.setWindowTitle("Possible Conflicts Found")
            dialog.setMinimumSize(400, 300)
            layout = QVBoxLayout(dialog)

            warning_label = QLabel("The following exact whole words already exist in your dictionary:")
            warning_label.setStyleSheet("color: #ffab91; font-weight: bold; font-size: 12pt;")
            layout.addWidget(warning_label)

            browser = QTextBrowser()
            browser.setHtml("<br>".join(conflicts))
            browser.setStyleSheet("background-color: #2b2b2b; color: white; font-size: 14pt; border: 1px solid #555; padding: 5px;")
            layout.addWidget(browser)

            btn_layout = QHBoxLayout()
            btn_cancel = QPushButton("Cancel")
            btn_cancel.setStyleSheet("background-color: #555; color: white; font-weight: bold; padding: 8px; border-radius: 4px;")
            btn_cancel.clicked.connect(dialog.reject)
            
            btn_continue = QPushButton("Continue (Add Anyway)")
            btn_continue.setStyleSheet("background-color: #d32f2f; color: white; font-weight: bold; padding: 8px; border-radius: 4px;")
            btn_continue.clicked.connect(dialog.accept)

            btn_layout.addWidget(btn_cancel)
            btn_layout.addWidget(btn_continue)
            layout.addLayout(btn_layout)

            if dialog.exec() != QDialog.Accepted:
                return  

        cat = self.categories[self.tabs.currentIndex()]
        self.data[cat].append({ "t": conlang, "e": english, "n": notes })
        self.save_data()
        self.refresh_table(cat)
        
        self.input_conlang.clear()
        self.input_english.clear()
        self.input_notes.clear()
        self.input_conlang.setFocus() 
        self.gen_result_display.setText("...")
        self.gen_structure_display.setText("")
        self.gen_pron_display.setText("")
    
    def delete_entry(self, category, index):
        if index < 0 or index >= len(self.data[category]):
            return
        del self.data[category][index]
        self.save_data()
        self.refresh_table(category)

    def refresh_table(self, category):
        table = self.tables[category]
        items = self.data[category]
        table.blockSignals(True)
        table.setRowCount(0)
        self.stats_label.setText(f"Total Words: {sum(len(v) for v in self.data.values())}")
        
        for r, item in enumerate(items):
            table.insertRow(r)
            lore_word_raw = item.get('t', '')
            word_item = QTableWidgetItem(lore_word_raw)
            word_item.setFont(QFont("Noto Sans", 10))
            table.setItem(r, 0, word_item)
            
            english_item = QTableWidgetItem(item.get('e', ''))
            english_item.setFont(QFont("Arial", 11))
            table.setItem(r, 1, english_item)
            
            notes_item = QTableWidgetItem(item.get('n', ''))
            notes_item.setFont(QFont("Arial", 11))
            table.setItem(r, 2, notes_item)

            del_btn = QPushButton("x")
            del_btn.setFixedSize(24, 24)
            del_btn.setStyleSheet("""
                QPushButton { background-color: #d32f2f; color: white; font-weight: bold; border: none; border-radius: 12px; padding-bottom: 2px; }
                QPushButton:hover { background-color: #b71c1c; }
            """)
            del_btn.clicked.connect(lambda checked=False, c=category, i=r: self.delete_entry(c, i))
            
            container = QWidget()
            layout = QHBoxLayout(container)
            layout.setContentsMargins(0,0,0,0)
            layout.setAlignment(Qt.AlignCenter)
            layout.addWidget(del_btn)
            table.setCellWidget(r, 3, container)
        table.blockSignals(False)

    def change_unicode_font(self, font_name):
        self.update_typer_settings(new_font=font_name)

    def update_typer_settings(self, *args, new_font=None):
        size_val = self.typer_scale_slider.value()
        lh_val = self.typer_lh_slider.value()
        cs_val = self.typer_cs_slider.value()

        self.typer_scale_label.setText(f"Size: {size_val}%")
        self.typer_lh_label.setText(f"Line Height: {lh_val}%")
        self.typer_cs_label.setText(f"Char Spacing: {cs_val}")

        scale_factor = size_val / 100.0
        lh_factor = lh_val / 100.0

        if new_font is not None:
            ff_name = new_font
        else:
            ff_name = self.unicode_font_dropdown.currentText()
            
        self.typer_input.update_font_settings(scale_factor, lh_factor, cs_val, ff_name)
        
        if hasattr(self, 'lower_typer_input'):
            self.lower_typer_input.update_font_settings(scale_factor, lh_factor, cs_val, ff_name)
            
        self.typer_bottom.update_settings(scale_factor, lh_factor, cs_val)
        
        if hasattr(self, 'shchezheskow_display'):
            self.shchezheskow_display.update_settings(scale_factor, lh_factor, cs_val)

    def update_render_settings(self):
        if not hasattr(self, 'render_scale_slider'):
            return
            
        size_val = self.render_scale_slider.value()
        lh_val = self.render_lh_slider.value()
        cs_val = self.render_cs_slider.value()

        self.render_scale_label.setText(f"Size: {size_val}%")
        self.render_lh_label.setText(f"Line Height: {lh_val}%")
        self.render_cs_label.setText(f"Char Spacing: {cs_val}")

        scale_factor = size_val / 100.0
        lh_factor = lh_val / 100.0

        if hasattr(self, 'render_tezhnor_display'):
            self.render_tezhnor_display.update_settings(scale_factor, lh_factor, cs_val)
            
        if hasattr(self, 'render_shchezheskow_display'):
            self.render_shchezheskow_display.update_settings(scale_factor, lh_factor, cs_val)

    def export_render_to_png(self):
        # Determine whether Tezhnor or Shchezheskow tab is currently active
        is_shchezheskow = self.render_subtabs.currentIndex() == 1
        target_display = self.render_shchezheskow_display if is_shchezheskow else self.render_tezhnor_display
        default_name = "shchezheskow_render.png" if is_shchezheskow else "tezhnor_render.png"
            
        if not target_display.text_to_render.strip():
            QMessageBox.warning(self, "Empty Render", "There is no text to render!")
            return
            
        file_path, _ = QFileDialog.getSaveFileName(self, "Render to Disk", default_name, "PNG Images (*.png)")
        
        if file_path:
            # Trigger the off-screen generation
            pixmap = target_display.export_to_pixmap()
            pixmap.save(file_path, "PNG")
    
    def change_font_profile(self, font_name):
        global CURRENT_FONT_KEY
        CURRENT_FONT_KEY = font_name
        profile = FONT_PROFILES[font_name]
        
        # Synchronize both dropdown selectors without infinite loop signals
        if hasattr(self, 'font_dropdown'):
            self.font_dropdown.blockSignals(True)
            self.font_dropdown.setCurrentText(font_name)
            self.font_dropdown.blockSignals(False)
            
        if hasattr(self, 'render_font_dropdown'):
            self.render_font_dropdown.blockSignals(True)
            self.render_font_dropdown.setCurrentText(font_name)
            self.render_font_dropdown.blockSignals(False)

        # Update Translator Tab Display
        self.typer_bottom.font_dir = profile["dir"]
        self.update_typer_settings()
        self.typer_bottom.set_text(self.typer_input.toPlainText())
        
        # Update Render Tab Display
        if hasattr(self, 'render_tezhnor_display'):
            self.render_tezhnor_display.font_dir = profile["dir"]
            self.update_render_settings()
            self.render_tezhnor_display.set_text(self.typer_input.toPlainText())

    def translate_english_to_tezhnor(self):
        eng_to_lore = {}
        for category in self.categories:
            for item in self.data[category]:
                eng_definitions = item.get("e", "").strip().lower()
                conlang_word = item.get("t", "").strip()
                coords = item.get("c")

                if eng_definitions and conlang_word:
                    for sub_word in eng_definitions.split('/'):
                        clean_eng_word = sub_word.strip()
                        if clean_eng_word:
                            if clean_eng_word not in eng_to_lore:
                                eng_to_lore[clean_eng_word] = []
                            entry_pair = (conlang_word, coords)
                            if entry_pair not in eng_to_lore[clean_eng_word]:
                                eng_to_lore[clean_eng_word].append(entry_pair)

        ending_map = self._build_word_ending_map()
        sorted_suffixes = sorted(ending_map.keys(), key=len, reverse=True)

        IGNORED_WORDS = {"a", "an", "the"}

        english_text = self.english_input.toPlainText()
        current_tezhnor_text = self.typer_input.toPlainText()

        eng_tokens = [t for t in re.split(SYMBOL_REGEX_PATTERN, english_text) if t]
        tezhnor_tokens = [t for t in re.split(SYMBOL_REGEX_PATTERN, current_tezhnor_text) if t]

        tezhnor_words = [
            t for t in tezhnor_tokens
            if not t.isspace() and t != "<---->" and t not in TYPER_CHAR_TO_SYMBOL_NAME
        ]

        translated_tokens = []
        word_index = 0

        for token in eng_tokens:
            if token == "<---->":
                translated_tokens.append("<---->")
                continue

            if token.isspace():
                translated_tokens.append(token)
                continue

            if token in TYPER_CHAR_TO_SYMBOL_NAME:
                translated_tokens.append(token)
                continue

            word = token.lower()

            if word in IGNORED_WORDS:
                continue

            options = []
            stem, suffixes = self._split_word_and_suffixes(word, eng_to_lore, sorted_suffixes)

            if stem is not None:
                for cw, coords in eng_to_lore[stem]:
                    if suffixes:
                        quad = self._get_quadrant(coords)
                        aligned_endings = "".join(
                            ending_map[s].get(quad, "") for s in suffixes
                        )
                        full_word = cw + aligned_endings
                    else:
                        full_word = cw

                    if full_word not in options:
                        options.append(full_word)

            if options:
                if word_index < len(tezhnor_words) and tezhnor_words[word_index] in options:
                    chosen_word = tezhnor_words[word_index]
                else:
                    chosen_word = "/".join(options)
                translated_tokens.append(chosen_word)
            else:
                translated_tokens.append("<---->")

            word_index += 1

        translated_text = "".join(translated_tokens)
        translated_text = re.sub(r'[ \t]+', ' ', translated_text).strip()

        # Update Uppercase Typer
        self.typer_input.blockSignals(True)
        self.typer_input.setText(translated_text)
        self.typer_input.apply_block_formatting()
        self.typer_input.blockSignals(False)

        # Update Bitmap Displays
        display_text = self.typer_input.toPlainText().replace("<---->", "[]")
        self.typer_bottom.set_text(display_text)

        if hasattr(self, 'translate_tezhnor_to_shchezheskow'):
            self.translate_tezhnor_to_shchezheskow()

        if hasattr(self, 'update_active_word_panel'):
            self.update_active_word_panel()

        if hasattr(self, 'render_tezhnor_display'):
            self.render_tezhnor_display.set_text(display_text)

    def translate_tezhnor_to_shchezheskow(self):
        tezhnor_text = self.typer_input.toPlainText()
        
        if hasattr(self, 'lower_typer_input'):
            self.lower_typer_input.blockSignals(True)
            lower_text = self.to_tezhnor_lowercase(tezhnor_text)
            self.lower_typer_input.setText(lower_text)
            self.lower_typer_input.apply_block_formatting()
            self.lower_typer_input.blockSignals(False)

        self.shchezheskow_input.blockSignals(True)
        tokens = [t for t in re.split(SYMBOL_REGEX_PATTERN, tezhnor_text) if t]
        
        translated_tokens = []
        
        for token in tokens:
            if token == "<---->":
                translated_tokens.append(token)
                continue
                
            if token.isspace() or token in TYPER_CHAR_TO_SYMBOL_NAME:
                translated_tokens.append(token)
                continue
                
            consonants_only = [char for char in token if char not in VOWELS]
            shchezheskow_output = [CONSONANT_TO_SHCHEZHESKOW.get(c, c) for c in consonants_only]
            translated_tokens.append("·".join(shchezheskow_output))

        self.shchezheskow_input.setPlainText("".join(translated_tokens))
        self.shchezheskow_input.blockSignals(False)
        
        display_text = self.shchezheskow_input.toPlainText().replace("<---->", "[]")
        self.shchezheskow_display.set_text(display_text)
        
        if hasattr(self, 'update_active_word_panel'):
            self.update_active_word_panel()

        if hasattr(self, 'render_shchezheskow_display'):
            self.render_shchezheskow_display.set_text(display_text)

    def find_dictionary_entry(self, tezhnor_word):
        if isinstance(self.data, dict):
            for category_list in self.data.values():
                for entry in category_list:
                    if entry.get("t") == tezhnor_word:
                        return entry
                        
        elif isinstance(self.data, list):
            for entry in self.data:
                if entry.get("t") == tezhnor_word:
                    return entry
                    
        return None

    def update_active_word_panel(self):
        active_tezhnor_words = []
        
        def get_word_near_cursor(text_edit):
            pos = text_edit.textCursor().position()
            text = text_edit.toPlainText()
            
            tokens = re.split(SYMBOL_REGEX_PATTERN, text)
            
            current_idx = 0
            last_valid_word = None
            
            for token in tokens:
                start_idx = current_idx
                end_idx = current_idx + len(token)
                
                is_word = bool(token.strip()) and token not in TYPER_CHAR_TO_SYMBOL_NAME and token != "<---->"
                
                if is_word:
                    last_valid_word = token
                    
                if start_idx <= pos <= end_idx:
                    if is_word:
                        return token
                    else:
                        return last_valid_word
                        
                current_idx = end_idx
                
            return last_valid_word

        if hasattr(self, 'english_input') and self.english_input.hasFocus():
            eng_word = get_word_near_cursor(self.english_input)
            if eng_word:
                eng_word = eng_word.lower()
                for category in self.categories:
                    for item in self.data[category]:
                        eng_defs = item.get("e", "").strip().lower()
                        conlang_word = item.get("t", "").strip()
                        if eng_defs and conlang_word:
                            for sub_word in eng_defs.split('/'):
                                if sub_word.strip() == eng_word and conlang_word not in active_tezhnor_words:
                                    active_tezhnor_words.append(conlang_word)
        else:
            tezhnor_word = get_word_near_cursor(self.typer_input)
            if tezhnor_word:
                active_tezhnor_words = [w for w in tezhnor_word.split('/') if w]

        if not active_tezhnor_words:
            self.active_word_display.setHtml("<i>No active word...</i>")
            return
            
        html_output = ""
        for opt in active_tezhnor_words:
            entry = self.find_dictionary_entry(opt)
            if entry:
                def_text = entry.get("e", entry.get("definition", "Unknown Definition"))
                notes_text = entry.get("n", "")
                notes_html = f" <span style='color:#888;'>({notes_text})</span>" if notes_text else ""
                html_output += f"<b style='color:#81d4fa;'>{opt}</b>: {def_text}{notes_html}<br>"
            else:
                html_output += f"<b style='color:#81d4fa;'>{opt}</b>: <i>Not found in dictionary</i><br>"
                
        self.active_word_display.setHtml(html_output)

    def to_tezhnor_lowercase(self, text):
        result = ""
        for char in text:
            if char in TEZHNOR_LOWERCASE_MAP:
                result += TEZHNOR_LOWERCASE_MAP[char]
            else:
                result += char.lower()
        return result
    
    def _get_quadrant(self, coords):
        """Returns (is_x_positive, is_y_positive) from a [x, y] coord pair, or None."""
        if not isinstance(coords, (list, tuple)) or len(coords) < 2:
            return None
        try:
            x = int(coords[0])
            y = int(coords[1])
            return (x >= 0, y >= 0)
        except (ValueError, TypeError):
            return None

    def _build_word_ending_map(self):
        """
        Builds a lookup: { english_suffix: { (x>=0, y>=0): tezhnor_ending } }
        from 'referential word ending sets' and 'referential word endings'.
        """
        source = self.data
        if "referential word ending sets" not in source and os.path.exists("operators.json"):
            try:
                with open("operators.json", "r", encoding="utf-8") as f:
                    source = json.load(f)
            except Exception:
                return {}

        # Map each individual Tezhnor ending to its quadrant via its "c" alignment
        ending_quadrants = {}
        for item in source.get("referential word endings", []):
            t_ending = item.get("t", "").strip()
            quad = self._get_quadrant(item.get("c"))
            if t_ending and quad is not None:
                ending_quadrants[t_ending] = quad

        # Fallback slot order if an individual ending isn't in "referential word endings"
        slot_order = [(False, True), (False, False), (True, True), (True, False)]

        ending_map = {}
        for item in source.get("referential word ending sets", []):
            eng_suffixes = item.get("e", "").strip().lower()
            t_options = [opt.strip() for opt in item.get("t", "").split("/") if opt.strip()]
            if not eng_suffixes or not t_options:
                continue

            quad_to_ending = {}
            for idx, t_opt in enumerate(t_options):
                quad = ending_quadrants.get(t_opt)
                if quad is None and idx < len(slot_order):
                    quad = slot_order[idx]
                if quad is not None:
                    quad_to_ending[quad] = t_opt

            for suffix in eng_suffixes.split("/"):
                clean_suffix = suffix.strip()
                if clean_suffix:
                    ending_map[clean_suffix] = quad_to_ending

        return ending_map

    def _split_word_and_suffixes(self, word, eng_to_lore, sorted_suffixes):
        """
        Recursively strips stacked suffixes from the end of `word` until a
        dictionary root is found. Returns (stem, [suffix1, suffix2, ...]) or (None, []).
        """
        if word in eng_to_lore:
            return word, []

        for suffix in sorted_suffixes:
            if word.endswith(suffix) and len(word) > len(suffix):
                stem, prev_suffixes = self._split_word_and_suffixes(
                    word[:-len(suffix)], eng_to_lore, sorted_suffixes
                )
                if stem is not None:
                    return stem, prev_suffixes + [suffix]

        return None, []

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = Wordforge()
    window.show()
    sys.exit(app.exec())