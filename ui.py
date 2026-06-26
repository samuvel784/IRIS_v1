from __future__ import annotations

import math
import os

os.environ["QT_LOGGING_RULES"] = "qt.text.font.db=false"

import platform
import random
import sys
import asyncio
import threading
import time
from collections import deque
from pathlib import Path

from PyQt6.QtCore import (
    QPoint, QPointF, QRectF, Qt, QTimer, pyqtSignal,
)
from PyQt6.QtGui import (
    QBrush, QColor, QFont, QIcon, QKeySequence, QPainter, QPainterPath,
    QPen, QPixmap, QRadialGradient, QShortcut, QRegion,
)
from PyQt6.QtWidgets import (
    QApplication, QFileDialog, QGraphicsDropShadowEffect, QHBoxLayout,
    QLabel, QLineEdit, QMainWindow, QMenu, QPlainTextEdit,
    QListWidget, QListWidgetItem, QProgressBar, QPushButton,
    QSizePolicy, QSystemTrayIcon, QTextBrowser, QVBoxLayout,
    QWidget, QFrame,
)


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


BASE_DIR   = _base_dir()
CONFIG_DIR = BASE_DIR / "config"

_DEFAULT_W, _DEFAULT_H = 1366, 768
_MIN_W,     _MIN_H     = 980, 580

_OS = platform.system()


class C:
    BG        = "#020814"
    BG2       = "#040B1A"
    PANEL     = "#030D1A"
    BORDER    = "#00BFFF"
    PRI       = "#00BFFF"
    PRI2      = "#00E5FF"
    GLOW      = "#66FFFF"
    PRI_DIM   = "#0077AA"
    PRI_GHO   = "#001A2E"
    TEXT      = "#D0EEFF"
    TEXT_DIM  = "#3A8A9A"
    TEXT_MED  = "#5AB8CC"
    WHITE     = "#E0F4FF"
    ACC       = "#FF6B00"
    ACC2      = "#FFCC00"
    GREEN     = "#00FF88"
    RED       = "#FF3355"
    MUTED_C   = "#FF3366"
    DARK      = "#020A12"
    DARK_METAL= "#0A151F"
    METAL_SEG = "#0D1A26"


def qcol(h: str, a: int = 255) -> QColor:
    c = QColor(h); c.setAlpha(a); return c


def _fmt_size(size: int) -> str:
    if   size < 1024:    return f"{size} B"
    elif size < 1024**2: return f"{size/1024:.1f} KB"
    elif size < 1024**3: return f"{size/1024**2:.1f} MB"
    else:                return f"{size/1024**3:.1f} GB"


