"""Tests for Android platform adaptation, multi-touch gameplay controls, and APK packaging."""

import configparser
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("PAMBARAM_NO_SAVE", "1")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
for p in (str(ROOT), str(SRC)):
    if p not in sys.path:
        sys.path.insert(0, p)

import pygame
from pambaram import settings as settings_store
from pambaram.config import GameState, SCREEN_WIDTH, SCREEN_HEIGHT, TOP_PRESETS
from pambaram.main import Game, _is_android
from pambaram.ui import get_top_card_rects, get_top_select_pill_rects, get_touch_control_layout, _font_has_arrows


def test_android_detection_and_private_storage():
    with tempfile.TemporaryDirectory() as tmp:
        old_priv = os.environ.get("ANDROID_PRIVATE")
        old_arg = os.environ.get("ANDROID_ARGUMENT")
        old_no_save = os.environ.get("PAMBARAM_NO_SAVE")
        try:
            os.environ["ANDROID_PRIVATE"] = tmp
            os.environ["PAMBARAM_NO_SAVE"] = "0"
            assert _is_android() is True
            assert settings_store._is_android() is True
            expected_dir = os.path.join(tmp, "pambaram_data")
            assert settings_store.data_dir() == expected_dir

            payload = settings_store._deepcopy(settings_store.DEFAULTS)
            payload["stats"]["matches"] = 7
            assert settings_store.save(payload) is True
            loaded = settings_store.load()
            assert loaded["stats"]["matches"] == 7
        finally:
            if old_priv is None:
                os.environ.pop("ANDROID_PRIVATE", None)
            else:
                os.environ["ANDROID_PRIVATE"] = old_priv
            if old_arg is None:
                os.environ.pop("ANDROID_ARGUMENT", None)
            else:
                os.environ["ANDROID_ARGUMENT"] = old_arg
            if old_no_save is None:
                os.environ.pop("PAMBARAM_NO_SAVE", None)
            else:
                os.environ["PAMBARAM_NO_SAVE"] = old_no_save
    print("  test_android_detection_and_private_storage OK")


def test_pygame_tobytes_fallback():
    pygame.init()
    font = pygame.font.Font(None, 20)
    orig = getattr(pygame.image, "tobytes", None)
    try:
        if hasattr(pygame.image, "tobytes"):
            delattr(pygame.image, "tobytes")
        res = _font_has_arrows(font)
        assert isinstance(res, bool)
    finally:
        if orig is not None:
            pygame.image.tobytes = orig
    print("  test_pygame_tobytes_fallback OK")


def test_top_select_pill_slot_switching():
    game = Game()
    game.state = GameState.TOP_SELECT
    game.touch_mode = True
    names = list(TOP_PRESETS.keys())
    pills = get_top_select_pill_rects()
    cards = get_top_card_rects(names)

    # Tap P2/AI pill, then tap first card with left click / touch -> sets P2 without right-click
    game.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pills[2].center))
    assert game.active_top_slot == 2
    target_p2 = names[-1]
    game.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=cards[target_p2].center))
    assert game.p2_top_name == target_p2

    # Switch back to P1 pill -> sets P1
    game.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pills[1].center))
    assert game.active_top_slot == 1
    target_p1 = names[0]
    game.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=cards[target_p1].center))
    assert game.p1_top_name == target_p1
    game._draw()
    print("  test_top_select_pill_slot_switching OK")


def test_touch_countdown_and_multitouch_battle():
    game = Game()
    game.touch_mode = True
    game._start_match()
    layout = get_touch_control_layout()
    win_w, win_h = game.window.get_size()

    def to_norm(pt):
        scale, _, _, ox, oy = game._view_transform()
        return ((pt[0] * scale + ox) / win_w, (pt[1] * scale + oy) / win_h)

    # Emulated touch mouse event inside PLAYING must not double-trigger pause/drag
    game.handle_event(SimpleNamespace(type=pygame.MOUSEBUTTONDOWN, button=1, pos=layout["pause_rect"].center, touch=True))
    assert game.state == GameState.PLAYING

    # Drag with finger then release locks P1 power & adjusts aim
    finger_down = pygame.FINGERDOWN
    finger_motion = pygame.FINGERMOTION
    finger_up = pygame.FINGERUP
    s_nx, s_ny = to_norm((600, 450))
    m_nx, m_ny = to_norm((500, 450))
    game.handle_event(SimpleNamespace(type=finger_down, x=s_nx, y=s_ny, finger_id=10))
    game.handle_event(SimpleNamespace(type=finger_motion, x=m_nx, y=m_ny, finger_id=10))
    game.handle_event(SimpleNamespace(type=finger_up, x=m_nx, y=m_ny, finger_id=10))
    assert game.launch_lock[1] is not None

    # Test LOCK POWER button separately
    game._start_match()
    lx, ly = to_norm(layout["lock_rect"].center)
    game.handle_event(SimpleNamespace(type=finger_down, x=lx, y=ly, finger_id=11))
    assert game.launch_lock[1] is not None

    # Launch tops cleanly, then test simultaneous virtual stick (finger 1) + DASH (finger 2)
    game._begin_fight()
    assert game.match_started is True
    scx, scy = layout["stick_center"]
    stick_right = (scx + layout["stick_radius"], scy)
    srx, sry = to_norm(stick_right)
    game.handle_event(SimpleNamespace(type=finger_down, x=srx, y=sry, finger_id=1))
    assert game.touch_steer[0] > 0.9
    assert abs(game.touch_steer[1]) < 0.05

    dx, dy = to_norm(layout["dash_rect"].center)
    game.handle_event(SimpleNamespace(type=finger_down, x=dx, y=dy, finger_id=2))
    assert game.touch_dash_queued is True

    prev_spin = game.p1.spin
    game._update_gameplay(0.016)
    assert game.p1.is_dashing is True
    assert game.p1.spin < prev_spin
    assert game.touch_dash_queued is False

    # Releasing finger 1 resets joystick without crashing; tapping pause pauses match
    game.handle_event(SimpleNamespace(type=finger_up, x=srx, y=sry, finger_id=1))
    game.handle_event(SimpleNamespace(type=finger_up, x=dx, y=dy, finger_id=2))
    assert game.touch_steer == (0.0, 0.0)
    game._draw()

    px, py = to_norm(layout["pause_rect"].center)
    game.handle_event(SimpleNamespace(type=finger_down, x=px, y=py, finger_id=3))
    assert game.state == GameState.PAUSED
    game._draw()
    print("  test_touch_countdown_and_multitouch_battle OK")


