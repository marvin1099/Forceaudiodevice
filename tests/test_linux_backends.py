import json
import subprocess
from types import SimpleNamespace

from forceaudiodevice.models import Direction
from forceaudiodevice.platforms.linux import PipeWireBackend, PulseAudioBackend


class FakePulse:
    def __init__(self, _name, state):
        self.state = state

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def sink_list(self):
        return self.state["sinks"]

    def source_list(self):
        return self.state["sources"]

    def server_info(self):
        return SimpleNamespace(
            default_sink_name=self.state["default_sink"],
            default_source_name=self.state["default_source"],
        )

    def default_set(self, endpoint):
        self.state["calls"].append(endpoint.name)
        if endpoint in self.state["sinks"]:
            self.state["default_sink"] = endpoint.name
        else:
            self.state["default_source"] = endpoint.name


def test_pulse_backend_lists_and_sets_sink_and_source_by_server_name():
    state = {
        "sinks": [SimpleNamespace(name="sink-a", description="Speakers")],
        "sources": [SimpleNamespace(name="source-a", description="Mic")],
        "default_sink": "sink-a",
        "default_source": "source-a",
        "calls": [],
    }
    backend = PulseAudioBackend(lambda name: FakePulse(name, state))

    devices = backend.list_devices()

    assert [(item.id, item.name, item.direction) for item in devices] == [
        ("sink-a", "Speakers", Direction.PLAYBACK),
        ("source-a", "Mic", Direction.RECORDING),
    ]
    assert [role.id for role in backend.list_roles()] == ["playback", "recording"]
    assert backend.set_default("playback", "sink-a") is False
    assert backend.set_default("recording", "source-a") is False

    state["sinks"].append(SimpleNamespace(name="sink-b", description="USB DAC"))
    assert backend.set_default("playback", "sink-b") is True
    assert state["default_sink"] == "sink-b"
    assert state["calls"] == ["sink-b"]


def test_pipewire_adapter_maps_persistent_node_name_to_runtime_id():
    objects = [
        {
            "id": 73,
            "type": "PipeWire:Interface:Node",
            "info": {
                "props": {
                    "media.class": "Audio/Sink",
                    "node.name": "sink-stable-name",
                }
            },
        },
        {
            "id": 74,
            "type": "PipeWire:Interface:Node",
            "info": {
                "props": {
                    "media.class": "Audio/Source",
                    "node.name": "source-stable-name",
                }
            },
        },
        {
            "id": 75,
            "type": "PipeWire:Interface:Node",
            "info": {
                "props": {
                    "media.class": "Audio/Duplex",
                    "node.name": "duplex-not-selectable",
                }
            },
        },
    ]
    current = {"sink": "other-sink", "source": "source-stable-name"}
    calls = []

    def run(args, **_kwargs):
        if args[0] == "pw-dump":
            output = json.dumps(objects)
        elif args[:2] == ["wpctl", "inspect"]:
            token = args[2]
            name = current["sink"] if token == "@DEFAULT_AUDIO_SINK@" else current["source"]
            output = f'node.name = "{name}"\n'
        elif args[:2] == ["wpctl", "set-default"]:
            calls.append(args[2])
            current["sink"] = "sink-stable-name"
            output = ""
        else:
            raise AssertionError(args)
        return subprocess.CompletedProcess(args, 0, stdout=output, stderr="")

    backend = PipeWireBackend(run)

    assert [(item.id, item.direction) for item in backend.list_devices()] == [
        ("sink-stable-name", Direction.PLAYBACK),
        ("source-stable-name", Direction.RECORDING),
    ]
    assert [role.id for role in backend.list_roles()] == ["playback", "recording"]
    assert backend.get_default("recording") == "source-stable-name"
    assert backend.set_default("playback", "sink-stable-name") is True
    assert calls == ["73"]
    assert backend.set_default("playback", "sink-stable-name") is False
