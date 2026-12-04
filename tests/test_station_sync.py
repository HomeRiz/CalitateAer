"""The rule that disables station sensors without data and enables them again."""
import ast
import enum
import types

from conftest import PACKAGE_DIR


class Disabler(enum.Enum):
    INTEGRATION = "integration"
    USER = "user"


class Entity:
    def __init__(self, unique_id, disabled_by=None, name="x"):
        self.unique_id = unique_id
        self.entity_id = f"sensor.{unique_id}"
        self.disabled_by = disabled_by
        self.original_name = name


def _load(entities):
    source = (PACKAGE_DIR / "sensor.py").read_text()
    node = next(n for n in ast.parse(source).body if getattr(n, "name", "") == "sync_enabled_stations")

    class Registry:
        def async_update_entity(self, entity_id, disabled_by):
            for entity in entities:
                if entity.entity_id == entity_id:
                    entity.disabled_by = disabled_by

    er = types.SimpleNamespace(
        async_get=lambda hass: Registry(),
        async_entries_for_config_entry=lambda registry, entry_id: entities,
        RegistryEntryDisabler=Disabler,
    )
    scope = {"er": er, "DOMAIN": "calitateaer", "MISSING_POLLS_BEFORE_DISABLE": 6}
    exec(ast.get_source_segment(source, node), scope)
    return scope["sync_enabled_stations"]


def test_disable_after_six_polls_and_enable_on_data():
    entities = [
        Entity("so2"),
        Entity("pm10", Disabler.INTEGRATION),
        Entity("user_off", Disabler.USER),
        Entity("avg", Disabler.INTEGRATION, "CO (Media mobila orara)"),
    ]
    sync = _load(entities)
    hass = types.SimpleNamespace(data={})
    entry = types.SimpleNamespace(entry_id="e")
    presence = {"so2": False, "pm10": True, "user_off": True, "avg": True}

    sync(hass, entry, presence, 1)
    assert entities[1].disabled_by is None
    assert entities[2].disabled_by is Disabler.USER
    assert entities[3].disabled_by is Disabler.INTEGRATION

    for poll in range(2, 6):
        sync(hass, entry, presence, poll)
    sync(hass, entry, presence, 5)
    assert entities[0].disabled_by is None, "a reload repeating a poll does not count"

    sync(hass, entry, presence, 6)
    assert entities[0].disabled_by is Disabler.INTEGRATION

    sync(hass, entry, {"so2": True}, 7)
    assert entities[0].disabled_by is None
