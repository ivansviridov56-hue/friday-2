from friday.island_transparency import default_percent
from friday.settings_service import SettingsService
from friday.ui_events import IslandTransparencyChanged, UiEventBus


class FakeStore:
    def __init__(self, data=None):
        self.data = dict(data or {})
        self.saves = []

    def load(self):
        return dict(self.data)

    def save(self, values):
        self.saves.append(dict(values))


def make(data=None):
    bus = UiEventBus()
    events = []
    bus.subscribe(events.append)
    store = FakeStore(data)
    return SettingsService(bus, store, {}), store, events, bus


def island_events(events):
    return [e for e in events if isinstance(e, IslandTransparencyChanged)]


def test_initial_publishes_default_of_current_theme():
    service, _, events, _ = make()
    service.publish_initial()
    theme = service.snapshot()["current"]["theme"]
    assert island_events(events) == [IslandTransparencyChanged(default_percent(theme))]


def test_initial_publishes_saved_value():
    data = {"theme": "black", "island_transparency": {"black": 40}}
    service, _, events, _ = make(data)
    service.publish_initial()
    assert island_events(events) == [IslandTransparencyChanged(40)]


def test_set_saves_for_current_theme_only():
    service, store, events, _ = make()
    theme = service.snapshot()["current"]["theme"]
    assert service.set_island_transparency(30) is True
    assert service.snapshot()["island_percents"][theme] == 30
    assert store.saves[-1]["island_transparency"][theme] == 30
    assert island_events(events)[-1] == IslandTransparencyChanged(30)


def test_preview_does_not_write_the_file():
    service, store, events, _ = make()
    assert service.set_island_transparency(55, save=False) is True
    assert store.saves == []
    assert island_events(events)[-1] == IslandTransparencyChanged(55)


def test_invalid_value_is_refused():
    service, store, events, _ = make()
    for bad in (150, -1, "abc", None):
        assert service.set_island_transparency(bad) is False
    assert store.saves == []
    assert island_events(events) == []


def test_theme_change_publishes_value_of_new_theme():
    service, _, events, _ = make()
    current = service.snapshot()["current"]["theme"]
    other = next(t for t in service.snapshot()["themes"] if t != current)
    service.set_island_transparency(30)
    service.set_theme(other)
    assert island_events(events)[-1] == IslandTransparencyChanged(
        default_percent(other)
    )


def test_bus_remembers_the_value_for_late_subscribers():
    service, _, _, bus = make()
    service.set_island_transparency(20)
    late = []
    bus.subscribe(late.append)
    assert IslandTransparencyChanged(20) in late