class ArcReactor(QWidget):
    state_changed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(300, 300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.muted    = False
        self.speaking = False
        self.state    = "INITIALISING"

        self._tick        = 0
        self._ring_angles = [0.0, 120.0, 240.0, 60.0, 180.0]
        self._scan_angle  = 0.0
        self._pulse       = 0.0
        self._glow_intensity = 0.5
        self._target_glow    = 0.5
        self._particles: list[list[float]] = []

        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._step)
        self._tmr.start(16)

    def _step(self):
        self._tick += 1
        t = self._tick

        speeds = [
            0.4, -0.25, 0.7, -0.5, 0.3
        ]
        if self.speaking:
            speeds = [s * 2.5 for s in speeds]

        for i, spd in enumerate(speeds):
            self._ring_angles[i] = (self._ring_angles[i] + spd) % 360

        self._scan_angle = (self._scan_angle + (2.5 if self.speaking else 1.0)) % 360

        if self.speaking:
            self._target_glow = 1.0
        elif self.muted:
            self._target_glow = 0.35
        elif self.state == "THINKING":
            self._target_glow = 0.85 + math.sin(t * 0.04) * 0.15
        else:
            self._target_glow = 0.70 + math.sin(t * 0.025) * 0.15

        self._glow_intensity += (self._target_glow - self._glow_intensity) * 0.08

        self._pulse = math.sin(t * 0.035) * 0.08 + 1.0

        fw = min(self.width(), self.height())
        if self.speaking and random.random() < 0.3:
            cx, cy = self.width() / 2, self.height() / 2
            ang = random.uniform(0, 2 * math.pi)
            r_s = fw * 0.35
            self._particles.append([
                cx + math.cos(ang) * r_s, cy + math.sin(ang) * r_s,
                math.cos(ang) * random.uniform(0.5, 1.8),
                math.sin(ang) * random.uniform(0.5, 1.8) - 0.3, 1.0,
            ])
        self._particles = [
            [p[0]+p[2], p[1]+p[3], p[2]*0.97, p[3]*0.97, p[4]-0.025]
            for p in self._particles if p[4] > 0
        ]

        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        W, H = self.width(), self.height()
        cx, cy = W / 2, H / 2
        fw = min(W, H)
        g = self._glow_intensity
        c_pri = lambda a: qcol(C.PRI if not self.muted else C.MUTED_C, a)

        self._draw_bg(p, W, H)

        self._draw_circuit_traces(p, cx, cy, fw, g)

        # Layer 5 — Outer rings (backmost)
        self._draw_outer_rings(p, cx, cy, fw, g)

        # Layer 4 — Mechanical ring
        self._draw_mechanical_ring(p, cx, cy, fw, g)

        # Layer 3 — Inner energy ring
        self._draw_inner_ring(p, cx, cy, fw, g)

        # Layer 1 — Center sphere (topmost)
        self._draw_center_sphere(p, cx, cy, fw, g)

        # Particles
        for pt in self._particles:
            a = max(0, min(255, int(pt[4] * 255 * g)))
            col = c_pri(a)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(col))
            p.drawEllipse(QPointF(pt[0], pt[1]), 2.0, 2.0)

        # State text
        self._draw_state_text(p, W, H, fw, cy)

    def _draw_bg(self, p, W, H):
        p.fillRect(self.rect(), Qt.GlobalColor.transparent)

    def _draw_circuit_traces(self, p, cx, cy, fw, g):
        base_alpha = int(80 * g)
        p.setPen(QPen(qcol(C.PRI, base_alpha), 1))

        # Left circuit traces
        for i in range(-2, 3):
            y = cy + i * 40
            if abs(i) == 2:
                y += 15 if i > 0 else -15
            x_start = cx - fw * 0.48
            x_end   = cx - fw * 0.38
            p.drawLine(QPointF(x_start, y), QPointF(x_end, y))
            p.setBrush(QBrush(qcol(C.GLOW, int(120 * g))))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(x_end, y), 2.0, 2.0)
            # vertical branch
            if i == 0:
                p.setPen(QPen(qcol(C.PRI, base_alpha), 1))
                p.drawLine(QPointF(x_end, y), QPointF(x_end - 8, y - 20))

        p.setPen(QPen(qcol(C.PRI, base_alpha), 1))
        # Right circuit traces
        for i in range(-2, 3):
            y = cy + i * 40
            if abs(i) == 2:
                y += 15 if i > 0 else -15
            x_start = cx + fw * 0.38
            x_end   = cx + fw * 0.48
            p.drawLine(QPointF(x_start, y), QPointF(x_end, y))
            p.setBrush(QBrush(qcol(C.GLOW, int(120 * g))))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(x_start, y), 2.0, 2.0)
            if i == 0:
                p.setPen(QPen(qcol(C.PRI, base_alpha), 1))
                p.drawLine(QPointF(x_start, y), QPointF(x_start + 8, y - 20))

    def _draw_outer_rings(self, p, cx, cy, fw, g):
        rings = [(0.44, 0.5, 0), (0.47, 0.5, 1), (0.50, 0.5, 2), (0.53, 0.5, 3), (0.56, 0.5, 4)]
        for r_frac, w, idx in rings:
            rr = fw * r_frac
            a = int(90 * g * (1.0 - idx * 0.08))
            col = qcol(C.PRI, a) if not self.muted else qcol(C.MUTED_C, a)
            p.setPen(QPen(col, w))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(cx - rr, cy - rr, rr * 2, rr * 2))

            offset = self._ring_angles[idx] if idx < len(self._ring_angles) else 0
            for n in range(8):
                n_angle = offset + n * 45
                rad = math.radians(n_angle)
                nx = cx + rr * math.cos(rad)
                ny = cy - rr * math.sin(rad)
                na = int(230 * g)
                node_col = qcol(C.GLOW, na) if not self.muted else qcol(C.MUTED_C, na)
                p.setBrush(QBrush(node_col))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(nx, ny), 2.5, 2.5)

    def _draw_mechanical_ring(self, p, cx, cy, fw, g):
        mr = fw * 0.36
        seg_count = 14
        seg_angle = 360 / seg_count
        offset = self._ring_angles[0]

        for i in range(seg_count):
            start = offset + i * seg_angle
            path = QPainterPath()
            path.arcMoveTo(QRectF(cx - mr, cy - mr, mr * 2, mr * 2), start)
            path.arcTo(QRectF(cx - mr, cy - mr, mr * 2, mr * 2), start, seg_angle * 0.65)
            path.closeSubpath()
            alpha = int(230 * g * (0.5 + 0.5 * math.sin(i * 1.2 + self._tick * 0.02)))
            p.setBrush(QBrush(qcol(C.DARK_METAL, alpha)))
            p.setPen(QPen(qcol(C.PRI_DIM, int(120 * g)), 0.5))
            p.drawPath(path)

        # Inner glow ring on mechanical
        inner_r = fw * 0.33
        for i in range(3):
            a = int(50 * g * (1.0 - i * 0.3))
            p.setPen(QPen(qcol(C.PRI, a), 0.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(cx - inner_r + i*3, cy - inner_r + i*3,
                                 (inner_r - i*3) * 2, (inner_r - i*3) * 2))

    def _draw_inner_ring(self, p, cx, cy, fw, g):
        ir = fw * 0.26
        base = self._ring_angles[2]
        segments = 10
        seg_len = 25
        gap = 11

        for i in range(segments):
            angle = base + i * (seg_len + gap)
            a = int(255 * g)
            col = qcol(C.PRI2 if not self.muted else C.MUTED_C, a)
            p.setPen(QPen(col, 2.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            rect = QRectF(cx - ir, cy - ir, ir * 2, ir * 2)
            p.drawArc(rect, int(angle * 16), int(seg_len * 16))

        # Second counter-rotating ring
        ir2 = fw * 0.24
        base2 = self._ring_angles[3]
        for i in range(8):
            angle = base2 + i * 45
            a = int(160 * g)
            col = qcol(C.PRI, a) if not self.muted else qcol(C.MUTED_C, a)
            p.setPen(QPen(col, 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            rect = QRectF(cx - ir2, cy - ir2, ir2 * 2, ir2 * 2)
            p.drawArc(rect, int(angle * 16), int(20 * 16))

    def _draw_center_sphere(self, p, cx, cy, fw, g):
        r = fw * 0.10 * self._pulse

        grad = QRadialGradient(cx, cy, r)
        grad.setColorAt(0.0, qcol("#FFFFFF", 255))
        grad.setColorAt(0.2, qcol("#CCF8FF", 255))
        grad.setColorAt(0.5, qcol(C.PRI2, int(220 * g)))
        grad.setColorAt(0.8, qcol(C.PRI, int(160 * g)))
        grad.setColorAt(1.0, qcol(C.PRI_DIM, int(50 * g)))

        p.setBrush(QBrush(grad))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))

        # Bloom
        bloom_r = r * 4
        bloom = QRadialGradient(cx, cy, bloom_r)
        bloom.setColorAt(0.0, qcol(C.GLOW if not self.muted else C.MUTED_C, int(100 * g)))
        bloom.setColorAt(0.3, qcol(C.GLOW if not self.muted else C.MUTED_C, int(35 * g)))
        bloom.setColorAt(1.0, qcol(C.GLOW, 0))
        p.setBrush(QBrush(bloom))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(cx - bloom_r, cy - bloom_r, bloom_r * 2, bloom_r * 2))

        # Core highlight
        hr = r * 0.35
        highlight = QRadialGradient(cx - r * 0.2, cy - r * 0.2, hr)
        highlight.setColorAt(0.0, qcol("#FFFFFF", 255))
        highlight.setColorAt(1.0, qcol("#FFFFFF", 0))
        p.setBrush(QBrush(highlight))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(cx - r * 0.2 - hr, cy - r * 0.2 - hr, hr * 2, hr * 2))

    def _draw_state_text(self, p, W, H, fw, cy):
        sy = cy + fw * 0.44
        t = self._tick
        blink = math.sin(t * 0.08) > 0

        if self.muted:
            txt, col = "MUTED", qcol(C.MUTED_C)
        elif self.speaking:
            txt, col = "SPEAKING", qcol(C.ACC)
        elif self.state == "THINKING":
            sym = "◈" if blink else "◇"
            txt, col = f"{sym} THINKING", qcol(C.ACC2)
        elif self.state == "LISTENING":
            sym = "●" if blink else "○"
            txt, col = f"{sym} LISTENING", qcol(C.GREEN)
        else:
            sym = "●" if blink else "○"
            txt, col = f"{sym} {self.state}", qcol(C.PRI)

        p.setPen(QPen(col, 1))
        p.setFont(QFont("Courier New", 10, QFont.Weight.Bold))
        p.drawText(QRectF(0, sy, W, 24), Qt.AlignmentFlag.AlignCenter, txt)

        # waveform
        wy = sy + 28
        N, bw = 32, 6
        wx0 = (W - N * bw) / 2
        for i in range(N):
            if self.muted:
                hgt, cl = 1, qcol(C.MUTED_C, 80)
            elif self.speaking:
                hgt = random.randint(2, 18)
                cl = qcol(C.PRI) if hgt > 10 else qcol(C.PRI_DIM)
            else:
                hgt = int(2 + 2 * math.sin(t * 0.08 + i * 0.5))
                cl = qcol(C.BORDER if not self.muted else C.MUTED_C, int(80 * self._glow_intensity))
            p.fillRect(QRectF(wx0 + i * bw, wy + 16 - hgt, bw - 1, hgt), cl)


class _InputTextEdit(QPlainTextEdit):
    submitted = pyqtSignal()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Return and not (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            self.submitted.emit()
        else:
            super().keyPressEvent(event)


class CircularInputBar(QWidget):
    submitted = pyqtSignal(str)
    file_requested = pyqtSignal()

    _MIN_H = 36
    _MAX_H = 150

    def __init__(self, parent=None):
        super().__init__(parent)

        self._has_file = False

        glow = QGraphicsDropShadowEffect(self)
        glow.setColor(qcol(C.BORDER, 255))
        glow.setBlurRadius(30)
        glow.setOffset(0, 0)
        self.setGraphicsEffect(glow)

        bar = QHBoxLayout(self)
        bar.setContentsMargins(3, 3, 3, 3)
        bar.setSpacing(6)

        self._attach_btn = QPushButton("📎")
        self._attach_btn.setFixedSize(36, 36)
        self._attach_btn.setFont(QFont("Segoe UI Emoji", 14) if _OS == "Windows" else QFont("Arial", 14))
        self._attach_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._attach_btn.setToolTip("Attach a file")
        self._attach_btn.clicked.connect(self.file_requested.emit)
        bar.addWidget(self._attach_btn)

        self._input = _InputTextEdit()
        self._input.setPlaceholderText("Type a message or command...")
        self._input.setFont(QFont("Courier New", 10))
        self._input.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._input.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._input.setFixedHeight(self._MIN_H)
        self._input.setTabChangesFocus(False)
        self._input.textChanged.connect(self._adjust_height)
        self._input.submitted.connect(self._send)
        bar.addWidget(self._input, stretch=1)

        self._send_btn = QPushButton("➤")
        self._send_btn.setFixedSize(36, 36)
        self._send_btn.setFont(QFont("Courier New", 14, QFont.Weight.Bold))
        self._send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._send_btn.setToolTip("Send")
        self._send_btn.clicked.connect(self._send)
        bar.addWidget(self._send_btn)

        _bg = "rgba(2, 8, 20, 210)"
        _bg_focus = "rgba(4, 12, 24, 230)"
        self.setStyleSheet(f"""
            CircularInputBar {{
                background: {_bg};
                border: 2px solid {C.PRI2};
                border-radius: 22px;
            }}
            CircularInputBar:focus-within {{
                border: 2px solid {C.GLOW};
                background: {_bg_focus};
            }}
            _InputTextEdit, _InputTextEdit > QPlainTextEditViewport {{
                background: {_bg};
                color: {C.WHITE};
                border: none;
                padding: 6px 4px;
                font-family: "Courier New";
            }}
            _InputTextEdit:focus, _InputTextEdit:focus > QPlainTextEditViewport {{
                background: {_bg_focus};
            }}
            _InputTextEdit::placeholder {{
                color: {C.TEXT_DIM};
            }}
            QPushButton {{
                background: transparent;
                color: {C.TEXT_MED};
                border: none;
                border-radius: 18px;
                padding: 0;
            }}
            QPushButton:hover {{
                color: {C.PRI};
                background: rgba(0, 191, 255, 30);
            }}
        """)

    def _adjust_height(self):
        doc = self._input.document()
        line_count = doc.blockCount()
        line_h = self._input.fontMetrics().lineSpacing()
        padding = 16
        h = min(max(line_count * line_h + padding, self._MIN_H), self._MAX_H)
        self._input.setFixedHeight(int(h))

    def _send(self):
        txt = self._input.toPlainText().strip()
        if txt:
            self._input.clear()
            self._input.setFixedHeight(self._MIN_H)
            self.submitted.emit(txt)

    @property
    def has_file(self) -> bool:
        return self._has_file

    @has_file.setter
    def has_file(self, v: bool):
        self._has_file = v
        self._attach_btn.setText("📎" if not v else "📋")
        self._attach_btn.setToolTip("Attach a file" if not v else "File attached")


class DashboardWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: rgba(2, 8, 20, 240);")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 30, 40, 30)
        layout.setSpacing(16)

        title = QLabel("IRIS System Dashboard")
        title.setStyleSheet("color: #00d4ff; font: 18pt 'Segoe UI'; background: transparent;")
        layout.addWidget(title, alignment=Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)

        grid = QHBoxLayout()
        grid.setSpacing(20)

        left_col = QVBoxLayout()
        self._cpu_bar = self._make_info_card("CPU")
        self._ram_bar = self._make_info_card("RAM")
        self._disk_bar = self._make_info_card("DISK")
        left_col.addWidget(self._cpu_bar)
        left_col.addWidget(self._ram_bar)
        left_col.addWidget(self._disk_bar)
        grid.addLayout(left_col)

        mid_col = QVBoxLayout()
        self._active_win = QLabel("Active Window: --")
        self._active_win.setStyleSheet("color: #aaa; font: 10pt 'Segoe UI'; background: rgba(0,10,20,200); border: 1px solid #00d4ff; border-radius: 8px; padding: 12px;")
        self._active_win.setFixedHeight(60)
        self._clip_info = QLabel("Clipboard: --")
        self._clip_info.setStyleSheet("color: #aaa; font: 10pt 'Segoe UI'; background: rgba(0,10,20,200); border: 1px solid #00ff88; border-radius: 8px; padding: 12px;")
        self._clip_info.setFixedHeight(60)
        mid_col.addWidget(self._active_win)
        mid_col.addWidget(self._clip_info)
        grid.addLayout(mid_col)

        right_col = QVBoxLayout()
        self._memories_label = QLabel("Recent Memories:\n--")
        self._memories_label.setStyleSheet("color: #aaa; font: 9pt 'Segoe UI'; background: rgba(0,10,20,200); border: 1px solid #ffcc00; border-radius: 8px; padding: 12px;")
        self._memories_label.setWordWrap(True)
        right_col.addWidget(self._memories_label)
        grid.addLayout(right_col)

        layout.addLayout(grid, stretch=1)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh)
        self._timer.start(3000)

    def _make_info_card(self, name: str) -> QWidget:
        card = QWidget()
        card.setStyleSheet("background: rgba(0,10,20,200); border: 1px solid #00d4ff; border-radius: 8px; padding: 8px;")
        card.setFixedHeight(80)
        cl = QVBoxLayout(card)
        lbl = QLabel(name)
        lbl.setStyleSheet("color: #00d4ff; font: 10pt 'Segoe UI'; background: transparent;")
        bar = QProgressBar()
        bar.setFixedHeight(16)
        bar.setTextVisible(True)
        bar.setStyleSheet(
            "QProgressBar {background: #0a0a1a; border: 1px solid #00d4ff; border-radius: 4px; color: white; font: 8pt 'Segoe UI'; text-align: center;}"
            "QProgressBar::chunk {background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #00d4ff, stop:1 #006688); border-radius: 3px;}"
        )
        cl.addWidget(lbl)
        cl.addWidget(bar)
        setattr(self, f"_{name.lower()}_bar_widget", bar)
        return card

    def _refresh(self):
        try:
            import psutil
            cpu = int(psutil.cpu_percent(interval=0))
            ram = int(psutil.virtual_memory().percent)
            disk = int(psutil.disk_usage('/').percent)
            self._cpu_bar_widget.setValue(cpu)
            self._cpu_bar_widget.setFormat(f"CPU: {cpu}%")
            self._ram_bar_widget.setValue(ram)
            self._ram_bar_widget.setFormat(f"RAM: {ram}%")
            self._disk_bar_widget.setValue(disk)
            self._disk_bar_widget.setFormat(f"DISK: {disk}%")
        except Exception:
            pass
        try:
            from services.watcher_service import get_active_window, get_latest_clipboard
            win = get_active_window()
            self._active_win.setText(f"Active Window: {win}" if win else "Active Window: --")
            clip = get_latest_clipboard()
            if clip:
                self._clip_info.setText(f"Clipboard: [{clip['category']}] {clip['text'][:60]}")
            else:
                self._clip_info.setText("Clipboard: --")
        except Exception:
            pass
        try:
            from memory.memory_manager import load_memory
            mem = load_memory()
            entries = []
            for cat, items in mem.items():
                for key, entry in list(items.items())[:2]:
                    val = entry.get("value", "") if isinstance(entry, dict) else entry
                    entries.append(f"{key}: {val}")
            if entries:
                self._memories_label.setText("Recent Memories:\n" + "\n".join(entries[:5]))
        except Exception:
            pass

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_F12, Qt.Key.Key_Escape):
            self.hide()
            if self.parent():
                self.parent().setFocus()


