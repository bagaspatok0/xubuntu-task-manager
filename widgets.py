"""Custom antialiased PyQt6 charts and KPI widgets."""

from __future__ import annotations

from typing import List, Optional, Sequence, Tuple

from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from theme import DARK_PALETTE, ThemePalette


def _usage_color(percent: float, palette: ThemePalette) -> QColor:
    if percent >= 85.0:
        return QColor(palette.accent_rose)
    if percent >= 60.0:
        return QColor(palette.accent_amber)
    return QColor(palette.accent_emerald)


class SparklineWidget(QWidget):
    """Minimalist live sparkline with soft gradient fill."""

    def __init__(self, accent_hex: str = "#38bdf8", max_value: float = 100.0, parent=None) -> None:
        super().__init__(parent)
        self._values: List[float] = [0.0] * 30
        self._accent = QColor(accent_hex)
        self._max_value = max_value
        self.setMinimumHeight(34)
        self.setMaximumHeight(42)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_accent(self, accent_hex: str) -> None:
        self._accent = QColor(accent_hex)
        self.update()

    def set_values(self, values: Sequence[float], max_value: Optional[float] = None) -> None:
        self._values = list(values) if values else [0.0]
        if max_value is not None:
            self._max_value = max(1.0, max_value)
        self.update()

    def paintEvent(self, event) -> None:
        if len(self._values) < 2:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        pad = 2.0
        usable_w = max(1.0, w - pad * 2)
        usable_h = max(1.0, h - pad * 2)
        peak = max(self._max_value, max(self._values) or 1.0)

        points: List[QPointF] = []
        n = len(self._values)
        for idx, val in enumerate(self._values):
            x = pad + (idx / max(1, n - 1)) * usable_w
            ratio = min(1.0, max(0.0, val / peak))
            y = pad + (1.0 - ratio) * usable_h
            points.append(QPointF(x, y))

        line_path = QPainterPath(points[0])
        for pt in points[1:]:
            line_path.lineTo(pt)

        fill_path = QPainterPath(line_path)
        fill_path.lineTo(QPointF(points[-1].x(), h - pad))
        fill_path.lineTo(QPointF(points[0].x(), h - pad))
        fill_path.closeSubpath()

        grad = QLinearGradient(0, 0, 0, h)
        c_top = QColor(self._accent)
        c_top.setAlpha(75)
        c_bot = QColor(self._accent)
        c_bot.setAlpha(4)
        grad.setColorAt(0.0, c_top)
        grad.setColorAt(1.0, c_bot)
        painter.fillPath(fill_path, grad)

        pen = QPen(self._accent, 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawPath(line_path)


class KpiCard(QFrame):
    """Compact dashboard summary card with title, value, subtitle, and sparkline."""

    def __init__(
        self,
        title: str,
        accent_hex: str,
        show_sparkline: bool = True,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)

        top_row = QHBoxLayout()
        self.title_label = QLabel(title)
        self.title_label.setObjectName("CardTitle")
        top_row.addWidget(self.title_label)
        top_row.addStretch()

        self.dot_label = QLabel("●")
        self.dot_label.setStyleSheet(f"color: {accent_hex}; font-size: 11px;")
        top_row.addWidget(self.dot_label)
        layout.addLayout(top_row)

        self.value_label = QLabel("0%")
        self.value_label.setObjectName("CardValue")
        layout.addWidget(self.value_label)

        self.sub_label = QLabel("—")
        self.sub_label.setObjectName("CardSub")
        layout.addWidget(self.sub_label)

        self.sparkline: Optional[SparklineWidget] = None
        if show_sparkline:
            self.sparkline = SparklineWidget(accent_hex=accent_hex)
            layout.addWidget(self.sparkline)

    def update_card(
        self,
        value_text: str,
        sub_text: str,
        history: Optional[Sequence[float]] = None,
        max_value: Optional[float] = None,
    ) -> None:
        self.value_label.setText(value_text)
        self.sub_label.setText(sub_text)
        if self.sparkline is not None and history is not None:
            self.sparkline.set_values(history, max_value=max_value)

    def set_accent(self, accent_hex: str) -> None:
        self.dot_label.setStyleSheet(f"color: {accent_hex}; font-size: 11px;")
        if self.sparkline is not None:
            self.sparkline.set_accent(accent_hex)


class AreaChartWidget(QFrame):
    """Real-time area chart supporting 1 or 2 data series with gridlines."""

    def __init__(
        self,
        title: str,
        primary_label: str,
        primary_color: str,
        secondary_label: Optional[str] = None,
        secondary_color: Optional[str] = None,
        fixed_max: Optional[float] = 100.0,
        unit: str = "%",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._palette = DARK_PALETTE
        self._fixed_max = fixed_max
        self._unit = unit
        self._primary_series: List[float] = [0.0] * 60
        self._secondary_series: Optional[List[float]] = [0.0] * 60 if secondary_label else None
        self._primary_color = QColor(primary_color)
        self._secondary_color = QColor(secondary_color) if secondary_color else None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(8)

        header = QHBoxLayout()
        self.title_label = QLabel(title)
        self.title_label.setObjectName("CardTitle")
        header.addWidget(self.title_label)
        header.addStretch()

        self.legend_primary = QLabel(f"● {primary_label}: 0")
        self.legend_primary.setStyleSheet(f"color: {primary_color}; font-weight: 600; font-size: 12px;")
        header.addWidget(self.legend_primary)

        self.legend_secondary: Optional[QLabel] = None
        if secondary_label and secondary_color:
            self.legend_secondary = QLabel(f"● {secondary_label}: 0")
            self.legend_secondary.setStyleSheet(
                f"color: {secondary_color}; font-weight: 600; font-size: 12px; margin-left: 12px;"
            )
            header.addWidget(self.legend_secondary)

        outer.addLayout(header)

        self.canvas = _ChartCanvas(self)
        self.canvas.setMinimumHeight(155)
        self.canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        outer.addWidget(self.canvas)

        self._primary_name = primary_label
        self._secondary_name = secondary_label

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.canvas.update()

    def set_colors(self, primary_hex: str, secondary_hex: Optional[str] = None) -> None:
        self._primary_color = QColor(primary_hex)
        self.legend_primary.setStyleSheet(f"color: {primary_hex}; font-weight: 600; font-size: 12px;")
        if secondary_hex and self.legend_secondary is not None:
            self._secondary_color = QColor(secondary_hex)
            self.legend_secondary.setStyleSheet(
                f"color: {secondary_hex}; font-weight: 600; font-size: 12px; margin-left: 12px;"
            )
        self.canvas.update()

    def update_series(
        self,
        primary: Sequence[float],
        primary_readout: str,
        secondary: Optional[Sequence[float]] = None,
        secondary_readout: Optional[str] = None,
    ) -> None:
        self._primary_series = list(primary) if primary else [0.0]
        self.legend_primary.setText(f"● {self._primary_name}: {primary_readout}")
        if secondary is not None and self.legend_secondary is not None:
            self._secondary_series = list(secondary) if secondary else [0.0]
            self.legend_secondary.setText(f"● {self._secondary_name}: {secondary_readout or ''}")
        self.canvas.update()


class _ChartCanvas(QWidget):
    """Internal drawing surface for AreaChartWidget."""

    def __init__(self, owner: AreaChartWidget) -> None:
        super().__init__(owner)
        self._owner = owner

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        p = self._owner._palette
        w = float(self.width())
        h = float(self.height())
        left_pad = 8.0
        right_pad = 8.0
        top_pad = 8.0
        bot_pad = 8.0
        usable_w = max(1.0, w - left_pad - right_pad)
        usable_h = max(1.0, h - top_pad - bot_pad)

        # Horizontal gridlines
        grid_pen = QPen(QColor(p.grid_line), 1.0, Qt.PenStyle.DashLine)
        painter.setPen(grid_pen)
        for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
            y = top_pad + frac * usable_h
            painter.drawLine(QPointF(left_pad, y), QPointF(w - right_pad, y))

        # Determine Y-axis ceiling
        all_vals = list(self._owner._primary_series)
        if self._owner._secondary_series:
            all_vals.extend(self._owner._secondary_series)
        if self._owner._fixed_max is not None:
            y_max = self._owner._fixed_max
        else:
            raw_peak = max(all_vals) if all_vals else 1.0
            y_max = max(1024.0, raw_peak * 1.18)

        if self._owner._secondary_series and self._owner._secondary_color:
            self._draw_series(
                painter,
                self._owner._secondary_series,
                self._owner._secondary_color,
                y_max,
                left_pad,
                top_pad,
                usable_w,
                usable_h,
                h - bot_pad,
                fill_alpha=45,
            )

        self._draw_series(
            painter,
            self._owner._primary_series,
            self._owner._primary_color,
            y_max,
            left_pad,
            top_pad,
            usable_w,
            usable_h,
            h - bot_pad,
            fill_alpha=75,
        )

    @staticmethod
    def _draw_series(
        painter: QPainter,
        values: List[float],
        color: QColor,
        y_max: float,
        left_pad: float,
        top_pad: float,
        usable_w: float,
        usable_h: float,
        bottom_y: float,
        fill_alpha: int,
    ) -> None:
        if len(values) < 2:
            return
        n = len(values)
        points: List[QPointF] = []
        for idx, val in enumerate(values):
            x = left_pad + (idx / max(1, n - 1)) * usable_w
            ratio = min(1.0, max(0.0, val / max(1e-6, y_max)))
            y = top_pad + (1.0 - ratio) * usable_h
            points.append(QPointF(x, y))

        line_path = QPainterPath(points[0])
        for pt in points[1:]:
            line_path.lineTo(pt)

        fill_path = QPainterPath(line_path)
        fill_path.lineTo(QPointF(points[-1].x(), bottom_y))
        fill_path.lineTo(QPointF(points[0].x(), bottom_y))
        fill_path.closeSubpath()

        grad = QLinearGradient(0, top_pad, 0, bottom_y)
        c_top = QColor(color)
        c_top.setAlpha(fill_alpha)
        c_bot = QColor(color)
        c_bot.setAlpha(5)
        grad.setColorAt(0.0, c_top)
        grad.setColorAt(1.0, c_bot)
        painter.fillPath(fill_path, grad)

        pen = QPen(color, 2.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawPath(line_path)


class CoreBarGrid(QFrame):
    """Displays per-core CPU utilization as sleek progress bars."""

    def __init__(self, core_count: int, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._palette = DARK_PALETTE
        self._bars: List[Tuple[QLabel, _CoreBar, QLabel]] = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(10)

        title = QLabel("CPU Cores")
        title.setObjectName("CardTitle")
        outer.addWidget(title)

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(8)
        cols = 2 if core_count <= 8 else 4
        if core_count <= 2:
            cols = core_count

        for i in range(core_count):
            row_w = QWidget()
            row_l = QHBoxLayout(row_w)
            row_l.setContentsMargins(0, 0, 0, 0)
            row_l.setSpacing(8)

            lbl = QLabel(f"C{i}")
            lbl.setFixedWidth(26)
            lbl.setObjectName("CardSub")

            bar = _CoreBar()
            pct = QLabel("0.0%")
            pct.setFixedWidth(44)
            pct.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            pct.setObjectName("CardSub")

            row_l.addWidget(lbl)
            row_l.addWidget(bar, 1)
            row_l.addWidget(pct)
            grid.addWidget(row_w, i // cols, i % cols)
            self._bars.append((lbl, bar, pct))

        outer.addLayout(grid)

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        for _, bar, _ in self._bars:
            bar.set_palette(palette)

    def update_cores(self, per_core: Sequence[float]) -> None:
        for idx, (_, bar, pct_lbl) in enumerate(self._bars):
            val = per_core[idx] if idx < len(per_core) else 0.0
            bar.set_value(val)
            pct_lbl.setText(f"{val:.0f}%")


class _CoreBar(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._value = 0.0
        self._palette = DARK_PALETTE
        self.setFixedHeight(10)
        self.setMinimumWidth(60)

    def set_palette(self, palette: ThemePalette) -> None:
        self._palette = palette
        self.update()

    def set_value(self, value: float) -> None:
        self._value = min(100.0, max(0.0, value))
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0, 0, float(self.width()), float(self.height()))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(self._palette.bg_elevated))
        painter.drawRoundedRect(rect, 5.0, 5.0)

        fill_w = max(0.0, (self._value / 100.0) * rect.width())
        if fill_w > 0.5:
            fill_rect = QRectF(0, 0, fill_w, rect.height())
            painter.setBrush(_usage_color(self._value, self._palette))
            painter.drawRoundedRect(fill_rect, 5.0, 5.0)
