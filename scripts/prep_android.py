"""Generate Android launcher icon and presplash images procedurally for Buildozer.

Pambaram generates all artwork in Python with Pygame, so no static PNG files
live in git. Run this script before invoking `buildozer android debug`.
"""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "android"


def prepare_assets(out_dir: Path = DEFAULT_OUT) -> tuple[Path, Path]:
    """Render `icon.png` (512x512) and `presplash.png` (1200x800) into out_dir."""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

    src_dir = str(ROOT / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)

    import pygame
    from pambaram.config import ARENA_CENTER, COLORS, SCREEN_HEIGHT, SCREEN_WIDTH, get_font
    from pambaram.top_art import make_icon
    from pambaram.ui import draw_text

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    icon_path = out_dir / "icon.png"
    presplash_path = out_dir / "presplash.png"

    was_init = pygame.get_init()
    if not was_init:
        pygame.init()
    try:
        icon_surf = make_icon(512)
        pygame.image.save(icon_surf, str(icon_path))

        splash = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        splash.fill(COLORS["bg_dark"])
        for i in range(8):
            r = 100 + i * 80
            pygame.draw.circle(splash, (22 + i * 2, 20 + i * 2, 34 + i * 3), ARENA_CENTER, r, 1)

        emblem = make_icon(220)
        splash.blit(emblem, emblem.get_rect(center=(SCREEN_WIDTH // 2, 290)))
        draw_text(splash, "PAMBARAM", get_font(76, bold=True), COLORS["accent_gold"],
                  (SCREEN_WIDTH // 2, 470), shadow=True)
        draw_text(splash, "SPINNING TOP BATTLE ARENA", get_font(22, family="semibold"),
                  COLORS["text_gray"], (SCREEN_WIDTH // 2, 535))
        draw_text(splash, "LOADING...", get_font(16, family="semibold"),
                  COLORS["text_dim"], (SCREEN_WIDTH // 2, 635))
        pygame.image.save(splash, str(presplash_path))
    finally:
        if not was_init:
            pygame.quit()

    return icon_path, presplash_path


def main():
    parser = argparse.ArgumentParser(description="Generate Android icon and presplash PNGs for Buildozer.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT, help="Destination directory (default: android/)")
    args = parser.parse_args()
    icon_path, presplash_path = prepare_assets(args.out_dir)
    print(f"Generated {icon_path} and {presplash_path}")


if __name__ == "__main__":
    main()