class ParticleBackground(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._particles = []
        import random
        for _ in range(40):
            self._particles.append({
                "x": random.uniform(0, 1),
                "y": random.uniform(0, 1),
                "vx": random.uniform(-0.002, 0.002),
                "vy": random.uniform(-0.002, 0.002),
                "size": random.uniform(1, 2.5),
                "alpha": random.uniform(20, 60),
            })
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update)
        self._timer.start(50)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        for p in self._particles:
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            if p["x"] < 0 or p["x"] > 1:
                p["vx"] *= -1
            if p["y"] < 0 or p["y"] > 1:
                p["vy"] *= -1
            color = QColor(0, 180, 255, int(p["alpha"]))
            painter.setPen(QPen(color, p["size"]))
            painter.drawPoint(int(p["x"] * w), int(p["y"] * h))


class SystemVitalsPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(180, 120)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(4)
        self._gauges = {}
        for name, color in [("CPU", "#00d4ff"), ("RAM", "#00ff88"), ("DISK", "#ffcc00")]:
            row = QHBoxLayout()
            lbl = QLabel(name)
            lbl.setFixedWidth(36)
            lbl.setStyleSheet(f"color: {color}; font: 8pt 'Segoe UI'; background: transparent;")
            bar = QProgressBar()
            bar.setFixedHeight(8)
            bar.setFixedWidth(90)
            bar.setTextVisible(False)
            bar.setRange(0, 100)
            bar.setStyleSheet(
                f"QProgressBar {{background: #0a0a1a; border: 1px solid {color}; border-radius: 3px;}}"
                f"QProgressBar::chunk {{background: {color}; border-radius: 2px;}}"
            )
            row.addWidget(lbl)
            row.addWidget(bar)
            layout.addLayout(row)
            self._gauges[name] = bar
        self._window_label = QLabel()
        self._window_label.setStyleSheet("color: #555; font: 7pt 'Segoe UI'; background: transparent;")
        layout.addWidget(self._window_label)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update)
        self._timer.start(2000)
        self.hide()

    def _update(self):
        try:
            import psutil
            self._gauges["CPU"].setValue(int(psutil.cpu_percent(interval=0)))
            self._gauges["RAM"].setValue(int(psutil.virtual_memory().percent))
            self._gauges["DISK"].setValue(int(psutil.disk_usage('/').percent))
        except Exception:
            pass
        try:
            from services.watcher_service import get_active_window
            win = get_active_window()
            if win:
                self._window_label.setText(win[:35])
            else:
                self._window_label.setText("")
        except Exception:
            pass

    def toggle(self):
        self.setVisible(not self.isVisible())


