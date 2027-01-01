"""Menubar visualization: NSImage-based stat bars (macOS only).

Generalized from the original make_2 experiment: renders one image with
N rows, each row a monospaced label above a small progress bar. Importing
this module requires AppKit, so only ``app.py`` (the rumps UI layer) may
import it — platform-neutral modules never do.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

try:  # pragma: no cover - exercised only on macOS
  from AppKit import (
    NSBezierPath,
    NSColor,
    NSFont,
    NSFontAttributeName,
    NSForegroundColorAttributeName,
    NSImage,
    NSMakeRect,
    NSMakeSize,
    NSString,
  )
except ImportError as exc:  # pragma: no cover
  raise RuntimeError("ollama-stats requires macOS (AppKit is unavailable)") from exc

Y_ORIGIN = 0.75
BAR_HEIGHT = 5
ROW_GAP = 0.5
PAD_X = 4.0
INLINE_GAP = 4.0
INLINE_BAR_WIDTH = 30.0
DEFAULT_IMAGE_HEIGHT = 22.0
DEFAULT_FONT_SIZE = 10


@dataclass
class BarRow:
  """One visual row: a label and an optional 0-100 percent fill."""

  label: str
  pct: float | None = None
  """Percent 0-100, or ``None`` for a text-only row (no bar drawn)."""
  inline: bool = False
  """When True, the bar is drawn beside the label on one text line instead
  of below it."""


def make_bar_image(
  rows: list[BarRow],
  height: float = DEFAULT_IMAGE_HEIGHT,
  font_size: float = DEFAULT_FONT_SIZE,
) -> Any:
  """Render rows into a template NSImage suitable for the menu bar.

  Rows are laid out top-to-bottom in list order. An inline row draws its
  bar beside the label on one text line (bars share a common left edge so
  they stay comparable); otherwise the bar sits below the label. The image
  is marked as a template so it adapts to light/dark menu bar appearance.

  Args:
    rows: Visual rows to draw, top row first.
    height: Image height in points (menu bar default ≈ 22).
    font_size: Label font size.

  Returns:
    A rendered ``NSImage``.
  """
  font = NSFont.monospacedDigitSystemFontOfSize_weight_(font_size, 0.5)
  text_attrs = {
    NSFontAttributeName: font,
    NSForegroundColorAttributeName: NSColor.blackColor(),
  }

  strings = [NSString.stringWithString_(row.label) for row in rows]
  sizes = [s.sizeWithAttributes_(text_attrs) for s in strings]

  text_block = max((size.height for size in sizes), default=font_size)
  bar_height = BAR_HEIGHT

  def row_height(row: BarRow) -> float:
    """Inline/text-only rows are one text line; a stacked bar row is two."""
    if row.inline:
      return text_block
    return text_block + 0.5 + (bar_height if row.pct is not None else 0.0)

  # Inline rows share one label column, sized by the widest inline label,
  # so their bars line up and stay directly comparable.
  label_column = max(
    (size.width for row, size in zip(rows, sizes, strict=True) if row.inline),
    default=0.0,
  )
  inline_row_width = PAD_X + label_column + INLINE_GAP + INLINE_BAR_WIDTH + PAD_X
  content_width = max(
    (
      inline_row_width if row.inline else size.width + PAD_X * 2
      for row, size in zip(rows, sizes, strict=True)
    ),
    default=10.0,
  )

  total_height = 0.0
  for index, row in enumerate(rows):
    if index > 0:
      total_height += ROW_GAP
    total_height += row_height(row)
  image_height = max(height, total_height)

  image = NSImage.alloc().initWithSize_(NSMakeSize(content_width, image_height))
  image.lockFocus()

  # Draw from the bottom up (AppKit y origin); last row in the list sits lowest.
  y = Y_ORIGIN
  for row, ns_str in reversed(list(zip(rows, strings, strict=True))):
    if row.inline:
      # Label on the left; the bar beside it is centered on the text line.
      ns_str.drawAtPoint_withAttributes_((PAD_X, y), text_attrs)
    else:
      ns_str.drawAtPoint_withAttributes_((PAD_X, y + bar_height + 0.5), text_attrs)
    if row.pct is not None:
      bar_x = PAD_X + label_column + INLINE_GAP if row.inline else PAD_X
      bar_width = INLINE_BAR_WIDTH if row.inline else content_width - PAD_X * 2
      bar_y = y + (text_block - bar_height) / 2 if row.inline else y
      track = NSMakeRect(bar_x, bar_y, bar_width, bar_height)
      NSColor.blackColor().colorWithAlphaComponent_(0.22).set()
      NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(track, 1.0, 1.0).fill()

      pct = max(0.0, min(100.0, row.pct))
      fill_width = bar_width * (pct / 100.0)
      if fill_width > 0:
        fill = NSMakeRect(bar_x, bar_y, fill_width, bar_height)
        NSColor.blackColor().set()
        NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(fill, 1.0, 1.0).fill()
    y += row_height(row) + ROW_GAP

  image.unlockFocus()
  image.setTemplate_(True)
  return image


# Plain-text fallbacks for environments where the status item is unavailable.


def title_text_for_no_key() -> str:
  """Menubar title when no API key is configured."""
  return "🦙 no key"


def title_text_for_error(detail: str) -> str:
  """Menubar title for an error state."""
  return f"🦙 err: {detail}"


def title_text_for_snapshot(
  total_available_usd: float, credit_plan: bool, session_pct: float | None = None
) -> str:
  """Menubar title fallback (used when the image visual is unavailable)."""
  if credit_plan:
    return f"🦙 ${total_available_usd:.2f}"
  pct = session_pct if session_pct is not None else total_available_usd
  return f"🦙 {pct:.0f}%"