def test_android_back_button_navigation():
    ac_back = getattr(pygame, "K_AC_BACK", None)
    assert ac_back is not None
    game = Game()
    game._start_match()
    assert game.state == GameState.PLAYING

    game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=ac_back))
    assert game.state == GameState.PAUSED

    game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=ac_back))
    assert game.state == GameState.PLAYING

    game.state = GameState.ARENA_SELECT
    game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=ac_back))
    assert game.state == GameState.TOP_SELECT

    game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=ac_back))
    assert game.state == GameState.MENU

    game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=ac_back))
    assert game.running is False
    print("  test_android_back_button_navigation OK")


def test_android_assets_spec_recipe_and_ci():
    import scripts.prep_android as prep_android

    with tempfile.TemporaryDirectory() as tmp:
        icon_p, splash_p = prep_android.prepare_assets(Path(tmp))
        assert icon_p.is_file() and icon_p.stat().st_size > 100
        assert splash_p.is_file() and splash_p.stat().st_size > 100
        icon_s = pygame.image.load(str(icon_p))
        splash_s = pygame.image.load(str(splash_p))
        assert icon_s.get_size() == (512, 512)
        assert splash_s.get_size() == (SCREEN_WIDTH, SCREEN_HEIGHT)

    from pambaram import __version__ as pkg_version

    cp = configparser.ConfigParser(interpolation=None)
    cp.read(ROOT / "buildozer.spec", encoding="utf-8")
    assert cp.get("app", "version") == pkg_version
    assert cp.get("app", "orientation") == "landscape"
    assert cp.get("app", "fullscreen") == "1"
    assert cp.get("app", "p4a.branch") == "v2024.01.21"
    assert cp.get("app", "p4a.bootstrap") == "sdl2"
    assert cp.get("app", "p4a.local_recipes") == "./android/recipes"
    assert "python3" in cp.get("app", "requirements")
    assert "pygame" in cp.get("app", "requirements")

    recipe_text = (ROOT / "android" / "recipes" / "pygame" / "__init__.py").read_text(encoding="utf-8")
    assert "version = '2.6.1'" in recipe_text
    assert "simd_blitters_sse2.c" in recipe_text
    assert "simd_blitters_avx2.c" in recipe_text

    sdl_img_recipe = (ROOT / "android" / "recipes" / "sdl2_image" / "__init__.py").read_text(encoding="utf-8")
    assert "version = '2.8.2'" in sdl_img_recipe
    assert "--depth" in sdl_img_recipe
    assert (ROOT / "android" / "recipes" / "sdl2_image" / "enable-webp.patch").is_file()

    jpeg_recipe = (ROOT / "android" / "recipes" / "jpeg" / "__init__.py").read_text(encoding="utf-8")
    assert "version = '2.0.1'" in jpeg_recipe
    assert "-DCMAKE_POLICY_VERSION_MINIMUM=3.5" in jpeg_recipe
    assert "'-rf'" in jpeg_recipe

    action_text = (ROOT / ".github" / "actions" / "build-apk" / "action.yml").read_text(encoding="utf-8")
    apk_ci = (ROOT / ".github" / "workflows" / "build-apk.yml").read_text(encoding="utf-8")
    pages_ci = (ROOT / ".github" / "workflows" / "deploy-pages.yml").read_text(encoding="utf-8")
    rel_ci = (ROOT / ".github" / "workflows" / "release-binaries.yml").read_text(encoding="utf-8")

    for yml in (action_text, apk_ci, pages_ci, rel_ci):
        low = yml.lower()
        assert "buildozer-action" not in low
        assert "docker run" not in low
        assert "uses: docker" not in low
        assert "docker/" not in low
        assert "container:" not in low
        assert "yes | buildozer" not in low

    assert "buildozer -v android debug" in action_text
    assert "scripts/prep_android.py" in action_text
    assert "PYTHONFORANDROID_PREREQUISITES_INSTALL_INTERACTIVE" in action_text
    assert "CMAKE_POLICY_VERSION_MINIMUM" in action_text
    assert "VIRTUAL_ENV" in action_text
    assert "libtool" in action_text
    assert "setuptools<80" in action_text
    assert "./.github/actions/build-apk" in apk_ci
    assert "tests/test_android.py" in pages_ci
    assert "./.github/actions/build-apk" in rel_ci
    assert "Pambaram-web.zip" in rel_ci
    assert "Pambaram-android.apk" in rel_ci
    assert "softprops/action-gh-release@v2" in rel_ci
    assert "softprops/action-gh-release@v2" not in apk_ci
    print("  test_android_assets_spec_recipe_and_ci OK")


if __name__ == "__main__":
    print("Running Android & touch tests...")
    test_android_detection_and_private_storage()
    test_pygame_tobytes_fallback()
    test_top_select_pill_slot_switching()
    test_touch_countdown_and_multitouch_battle()
    test_android_back_button_navigation()
    test_android_assets_spec_recipe_and_ci()
    print("All Android & touch tests passed!")