class ProgressPanel(QWidget):
    _dismissed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(260)
        self.setFixedHeight(110)
        self.setStyleSheet("background: rgba(0, 6, 16, 180); border: 1px solid rgba(0, 212, 255, 80); border-radius: 8px;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 6)
        layout.setSpacing(2)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        self.task_label = QLabel("Task")
        self.task_label.setStyleSheet("color: #00d4ff; font: bold 9pt 'Segoe UI'; background: transparent;")
        self.close_btn = QPushButton("×")
        self.close_btn.setFixedSize(18, 18)
        self.close_btn.setStyleSheet(
            "QPushButton {background: rgba(255,50,50,40); border: none; border-radius: 9px; "
            "color: #ff5555; font: bold 12pt 'Segoe UI';}"
            "QPushButton:hover {background: rgba(255,50,50,120); color: white;}"
        )
        self.close_btn.clicked.connect(self._on_dismiss)
        top_row.addWidget(self.task_label, stretch=1)
        top_row.addWidget(self.close_btn)
        layout.addLayout(top_row)

        self.progress = QProgressBar()
        self.progress.setFixedHeight(14)
        self.progress.setTextVisible(True)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setStyleSheet(
            "QProgressBar {background: #0a0a1a; border: 1px solid #00d4ff; border-radius: 4px; "
            "color: white; font: 8pt 'Segoe UI'; text-align: center;}"
            "QProgressBar::chunk {background: qlineargradient(x1:0, y1:0, x2:1, y2:0, "
            "stop:0 #00d4ff, stop:1 #0099cc); border-radius: 3px;}"
        )
        layout.addWidget(self.progress)

        self.step_label = QLabel("")
        self.step_label.setStyleSheet("color: #88ccff; font: 8pt 'Segoe UI'; background: transparent;")
        self.step_label.setWordWrap(True)
        layout.addWidget(self.step_label)

        self.eta_label = QLabel("")
        self.eta_label.setStyleSheet("color: #66aadd; font: 8pt 'Segoe UI'; background: transparent;")
        layout.addWidget(self.eta_label)

        self._total_steps = 0
        self._auto_hide_timer = None
        self.hide()

    def _on_dismiss(self):
        self._dismissed.emit()
        self.clear_progress()

    def show_task(self, task_name: str, total_steps: int):
        self._total_steps = total_steps
        self.task_label.setText(task_name[:40])
        self.progress.setValue(0)
        self.step_label.setText(f"Step 1 of {total_steps} — Starting...")
        self.eta_label.setText("")
        self.show()

    def update_step(self, step: int, message: str = "", elapsed_secs: float = 0, total: int = 0):
        if total > 0:
            self._total_steps = total
        pct = int(step / self._total_steps * 100) if self._total_steps > 0 else 0
        self.progress.setValue(pct)
        step_str = f"Step {step} of {self._total_steps}"
        if message:
            step_str += f" — {message[:50]}"
        self.step_label.setText(step_str)

        if elapsed_secs > 0:
            remaining = elapsed_secs * (self._total_steps - step)
            if remaining >= 60:
                self.eta_label.setText(f"~{int(remaining//60)}m {int(remaining%60)}s remaining")
            else:
                self.eta_label.setText(f"~{int(remaining)}s remaining")
        else:
            self.eta_label.setText("")

    def set_completed(self):
        self.progress.setValue(100)
        self.step_label.setText("Done!")
        self.eta_label.setText("")
        self._auto_hide_timer = self.startTimer(3000)

    def timerEvent(self, event):
        self.killTimer(event.timerId())
        self._auto_hide_timer = None
        self.clear_progress()

    def clear_progress(self):
        if self._auto_hide_timer:
            self.killTimer(self._auto_hide_timer)
            self._auto_hide_timer = None
        self.task_label.setText("Task")
        self.progress.setValue(0)
        self.step_label.setText("")
        self.eta_label.setText("")
        self._total_steps = 0
        self.hide()


class VoiceOrb(QWidget):
    clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(80, 80)
        self._active = False
        self._muted = False
        self._pulse = 0.0
        self._bars: list[float] = [0.0] * 8
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._step)
        self._tmr.start(50)

    def set_active(self, active: bool):
        self._active = active

    def set_muted(self, muted: bool):
        self._muted = muted
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()

    def _step(self):
        if self._muted:
            self._pulse = max(0, self._pulse - 0.01)
            for i in range(len(self._bars)):
                self._bars[i] *= 0.9
        elif self._active:
            self._pulse = (self._pulse + 0.08) % (2 * math.pi)
            for i in range(len(self._bars)):
                target = random.uniform(2, 20)
                self._bars[i] += (target - self._bars[i]) * 0.3
        else:
            self._pulse = max(0, self._pulse - 0.01)
            for i in range(len(self._bars)):
                self._bars[i] *= 0.9
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        W, H = self.width(), self.height()
        cx, cy = W / 2, H / 2

        if self._muted:
            _clr = C.MUTED_C
            glow_r = 34
            glow = QRadialGradient(cx, cy, glow_r + 10)
            glow.setColorAt(0.0, qcol(_clr, 80))
            glow.setColorAt(0.5, qcol(_clr, 30))
            glow.setColorAt(1.0, qcol(_clr, 0))
            p.setBrush(QBrush(glow))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QRectF(cx - glow_r - 10, cy - glow_r - 10, (glow_r + 10) * 2, (glow_r + 10) * 2))

            p.setPen(QPen(qcol(_clr, 180), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(cx - glow_r, cy - glow_r, glow_r * 2, glow_r * 2))

            p.setPen(QPen(qcol(_clr, 120), 3))
            p.drawLine(int(cx - 12), int(cy - 12), int(cx + 12), int(cy + 12))
            p.drawLine(int(cx - 12), int(cy + 12), int(cx + 12), int(cy - 12))
        elif self._active:
            glow_r = 35 + math.sin(self._pulse) * 5
            glow = QRadialGradient(cx, cy, glow_r + 10)
            glow.setColorAt(0.0, qcol(C.PRI, 80))
            glow.setColorAt(0.5, qcol(C.PRI, 30))
            glow.setColorAt(1.0, qcol(C.PRI, 0))
            p.setBrush(QBrush(glow))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QRectF(cx - glow_r - 10, cy - glow_r - 10, (glow_r + 10) * 2, (glow_r + 10) * 2))

            p.setPen(QPen(qcol(C.PRI, int(150 + 50 * math.sin(self._pulse))), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(cx - glow_r, cy - glow_r, glow_r * 2, glow_r * 2))

            bw = 4
            gap = 3
            total_w = len(self._bars) * (bw + gap) - gap
            bx0 = cx - total_w / 2
            for i, bar_h in enumerate(self._bars):
                a = int(180 + 75 * (bar_h / 20))
                col = qcol(C.PRI, a)
                p.fillRect(QRectF(bx0 + i * (bw + gap), cy - bar_h / 2, bw, bar_h), col)
        else:
            p.setPen(QPen(qcol(C.TEXT_DIM, 60), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(cx - 30, cy - 30, 60, 60))


class HeaderWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(64)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(30, 0, 30, 0)

        self._clock_lbl = QLabel()
        self._clock_lbl.setFont(QFont("Courier New", 12, QFont.Weight.Bold))
        self._clock_lbl.setStyleSheet(f"color: {C.PRI_DIM}; background: transparent;")
        self._clock_lbl.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self._clock_lbl, stretch=1)

        self._title = QLabel("I  R  I  S")
        self._title.setFont(QFont("Courier New", 22, QFont.Weight.Bold))
        self._title.setStyleSheet(f"""
            color: {C.PRI};
            background: transparent;
            letter-spacing: 12px;
        """)
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._title, stretch=2)

        self._date_lbl = QLabel()
        self._date_lbl.setFont(QFont("Courier New", 9))
        self._date_lbl.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        self._date_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        layout.addWidget(self._date_lbl, stretch=1)

        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._tick)
        self._tmr.start(1000)
        self._tick()

    def _tick(self):
        self._clock_lbl.setText(time.strftime("%I:%M:%S %p").lstrip("0"))
        self._date_lbl.setText(time.strftime("%B %d, %Y"))


