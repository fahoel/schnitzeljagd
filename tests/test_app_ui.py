"""UI smoke test. Needs a display (xvfb-run on a headless Linux)."""

from src.main import SchnitzeljagdApp
from src.utils.config import Config
from tests.fakes import MARKTKIRCHE, make_service


def test_tabs_render_state_and_navigate(tmp_path, monkeypatch):
    monkeypatch.setattr(SchnitzeljagdApp, "user_data_dir", str(tmp_path))
    service, gps, _ = make_service(tmp_path)
    app = SchnitzeljagdApp(app_config=Config(), service=service)
    navigation = app.build()
    screens = navigation.ids.tab_manager
    assert screens.screen_names == ["map", "camera", "gallery", "progress"]

    app.on_start()
    gps.fix(*MARKTKIRCHE)
    camera = screens.get_screen("camera")
    camera.rows["marktkirche"][1].dispatch("on_release")

    assert "completed! +10" in camera.status.text
    assert camera.rows["marktkirche"][1].disabled
    assert len(screens.get_screen("gallery").photo_list.children) == 1
    assert "1 of 3" in screens.get_screen("progress").summary.text
    for name in screens.screen_names:
        navigation.switch_tab(name)
        assert screens.current == name

    app.on_stop()
    assert not gps.running
