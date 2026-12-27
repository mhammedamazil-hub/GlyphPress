"""Colour themes. A theme only carries colour; layout belongs to templates."""

from __future__ import annotations

from dataclasses import dataclass, field, fields, replace

from ..errors import SpecError, suggest
from ..utils import hex_color, luminance, mix, readable_on


@dataclass(frozen=True)
class Theme:
    name: str = "custom"
    primary: str = "#14213d"
    secondary: str = "#3d5a80"
    accent: str = "#c9973f"
    text: str = "#1c2434"
    muted: str = "#667085"
    background: str = "#ffffff"
    surface: str = "#f4f6fa"
    border: str = "#d8dee9"
    success: str = "#1f8a5b"
    warning: str = "#b7791f"
    danger: str = "#c0392b"
    info: str = "#2b6cb0"
    chart: tuple = field(default=("#14213d", "#c9973f", "#3d5a80", "#8aa4c8", "#7a5c2e", "#b9c4d6"))

    @property
    def dark(self) -> bool:
        return luminance(self.background) < 0.2

    def color(self, name, default: str | None = None) -> str:
        """Resolve a theme role ('accent') or any CSS colour to hex."""
        if name is None:
            return default or self.text
        if isinstance(name, str) and name in COLOR_ROLES:
            return getattr(self, name)
        return hex_color(name)

    def tint(self, color: str, amount: float = 0.88) -> str:
        """A soft version of ``color`` that suits this theme's background."""
        return mix(self.color(color), self.background, amount)

    def on(self, background: str) -> str:
        return readable_on(self.color(background))

    def series(self, index: int) -> str:
        return self.chart[index % len(self.chart)]

    def customise(self, colors: dict | None) -> "Theme":
        if not colors:
            return self
        changes = {}
        for key, value in colors.items():
            if key == "chart":
                changes[key] = tuple(hex_color(v) for v in value)
            elif key in COLOR_ROLES:
                changes[key] = hex_color(value)
            else:
                raise SpecError(f"Unknown theme color '{key}'.{suggest(key, [*COLOR_ROLES, 'chart'])}")
        if ("primary" in changes or "accent" in changes) and "chart" not in changes:
            p, a = changes.get("primary", self.primary), changes.get("accent", self.accent)
            changes["chart"] = (p, a, mix(p, "#ffffff", 0.35), mix(a, "#ffffff", 0.4), mix(p, "#000000", 0.3), mix(p, "#ffffff", 0.65))
        return replace(self, **changes)


COLOR_ROLES = [f.name for f in fields(Theme) if f.name not in ("name", "chart")]

THEMES: dict[str, Theme] = {
    t.name: t
    for t in (
        Theme("midnight"),
        Theme("ocean", "#0b4f6c", "#197278", "#01a7c2", "#12303b", "#5b7886", surface="#eef7f9", border="#cfe3e9",
              chart=("#0b4f6c", "#01a7c2", "#f2a541", "#197278", "#8ecae6", "#5b7886")),
        Theme("forest", "#1f4d3a", "#4a7c59", "#d08c3c", "#1d2b24", "#63756b", surface="#f1f5ef", border="#d3dfd2",
              chart=("#1f4d3a", "#d08c3c", "#6fa67f", "#a9c5a0", "#8c5e2a", "#3f6f8a")),
        Theme("ember", "#8c2f1b", "#d1495b", "#edae49", "#2b1c18", "#80695f", surface="#fcf4ee", border="#efd9cc",
              chart=("#8c2f1b", "#edae49", "#d1495b", "#5c4742", "#f3c98b", "#30638e")),
        Theme("slate", "#334155", "#64748b", "#0ea5e9", "#1e293b", "#64748b", surface="#f5f7fa", border="#dbe2ea",
              chart=("#334155", "#0ea5e9", "#94a3b8", "#f59e0b", "#10b981", "#64748b")),
        Theme("violet", "#4c1d95", "#7c3aed", "#ec4899", "#221a35", "#6f6787", surface="#f6f3fd", border="#e0d8f5",
              chart=("#5b21b6", "#ec4899", "#a78bfa", "#22b8cf", "#f59f00", "#8b82a7")),
        Theme("cobalt", "#1d3fbb", "#3b82f6", "#ff6b35", "#141b34", "#667094", surface="#f1f5ff", border="#d5dffa",
              chart=("#1d3fbb", "#ff6b35", "#60a5fa", "#14b8a6", "#fbbf24", "#93a3d1")),
        Theme("mono", "#111111", "#444444", "#111111", "#1a1a1a", "#757575", surface="#f5f5f5", border="#dcdcdc",
              chart=("#111111", "#8a8a8a", "#4d4d4d", "#bdbdbd", "#2e2e2e", "#d9d9d9")),
        Theme("sand", "#5c4632", "#a47e58", "#c8553d", "#33291f", "#857465", "#fdfaf5", "#f5eee3", "#e4d8c6",
              chart=("#5c4632", "#c8553d", "#a47e58", "#588b8b", "#ddb892", "#8d6b4b")),
        Theme("rose", "#9d174d", "#be5a83", "#0f766e", "#33141f", "#8a6472", surface="#fdf3f6", border="#f1d6df",
              chart=("#9d174d", "#0f766e", "#e08aab", "#f2b880", "#5f6f94", "#c9a0b0")),
        Theme("noir", "#f4f1ea", "#a8a29a", "#ff5a36", "#ebe7df", "#98938b", "#141416", "#202024", "#38383e",
              "#4ade80", "#fbbf24", "#f87171", "#60a5fa", ("#ff5a36", "#f4f1ea", "#7dd3c0", "#f2c14e", "#8f8a82", "#5f7fff")),
        Theme("nightfall", "#dbe7ff", "#8fa8d6", "#5eead4", "#e2e8f5", "#93a1bd", "#0f172a", "#1b2540", "#33415f",
              "#4ade80", "#fbbf24", "#f87171", "#60a5fa", ("#5eead4", "#818cf8", "#fbbf24", "#f472b6", "#93c5fd", "#a3b3cf")),
    )
}


def get_theme(value) -> Theme:
    """Accept a theme name, a Theme, or a dict {'base': 'ocean', 'primary': '#...'}."""
    if isinstance(value, Theme):
        return value
    if isinstance(value, dict):
        colors = dict(value)
        base = get_theme(colors.pop("base", "midnight"))
        name = colors.pop("name", "custom")
        return replace(base.customise(colors), name=name)
    key = str(value).lower().strip()
    if key not in THEMES:
        raise SpecError(f"Unknown theme '{value}'.{suggest(key, THEMES)}")
    return THEMES[key]