class SetupOverlay(QWidget):
    done = pyqtSignal(str, str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            SetupOverlay {{
                background: rgba(0, 6, 10, 245);
                border: 1px solid {C.BORDER};
                border-radius: 6px;
            }}
        """)

        detected = {"darwin": "mac", "windows": "windows"}.get(
            _OS.lower(), "linux"
        )
        self._sel_os = detected

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 22, 30, 22)
        layout.setSpacing(8)

        def _lbl(txt, font_size=9, bold=False, color=C.PRI,
                 align=Qt.AlignmentFlag.AlignCenter):
            w = QLabel(txt)
            w.setAlignment(align)
            w.setFont(QFont("Courier New", font_size,
                            QFont.Weight.Bold if bold else QFont.Weight.Normal))
            w.setStyleSheet(f"color: {color}; background: transparent;")
            return w

        layout.addWidget(_lbl("◈  INITIALISATION REQUIRED", 13, True))
        layout.addWidget(_lbl("Configure I.R.I.S. before first boot.", 9, color=C.PRI_DIM))
        layout.addSpacing(6)

        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER};"); layout.addWidget(sep)
        layout.addSpacing(4)

        layout.addWidget(_lbl("GEMINI API KEY", 8, color=C.TEXT_DIM,
                               align=Qt.AlignmentFlag.AlignLeft))
        self._key_input = QLineEdit()
        self._key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._key_input.setPlaceholderText("AIza...")
        self._key_input.setFont(QFont("Courier New", 10))
        self._key_input.setFixedHeight(32)
        self._key_input.setStyleSheet(f"""
            QLineEdit {{
                background: #000d12; color: {C.TEXT};
                border: 1px solid {C.PRI_DIM}; border-radius: 3px; padding: 4px 8px;
            }}
            QLineEdit:focus {{ border: 1px solid {C.PRI}; }}
        """)
        layout.addWidget(self._key_input)
        layout.addSpacing(8)

        layout.addWidget(_lbl("OPENROUTER API KEY", 8, color=C.TEXT_DIM,
                       align=Qt.AlignmentFlag.AlignLeft))
        self._or_input = QLineEdit()
        self._or_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._or_input.setPlaceholderText("sk-or-...")
        self._or_input.setFont(QFont("Courier New", 10))
        self._or_input.setFixedHeight(32)
        self._or_input.setStyleSheet(f"""
            QLineEdit {{
                background: #000d12; color: {C.TEXT};
                border: 1px solid {C.PRI_DIM}; border-radius: 3px; padding: 4px 8px;
            }}
            QLineEdit:focus {{ border: 1px solid {C.ACC2}; }}
        """)
        layout.addWidget(self._or_input)

        layout.addSpacing(12)

        sep2 = QFrame(); sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet(f"color: {C.BORDER};"); layout.addWidget(sep2)
        layout.addSpacing(4)

        layout.addWidget(_lbl("OPERATING SYSTEM", 8, color=C.TEXT_DIM,
                               align=Qt.AlignmentFlag.AlignLeft))
        det_name = {"windows": "Windows", "mac": "macOS", "linux": "Linux"}[detected]
        layout.addWidget(_lbl(f"Auto-detected: {det_name}", 8, color=C.ACC2,
                               align=Qt.AlignmentFlag.AlignLeft))

        os_row = QHBoxLayout(); os_row.setSpacing(6)
        self._os_btns: dict[str, QPushButton] = {}
        for key, label in [("windows","\u229e  Windows"),("mac","macOS"),("linux","\u2728  Linux")]:
            btn = QPushButton(label)
            btn.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
            btn.setFixedHeight(32)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, k=key: self._sel(k))
            os_row.addWidget(btn)
            self._os_btns[key] = btn
        layout.addLayout(os_row)
        self._sel(detected)
        layout.addSpacing(12)

        init_btn = QPushButton("\u25b8  INITIALISE SYSTEMS")
        init_btn.setFont(QFont("Courier New", 10, QFont.Weight.Bold))
        init_btn.setFixedHeight(36)
        init_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        init_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.PRI};
                border: 1px solid {C.PRI_DIM}; border-radius: 3px;
            }}
            QPushButton:hover {{
                background: {C.PRI_GHO}; border: 1px solid {C.PRI};
            }}
        """)
        init_btn.clicked.connect(self._submit)
        layout.addWidget(init_btn)

    def _sel(self, key: str):
        self._sel_os = key
        pal = {"windows":(C.PRI,"#001a22"),"mac":(C.ACC2,"#1a1400"),"linux":(C.GREEN,"#001a0d")}
        for k, btn in self._os_btns.items():
            if k == key:
                fg, bg = pal[k]
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: {fg}; color: {bg};
                        border: none; border-radius: 3px; font-weight: bold;
                    }}
                """)
            else:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: #000d12; color: {C.TEXT_DIM};
                        border: 1px solid {C.BORDER}; border-radius: 3px;
                    }}
                    QPushButton:hover {{ color: {C.TEXT}; border: 1px solid {C.PRI_DIM}; }}
                """)

    def _submit(self):
        key = self._key_input.text().strip()
        or_key = self._or_input.text().strip()
        if not key:
            self._key_input.setStyleSheet(
                self._key_input.styleSheet() +
                f" QLineEdit {{ border: 1px solid {C.RED}; }}"
            )
            return
        if not or_key:
            self._or_input.setStyleSheet(
                self._or_input.styleSheet() +
                f" QLineEdit {{ border: 1px solid {C.RED}; }}"
            )
            return
        self.done.emit(key, or_key, self._sel_os)


class EmailConfigDialog(QWidget):
    saved = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            EmailConfigDialog {{
                background: rgba(0, 6, 10, 245);
                border: 1px solid {C.BORDER};
                border-radius: 6px;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(8)

        title = QLabel("📧  EMAIL CONFIGURATION")
        title.setFont(QFont("Courier New", 12, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        layout.addSpacing(4)

        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER};"); layout.addWidget(sep)
        layout.addSpacing(4)

        def _label(txt):
            w = QLabel(txt)
            w.setFont(QFont("Courier New", 8))
            w.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
            return w

        def _field(ph, echo=False):
            inp = QLineEdit()
            inp.setPlaceholderText(ph)
            inp.setFont(QFont("Courier New", 10))
            inp.setFixedHeight(28)
            inp.setStyleSheet(f"""
                QLineEdit {{
                    background: #000d12; color: {C.TEXT};
                    border: 1px solid {C.PRI_DIM}; border-radius: 3px; padding: 2px 6px;
                }}
                QLineEdit:focus {{ border: 1px solid {C.PRI}; }}
            """)
            if echo:
                inp.setEchoMode(QLineEdit.EchoMode.Password)
            return inp

        layout.addWidget(_label("SMTP HOST"))
        self._host = _field("smtp.gmail.com")
        layout.addWidget(self._host)

        layout.addWidget(_label("PORT"))
        self._port = _field("587")
        layout.addWidget(self._port)

        layout.addWidget(_label("EMAIL ADDRESS"))
        self._email = _field("you@gmail.com")
        layout.addWidget(self._email)

        layout.addWidget(_label("PASSWORD / APP PASSWORD"))
        self._pass = _field("App password", echo=True)
        layout.addWidget(self._pass)

        layout.addSpacing(8)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        save_btn = QPushButton("▸  SAVE")
        save_btn.setFont(QFont("Courier New", 10, QFont.Weight.Bold))
        save_btn.setFixedHeight(30)
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.PRI};
                border: 1px solid {C.PRI}; border-radius: 4px; padding: 4px 14px;
            }}
            QPushButton:hover {{
                background: rgba(0, 191, 255, 30); color: {C.GLOW};
            }}
        """)
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(save_btn)

        cancel_btn = QPushButton("CANCEL")
        cancel_btn.setFont(QFont("Courier New", 10))
        cancel_btn.setFixedHeight(30)
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.TEXT_DIM};
                border: 1px solid {C.TEXT_DIM}; border-radius: 4px; padding: 4px 14px;
            }}
            QPushButton:hover {{
                color: {C.RED}; border: 1px solid {C.RED};
            }}
        """)
        cancel_btn.clicked.connect(self.hide)
        btn_row.addWidget(cancel_btn)

        layout.addLayout(btn_row)
        self._status = QLabel()
        self._status.setFont(QFont("Courier New", 8))
        self._status.setStyleSheet(f"color: {C.GREEN}; background: transparent;")
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._status)

    def _save(self):
        host = self._host.text().strip()
        port_text = self._port.text().strip()
        email = self._email.text().strip()
        pwd = self._pass.text().strip()

        if not host or not port_text or not email or not pwd:
            self._status.setStyleSheet(f"color: {C.RED}; background: transparent;")
            self._status.setText("All fields are required.")
            return

        try:
            port = int(port_text)
        except ValueError:
            self._status.setStyleSheet(f"color: {C.RED}; background: transparent;")
            self._status.setText("Port must be a number.")
            return

        from actions.email_client import save_smtp_config
        save_smtp_config(host, port, email, pwd)
        self._status.setStyleSheet(f"color: {C.GREEN}; background: transparent;")
        self._status.setText("Email configuration saved.")
        self.saved.emit()
        QTimer.singleShot(1500, self.hide)


