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

BAR_HEIGHT = 2.5
ROW_GAP = 2.0
PAD_X = 4.0
DEFAULT_IMAGE_HEIGHT = 22.0
DEFAULT_FONT_SIZE = 8.5


@dataclass
class BarRow:
  """One visual row: a label and an optional 0-100 percent fill."""

  label: str
  pct: float | None = None
  """Percent 0-100, or ``None`` for a text-only row (no bar drawn)."""


def make_bar_image(
  rows: list[BarRow],
  height: float = DEFAULT_IMAGE_HEIGHT,
  font_size: float = DEFAULT_FONT_SIZE,
) -> Any:
  """Render rows into a template NSImage suitable for the menu bar.

  Rows are laid out top-to-bottom in list order. The image is marked as a
  template so it adapts to light/dark menu bar appearance.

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
  content_width = max((size.width for size in sizes), default=10.0) + PAD_X * 2
  bar_height = BAR_HEIGHT

  total_height = 0.0
  for index, row in enumerate(rows):
    if index > 0:
      total_height += ROW_GAP
    total_height += text_block + 0.5 + (bar_height if row.pct is not None else 0.0)
  image_height = max(height, total_height)

  image = NSImage.alloc().initWithSize_(NSMakeSize(content_width, image_height))
  image.lockFocus()

  # Draw from the bottom up (AppKit y origin); last row in the list sits lowest.
  y = 2.0
  for row, ns_str in reversed(list(zip(rows, strings, strict=True))):
    if ns_str is not None:
      ns_str.drawAtPoint_withAttributes_((PAD_X, y + bar_height + 0.5), text_attrs)
    bar_height_used = bar_height if row.pct is not None else 0.0
    if row.pct is not None:
      track = NSMakeRect(PAD_X, y, content_width - PAD_X * 2, bar_height)
      NSColor.blackColor().colorWithAlphaComponent_(0.22).set()
      NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(track, 1.0, 1.0).fill()

      pct = max(0.0, min(100.0, row.pct))
      fill_width = (content_width - PAD_X * 2) * (pct / 100.0)
      if fill_width > 0:
        fill = NSMakeRect(PAD_X, y, fill_width, bar_height)
        NSColor.blackColor().set()
        NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(fill, 1.0, 1.0).fill()
    y += text_block + 0.5 + bar_height_used + ROW_GAP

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
