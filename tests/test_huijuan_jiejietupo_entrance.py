"""绘卷探索结束后，轮询关闭晚弹出的章节入口并重试识别结界突破。"""

import pytest

import src.package.huijuan as hj
from src.package.huijuan import HuiJuan
from src.utils.exception import GUIStopException
from src.utils.point import Point


def _make_huijuan(check_clicks: list):
    obj = object.__new__(HuiJuan)
    quit_asset = object()
    obj.global_assets = type("Global", (), {"IMAGE_QUIT": quit_asset})()

    def check_click(asset, point_type="center"):
        check_clicks.append((asset, point_type))
        return True

    obj.check_click = check_click
    return obj, quit_asset


def _patch_title(monkeypatch, title_open: list[bool]):
    class FakeRuleImage:
        def __init__(self, asset):
            self.asset = asset

        def match(self, *args, **kwargs):
            return title_open.pop(0)

    monkeypatch.setattr(hj, "RuleImage", FakeRuleImage)
    monkeypatch.setattr(hj, "load_asset", lambda *args, **kwargs: [])
    monkeypatch.setattr(hj, "get_image_asset", lambda *args, **kwargs: "title_28")


def _patch_idle(monkeypatch, sleeps: list):
    monkeypatch.setattr(hj, "sleep", lambda *args, **kwargs: sleeps.append(args))
    hj.event_thread.clear()


def test_close_tansuo_closes_when_title_present(monkeypatch):
    clicks: list = []
    obj, quit_asset = _make_huijuan(clicks)
    _patch_title(monkeypatch, [True])

    assert obj.close_tansuo() is True
    assert clicks == [(quit_asset, "center")]


def test_close_tansuo_skips_when_title_absent(monkeypatch):
    clicks: list = []
    obj, _quit_asset = _make_huijuan(clicks)
    _patch_title(monkeypatch, [False])

    assert obj.close_tansuo() is False
    assert clicks == []


def test_wait_closes_late_title_then_returns_entrance(monkeypatch):
    clicks: list = []
    sleeps: list = []
    obj, quit_asset = _make_huijuan(clicks)
    _patch_title(monkeypatch, [True, True, False])
    _patch_idle(monkeypatch, sleeps)
    scenes = [None, None, Point(120, 640)]

    def get_scene():
        return scenes.pop(0)

    obj.get_jiejietupo_scene = get_scene

    point = obj.wait_jiejietupo_entrance()

    assert point is not None
    assert (point.client_x, point.client_y) == (120, 640)
    assert clicks == [(quit_asset, "center"), (quit_asset, "center")]
    assert sleeps == [(1.5, 2.0), (1.5, 2.0)]


def test_wait_returns_none_after_attempt_limit(monkeypatch):
    clicks: list = []
    sleeps: list = []
    obj, _quit_asset = _make_huijuan(clicks)
    _patch_title(monkeypatch, [False] * 6)
    _patch_idle(monkeypatch, sleeps)
    scene_calls = {"n": 0}

    def get_scene():
        scene_calls["n"] += 1
        return None

    obj.get_jiejietupo_scene = get_scene

    assert obj.wait_jiejietupo_entrance() is None
    assert scene_calls["n"] == 6
    assert clicks == []
    assert len(sleeps) == 5


def test_wait_stops_when_event_thread_is_set(monkeypatch):
    clicks: list = []
    sleeps: list = []
    obj, _quit_asset = _make_huijuan(clicks)
    _patch_idle(monkeypatch, sleeps)
    hj.event_thread.set()
    try:
        with pytest.raises(GUIStopException):
            obj.wait_jiejietupo_entrance()
    finally:
        hj.event_thread.clear()
    assert clicks == []
    assert sleeps == []