class MainWindow(QMainWindow):
    _log_sig         = pyqtSignal(str)
    _state_sig       = pyqtSignal(str)
    _audit_sig       = pyqtSignal(str)
    _notify_sig      = pyqtSignal(str, str, int)
    _progress_sig    = pyqtSignal(str, int, int, str, float)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("I.R.I.S -- IRIS")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMinimumSize(_MIN_W, _MIN_H)
        self.resize(_DEFAULT_W, _DEFAULT_H)

        screen = QApplication.primaryScreen().availableGeometry()
        self.move(
            (screen.width()  - _DEFAULT_W) // 2,
            (screen.height() - _DEFAULT_H) // 2,
        )

        self.on_text_command  = None
        self._muted           = False
        self._current_file: str | None = None
        self._log_buffer: deque[str] = deque(maxlen=200)
        self._history_cache: list = []
        self._history_cache_loaded: bool = False


        # Root container for rounded corners
        self._container = QWidget()
        self._container.setObjectName("container")
        self._container.setStyleSheet(f"""
            #container {{
                background: {C.BG};
                border: 1.5px solid {C.BORDER};
                border-radius: 25px;
            }}
        """)
        self.setCentralWidget(self._container)

        self._particle_bg = ParticleBackground(self._container)
        self._particle_bg.setGeometry(0, 0, _DEFAULT_W, _DEFAULT_H)
        self._particle_bg.lower()

        self._dashboard = DashboardWidget(self._container)
        self._dashboard.setGeometry(0, 0, _DEFAULT_W, _DEFAULT_H)
        self._dashboard.hide()

        layout = QVBoxLayout(self._container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._header = HeaderWidget()
        self._header.setStyleSheet(f"background: transparent; border-top-left-radius: 25px; border-top-right-radius: 25px;")
        layout.addWidget(self._header)

        # System vitals panel (bottom-left, floating)
        self._vitals_panel = SystemVitalsPanel()
        self._vitals_panel.setParent(self._container)

        # Center area: arc reactor + slim mini chat (top-right)
        center_row = QHBoxLayout()
        center_row.setContentsMargins(4, 4, 4, 4)
        center_row.setSpacing(4)

        self.reactor = ArcReactor()
        self.reactor.setStyleSheet("background: transparent;")
        center_row.addWidget(self.reactor, stretch=1)

        # Slim compact chat (right side below header time)
        self._mini_chat = QTextBrowser()
        self._mini_chat.setOpenExternalLinks(False)
        self._mini_chat.setOpenLinks(False)
        self._mini_chat.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._mini_chat.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._mini_chat.setFixedWidth(260)
        self._mini_chat.setMinimumHeight(240)
        self._mini_chat.setStyleSheet(f"""
            QTextBrowser {{
                background: rgba(0, 6, 16, 180);
                border: 1px solid rgba(0, 191, 255, 80);
                border-radius: 8px;
                color: {C.TEXT_MED};
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 11px;
                padding: 6px;
            }}
            QTextBrowser QScrollBar:vertical {{
                width: 0px;
            }}
        """)
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(12)
        shadow.setColor(QColor(0, 0xB0, 0xFF, 180))
        shadow.setOffset(0, 0)
        self._mini_chat.setGraphicsEffect(shadow)

        self._audit_widget = QTextBrowser()
        self._audit_widget.setOpenExternalLinks(False)
        self._audit_widget.setOpenLinks(False)
        self._audit_widget.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._audit_widget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._audit_widget.setFixedWidth(260)
        self._audit_widget.setFixedHeight(200)
        self._audit_widget.setStyleSheet(f"""
            QTextBrowser {{
                background: rgba(0, 6, 16, 180);
                border: 1px solid rgba(0, 255, 136, 60);
                border-radius: 8px;
                color: {C.TEXT_MED};
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 10px;
                padding: 6px;
            }}
        """)
        shadow2 = QGraphicsDropShadowEffect()
        shadow2.setBlurRadius(12)
        shadow2.setColor(QColor(0, 0xFF, 0x88, 120))
        shadow2.setOffset(0, 0)
        self._audit_widget.setGraphicsEffect(shadow2)
        self._audit_widget.hide()

        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 4, 4, 0)
        right_col.setSpacing(4)

        self._session_list = QListWidget()
        self._session_list.setFixedWidth(260)
        self._session_list.setMaximumHeight(120)
        self._session_list.setStyleSheet(f"""
            QListWidget {{
                background: rgba(0, 6, 16, 180);
                border: 1px solid rgba(0, 191, 255, 60);
                border-radius: 6px;
                color: {C.TEXT_MED};
                font-size: 11px;
                padding: 4px;
            }}
            QListWidget::item {{
                padding: 3px 6px;
                border-bottom: 1px solid rgba(255,255,255,10);
            }}
            QListWidget::item:selected {{
                background: rgba(0, 191, 255, 40);
                color: #00BFFF;
            }}
        """)
        self._session_list.itemClicked.connect(self._on_session_clicked)
        right_col.addWidget(self._session_list, alignment=Qt.AlignmentFlag.AlignTop)

        right_col.addWidget(self._mini_chat, alignment=Qt.AlignmentFlag.AlignTop)
        self._progress_panel = ProgressPanel()
        right_col.addWidget(self._progress_panel, alignment=Qt.AlignmentFlag.AlignTop)
        right_col.addWidget(self._audit_widget, alignment=Qt.AlignmentFlag.AlignTop)

        right_col.addStretch(1)

        center_row.addLayout(right_col)

        layout.addLayout(center_row, stretch=1)

        # Input area
        input_row = QHBoxLayout()
        input_row.setContentsMargins(40, 0, 40, 20)
        input_row.setSpacing(12)

        self._input_bar = CircularInputBar()
        self._input_bar.submitted.connect(self._on_input)
        self._input_bar.file_requested.connect(self._browse_file)
        input_row.addWidget(self._input_bar, stretch=1)

        self._voice_orb = VoiceOrb()
        self._voice_orb.clicked.connect(self._toggle_mute)
        input_row.addWidget(self._voice_orb, alignment=Qt.AlignmentFlag.AlignBottom)

        layout.addLayout(input_row)

        # Drag / resize state
        self._drag_pos = QPoint()
        self._resize_margin = 8
        self._resize_edges = 0

        # Signals
        self._state_sig.connect(self._apply_state)
        self._log_sig.connect(self._update_mini_chat)
        self._audit_sig.connect(self._update_audit)
        self._progress_sig.connect(self._apply_progress)

        # Setup overlay
        self._overlay: SetupOverlay | None = None
        self._ready = self._check_config()
        if not self._ready:
            self._show_setup()

        # Shortcuts
        QShortcut(QKeySequence("F4"), self).activated.connect(self._toggle_mute)
        QShortcut(QKeySequence("F11"), self).activated.connect(self._toggle_fullscreen)
        QShortcut(QKeySequence("Escape"), self).activated.connect(self._try_close)
        QShortcut(QKeySequence("Ctrl+L"), self).activated.connect(self._toggle_log)
        QShortcut(QKeySequence("Ctrl+A"), self).activated.connect(self._toggle_audit)
        QShortcut(QKeySequence("F6"), self).activated.connect(self._toggle_vitals)
        QShortcut(QKeySequence("F12"), self).activated.connect(self._toggle_dashboard)

        self._log_visible = False
        self._log_widget: QLabel | None = None
        self._audit_visible = False
        self._audit_buffer: deque[str] = deque(maxlen=50)

        # System tray (Level 3 Feature 9)
        self._tray_icon = QSystemTrayIcon(self)
        self._tray_icon.setToolTip("I.R.I.S")
        _iris_pm = QPixmap(32, 32)
        _iris_pm.fill(QColor(2, 8, 20))
        _p = QPainter(_iris_pm)
        _p.setRenderHint(QPainter.RenderHint.Antialiasing)
        _p.setBrush(QBrush(QColor(0, 191, 255, 60)))
        _p.setPen(QPen(QColor(0, 191, 255, 180), 1.5))
        _p.drawRoundedRect(2, 2, 28, 28, 6, 6)
        _p.setPen(QColor(0, 191, 255, 220))
        _p.setFont(QFont("Consolas", 12, QFont.Weight.Bold))
        _p.drawText(0, 4, 32, 28, Qt.AlignmentFlag.AlignCenter, "IRIS")
        _p.end()
        self._tray_icon.setIcon(QIcon(_iris_pm))
        self._notify_sig.connect(lambda t, m, d: self._tray_icon.showMessage(
            t, m, QSystemTrayIcon.MessageIcon.Information, d * 1000
        ))
        tray_menu = QMenu()
        show_action = tray_menu.addAction("Show")
        show_action.triggered.connect(self._show_from_tray)
        quit_action = tray_menu.addAction("Quit")
        quit_action.triggered.connect(QApplication.quit)
        self._tray_icon.setContextMenu(tray_menu)
        self._tray_icon.activated.connect(self._tray_activated)
        self._tray_icon.show()

        # Apply rounded mask
        self._update_mask()

    def _update_mask(self):
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 25, 25)
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_mask()
        self._particle_bg.setGeometry(0, 0, self._container.width(), self._container.height())
        if self._dashboard.isVisible():
            self._dashboard.setGeometry(0, 0, self._container.width(), self._container.height())
        if self._vitals_panel.isVisible():
            self._vitals_panel.move(10, self._container.height() - self._vitals_panel.height() - 60)
        if self._overlay and self._overlay.isVisible():
            cw = self._container
            ow, oh = 460, 430
            self._overlay.setGeometry(
                (cw.width()  - ow) // 2,
                (cw.height() - oh) // 2,
                ow, oh,
            )

    def _get_resize_edges(self, pos):
        m = self._resize_margin
        edges = 0
        if pos.x() <= m: edges |= 1
        if pos.x() >= self.width() - m: edges |= 2
        if pos.y() <= m: edges |= 4
        if pos.y() >= self.height() - m: edges |= 8
        return edges

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position()
            edges = self._get_resize_edges(pos)
            if edges:
                self._resize_edges = edges
                self._drag_pos = event.globalPosition().toPoint()
                event.accept()
            elif pos.y() < 64:
                self._drag_pos = event.globalPosition().toPoint()
                event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.MouseButton.LeftButton and self._drag_pos:
            delta = event.globalPosition().toPoint() - self._drag_pos
            self._drag_pos = event.globalPosition().toPoint()
            if self._resize_edges:
                geom = self.geometry()
                if self._resize_edges & 1:
                    geom.setLeft(min(geom.right() - self.minimumWidth(), geom.left() + delta.x()))
                if self._resize_edges & 2:
                    geom.setRight(max(geom.left() + self.minimumWidth(), geom.right() + delta.x()))
                if self._resize_edges & 4:
                    geom.setTop(min(geom.bottom() - self.minimumHeight(), geom.top() + delta.y()))
                if self._resize_edges & 8:
                    geom.setBottom(max(geom.top() + self.minimumHeight(), geom.bottom() + delta.y()))
                self.setGeometry(geom)
            else:
                self.move(self.pos() + delta)
            event.accept()
        elif event.buttons() == Qt.MouseButton.NoButton:
            edges = self._get_resize_edges(event.position())
            if edges in (1, 2):
                self.setCursor(Qt.CursorShape.SizeHorCursor)
            elif edges in (4, 8):
                self.setCursor(Qt.CursorShape.SizeVerCursor)
            elif edges in (5, 10):
                self.setCursor(Qt.CursorShape.SizeFDiagCursor)
            elif edges in (6, 9):
                self.setCursor(Qt.CursorShape.SizeBDiagCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, event):
        self._drag_pos = QPoint()
        self._resize_edges = 0

    def toggle(self):
        if self.isVisible():
            self.hide()
        else:
            self._show_from_tray()

    def _show_from_tray(self):
        self.show()
        self.raise_()
        self.activateWindow()

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._show_from_tray()

    def closeEvent(self, event):
        if self._tray_icon and self._tray_icon.isVisible():
            self.hide()
            event.ignore()
        else:
            event.accept()

    def _try_close(self):
        if self._overlay and self._overlay.isVisible():
            return
        if self._audit_visible:
            self._toggle_audit()
            return
        if self._log_visible:
            self._toggle_log()
            return

    def _toggle_log(self):
        self._log_visible = not self._log_visible
        if self._log_visible and not self._log_widget:
            self._log_widget = QLabel(self._container)
            self._log_widget.setFont(QFont("Courier New", 7))
            self._log_widget.setStyleSheet(f"""
                background: rgba(2, 8, 20, 220);
                color: {C.TEXT_MED};
                border: 1px solid {C.BORDER};
                border-radius: 6px;
                padding: 6px;
            """)
            self._log_widget.setWordWrap(True)
            self._log_widget.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        if self._log_widget:
            if self._log_visible:
                lines = "\n".join(list(self._log_buffer)[-30:])
                self._log_widget.setText(lines)
                self._log_widget.setGeometry(10, 60, 300, 200)
                self._log_widget.show()
            else:
                self._log_widget.hide()

    def _toggle_audit(self):
        self._audit_visible = not self._audit_visible
        if self._audit_visible:
            lines = "\n".join(list(self._audit_buffer)[-30:])
            self._audit_widget.setText(lines)
        self._audit_widget.setVisible(self._audit_visible)

    def _toggle_vitals(self):
        self._vitals_panel.toggle()
        if self._vitals_panel.isVisible():
            self._vitals_panel.move(10, self._container.height() - self._vitals_panel.height() - 60)

    def _toggle_dashboard(self):
        self._dashboard.setVisible(not self._dashboard.isVisible())
        if self._dashboard.isVisible():
            self._dashboard.setGeometry(0, 0, self._container.width(), self._container.height())
            self._dashboard.raise_()
            self._dashboard.setFocus()

    def _update_audit(self, line: str):
        self._audit_buffer.append(line)
        if self._audit_visible:
            lines = "<br>".join(list(self._audit_buffer)[-30:])
            self._audit_widget.setHtml(f"<pre style='font-family:Consolas;margin:0;color:#A0B0C0'>{lines}</pre>")
            self._audit_widget.verticalScrollBar().setValue(
                self._audit_widget.verticalScrollBar().maximum()
            )

    def _apply_progress(self, action: str, step: int, total: int, message: str, elapsed: float):
        if not hasattr(self, '_progress_panel'):
            return
        if action == "show":
            self._progress_panel.show_task(message, total)
        elif action == "update":
            self._progress_panel.update_step(step, message, elapsed, total)
        elif action == "complete":
            self._progress_panel.set_completed()
        elif action == "dismiss":
            self._progress_panel.clear_progress()

    def _apply_state(self, state: str):
        self.reactor.state = state
        self.reactor.speaking = (state == "SPEAKING")
        listening = (state == "LISTENING" or state == "SPEAKING")
        self._voice_orb.set_active(listening)
        self._voice_orb.set_muted(state == "MUTED")

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def _toggle_mute(self):
        self._muted = not self._muted
        self.reactor.muted = self._muted
        if self._muted:
            self._apply_state("MUTED")
            self.write_log("SYS: Microphone muted.")
        else:
            self._apply_state("LISTENING")
            self.write_log("SYS: Microphone active.")

    def _on_input(self, text: str):
        self.write_log(f"You: {text}")
        if self.on_text_command:
            threading.Thread(target=self.on_text_command, args=(text,), daemon=True).start()

    def _browse_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select a file for IRIS", str(Path.home()),
            "All Files (*.*);;"
            "Images (*.jpg *.jpeg *.png *.gif *.webp *.bmp *.svg);;"
            "Documents (*.pdf *.docx *.txt *.md *.pptx);;"
            "Data (*.csv *.xlsx *.json *.xml);;"
            "Code (*.py *.js *.ts *.html *.css *.java *.cpp *.go);;"
            "Audio (*.mp3 *.wav *.ogg *.m4a *.aac *.flac);;"
            "Video (*.mp4 *.avi *.mov *.mkv *.wmv *.webm);;"
            "Archives (*.zip *.rar *.tar *.gz *.7z)",
        )
        if path:
            self._set_current_file(path)

    def _set_current_file(self, path: str):
        self._current_file = path
        self._input_bar.has_file = True
        p = Path(path)
        size = _fmt_size(p.stat().st_size)
        self.write_log(f"FILE: {p.name} ({size}) loaded")
        if self.on_text_command:
            msg = (
                f"[FILE_UPLOADED] path={path} | name={p.name} | "
                f"type={p.suffix.lstrip('.')} | size={size} | "
                f"Briefly tell the user you can see the file '{p.name}' "
                f"({size}) has been uploaded and ask what they'd like to do with it."
            )
            threading.Thread(target=self.on_text_command, args=(msg,), daemon=True).start()

    def write_log(self, text: str):
        self._log_buffer.append(text)
        self._log_sig.emit("")  # triggers main-thread UI updates

    def write_incremental(self, text: str):
        """Update the last matching chat line in-place, or append if no match."""
        prefix = text.split(":")[0] + ":" if ":" in text else None
        if prefix:
            for i in range(len(self._log_buffer) - 1, -1, -1):
                if self._log_buffer[i].startswith(prefix):
                    self._log_buffer[i] = text
                    self._log_sig.emit("")
                    return
        self.write_log(text)

    def _load_history_cache(self, date_str: str = None):
        if not self._history_cache_loaded or date_str:
            try:
                if date_str:
                    from services.session_manager import load_day
                    sessions = load_day(date_str)
                    turns = []
                    for s in sessions:
                        turns.extend(s.get("turns", []))
                    self._history_cache = turns
                else:
                    from services.context_service import get_history
                    self._history_cache = get_history()
                self._log_buffer.clear()
                for turn in self._history_cache:
                    if turn.get("user"):
                        self._log_buffer.append(f"You: {turn['user']}")
                    if turn.get("iris"):
                        self._log_buffer.append(f"Iris: {turn['iris']}")
                if not date_str:
                    self._refresh_session_list()
            except Exception:
                self._history_cache = []
            self._history_cache_loaded = True

    def _refresh_session_list(self):
        try:
            from services.session_manager import list_days
            days = list_days()
            self._session_list.clear()
            for date_str, count in days:
                label = f"{date_str}  ({count} turns)"
                item = QListWidgetItem(label)
                item.setData(Qt.ItemDataRole.UserRole, date_str)
                self._session_list.addItem(item)
        except Exception:
            pass

    def _on_session_clicked(self, item: QListWidgetItem):
        date_str = item.data(Qt.ItemDataRole.UserRole)
        if not date_str:
            return
        self._load_history_cache(date_str)
        self._update_mini_chat("")
        self.write_log(f"SYS: Loaded session {date_str}")

    def _update_mini_chat(self, _unused: str):
        if self._log_visible and self._log_widget:
            lines = "\n".join(list(self._log_buffer)[-30:])
            self._log_widget.setText(lines)
        self._load_history_cache()
        chat_lines = list(self._log_buffer)[-50:]
        lines = [self._format_chat_html(l) for l in chat_lines]
        self._mini_chat.setHtml("<br>".join(lines))
        self._mini_chat.verticalScrollBar().setValue(
            self._mini_chat.verticalScrollBar().maximum()
        )

    def _format_chat_html(self, text: str) -> str:
        if text.startswith("SYS:"):
            return f"<span style='color:#3A8A9A'>{self._escape(text)}</span>"
        if text.startswith("You:"):
            return f"<span style='color:#00BFFF'><b>You:</b>{self._escape(text[4:])}</span>"
        if text.startswith("Iris:"):
            body = self._md_to_html(text[5:])
            return f"<div style='color:#D0EEFF'><b>Iris:</b>{body}</div>"
        if text.startswith("ERR:"):
            return f"<span style='color:#FF3355'>{self._escape(text)}</span>"
        if text.startswith("FILE:"):
            return f"<span style='color:#00FF88'>{self._escape(text)}</span>"
        if text.startswith("[IRIS] 🔧"):
            return f"<span style='color:#00E5FF'>{self._escape(text)}</span>"
        return f"<span style='color:#5AB8CC'>{self._escape(text)}</span>"

    @staticmethod
    def _escape(text: str) -> str:
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    @staticmethod
    def _md_to_html(text: str) -> str:
        import re
        placeholders = {}
        counter = [0]

        def save(html):
            key = f"\x00MD{counter[0]}\x00"
            placeholders[key] = html
            counter[0] += 1
            return key

        lines = text.split("\n")
        for i, line in enumerate(lines):
            m = re.match(r"^(#{2,4})\s+(.*)", line)
            if m:
                level = min(len(m.group(1)), 4)
                size = {2: "14px", 3: "13px", 4: "12px"}.get(level, "12px")
                lines[i] = save(
                    f"<h{level} style='margin:6px 0 2px 0; font-size:{size}; "
                    f"color:#66ddff; font-weight:bold'>{m.group(2)}</h{level}>"
                )
        text = "\n".join(lines)

        text = re.sub(r"\*\*(.+?)\*\*", lambda m: save(f"<b>{m.group(1)}</b>"), text)
        text = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", lambda m: save(f"<i>{m.group(1)}</i>"), text)
        text = re.sub(r"__(.+?)__", lambda m: save(f"<u>{m.group(1)}</u>"), text)
        text = re.sub(
            r"(?<=\s)`(.+?)`(?=\s|[.,!?]|$)",
            lambda m: save(
                f"<code style='background:#1a2a3a; padding:0 4px; "
                f"border-radius:3px; color:#aaddff'>{m.group(1)}</code>"
            ),
            text,
        )

        text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        for key, html in placeholders.items():
            text = text.replace(key, html)

        lines = text.split("\n")
        result = []
        in_bullet = False
        in_numbered = False
        for line in lines:
            bullet_m = re.match(r"^\s*[-*]\s+(.*)", line)
            number_m = re.match(r"^\s*\d+[.)]\s+(.*)", line)
            if bullet_m and not re.match(r"^\s*[-*]\s+$", line):
                if in_numbered:
                    result.append("</ol>")
                    in_numbered = False
                if not in_bullet:
                    result.append("<ul style='margin:2px 0; padding-left:20px;'>")
                    in_bullet = True
                result.append(f"<li style='margin:1px 0'>{bullet_m.group(1)}</li>")
            elif number_m and not re.match(r"^\s*\d+[.)]\s+$", line):
                if in_bullet:
                    result.append("</ul>")
                    in_bullet = False
                if not in_numbered:
                    result.append("<ol style='margin:2px 0; padding-left:20px;'>")
                    in_numbered = True
                result.append(f"<li style='margin:1px 0'>{number_m.group(1)}</li>")
            else:
                if in_bullet:
                    result.append("</ul>")
                    in_bullet = False
                if in_numbered:
                    result.append("</ol>")
                    in_numbered = False
                result.append(line)
        if in_bullet:
            result.append("</ul>")
        if in_numbered:
            result.append("</ol>")
        text = "\n".join(result)

        text = re.sub(r"\n{2,}", "<br><br>", text)
        text = re.sub(r"\n", "<br>", text)
        return text

    def _check_config(self) -> bool:
        from services.secure_config import load_config
        d = load_config()
        return (d.get("gemini_api_key") and "YOUR_" not in d["gemini_api_key"] and
                d.get("openrouter_api_key") and "YOUR_" not in d["openrouter_api_key"] and
                bool(d.get("os_system")))

    def _show_setup(self):
        ov = SetupOverlay(self._container)
        cw = self._container
        ow, oh = 460, 430
        ov.setGeometry(
            (cw.width()  - ow) // 2,
            (cw.height() - oh) // 2,
            ow, oh,
        )
        ov.done.connect(self._on_setup_done)
        ov.show()
        self._overlay = ov

    def _on_setup_done(self, key: str, or_key: str, os_name: str):
        from services.secure_config import save_config
        save_config({
            "gemini_api_key":    key,
            "openrouter_api_key": or_key,
            "os_system":         os_name,
            "camera_index":      0,
        })
        self._ready = True
        if self._overlay:
            self._overlay.hide()
            self._overlay = None
        self._apply_state("LISTENING")
        self.write_log(f"SYS: Initialised. OS={os_name.upper()}. IRIS online.")


class _RootShim:
    def __init__(self, app: QApplication):
        self._app = app
    def mainloop(self):
        self._app.exec()


class IrisUI:
    def __init__(self, size=None):
        self._app = QApplication.instance() or QApplication(sys.argv)
        self._app.setStyle("Fusion")
        self._win = MainWindow()
        self._win.show()
        self.root = _RootShim(self._app)

    def toggle(self):
        self._win.toggle()

    def toggle_mute(self):
        self._win._toggle_mute()

    @property
    def muted(self) -> bool:
        return self._win._muted

    @muted.setter
    def muted(self, v: bool):
        if v != self._win._muted:
            self._win._toggle_mute()

    @property
    def current_file(self) -> str | None:
        return self._win._current_file

    @property
    def on_text_command(self):
        return self._win.on_text_command

    @on_text_command.setter
    def on_text_command(self, cb):
        self._win.on_text_command = cb

    def set_state(self, state: str):
        self._win._state_sig.emit(state)

    def write_log(self, text: str):
        self._win.write_log(text)

    def write_incremental(self, text: str):
        self._win.write_incremental(text)

    def wait_for_api_key(self):
        while not self._win._ready:
            time.sleep(0.1)

    def show_progress(self, task_name: str, total_steps: int):
        self._win._progress_sig.emit("show", 0, total_steps, task_name, 0)

    def update_progress(self, step: int, total: int, message: str, elapsed_secs: float = 0):
        self._win._progress_sig.emit("update", step, total, message, elapsed_secs)

    def complete_progress(self):
        self._win._progress_sig.emit("complete", 0, 0, "", 0)

    def dismiss_progress(self):
        self._win._progress_sig.emit("dismiss", 0, 0, "", 0)

    def push_audit(self, text: str):
        self._win._audit_sig.emit(text)

    def notify(self, title: str, message: str, duration: int = 8):
        self._win._notify_sig.emit(title, message, duration)

    def start_speaking(self):
        self.set_state("SPEAKING")

    def stop_speaking(self):
        if not self.muted:
            self.set_state("LISTENING")
