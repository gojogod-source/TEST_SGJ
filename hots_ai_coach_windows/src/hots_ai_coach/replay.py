from pathlib import Path
from typing import Any

def _plain(value: Any):
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, dict):
        return {str(_plain(k)): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)

def analyze_replay(replay_path: str, selected_heroes=None, progress=None):
    path = Path(replay_path)
    if not path.is_file():
        raise FileNotFoundError(f"Replay file not found: {path}")
    if path.suffix.lower() != ".stormreplay":
        raise ValueError("Please select a .StormReplay file.")

    try:
        import mpyq
        from heroprotocol import versions
    except ImportError as exc:
        raise RuntimeError("Replay parser dependency is missing.") from exc

    def report(message):
        if progress:
            progress(message)

    report("Opening replay archive...")
    archive = mpyq.MPQArchive(str(path))

    def read_member(name):
        try:
            return archive.read_file(name)
        except Exception:
            return None

    header_bytes = read_member("replay.header")
    if not header_bytes:
        raise RuntimeError("This file does not contain a readable replay.header.")

    report("Decoding replay header...")
    # Header decoding is available from the version-independent protocol module.
    from heroprotocol import protocol as base_protocol
    header = base_protocol.decode_replay_header(header_bytes)
    version = _plain(header.get("m_version", {}))
    base_build = version.get("m_baseBuild") if isinstance(version, dict) else None
    if base_build is None:
        raise RuntimeError("Could not determine the replay's game build.")

    report("Loading replay protocol...")
    try:
        protocol = versions.build(base_build)
    except Exception as exc:
        raise RuntimeError(
            f"Replay build {base_build} is not supported by the installed parser."
        ) from exc

    result = {
        "source_file": path.name,
        "replay_version": version,
        "header": _plain(header),
        "details": None,
        "init_data": None,
        "players": [],
        "tracker_event_count": 0,
        "game_event_count": 0,
        "message_event_count": 0,
        "selected_hero_matches": [],
        "notes": [
            "This version extracts replay structures and event counts only.",
            "It does not yet provide validated tactical coaching."
        ],
    }

    report("Decoding match details...")
    details_bytes = read_member("replay.details")
    if details_bytes:
        try:
            result["details"] = _plain(protocol.decode_replay_details(details_bytes))
        except Exception as exc:
            result["details_error"] = str(exc)

    report("Decoding initialization data...")
    init_bytes = read_member("replay.initData")
    if init_bytes:
        try:
            result["init_data"] = _plain(protocol.decode_replay_initdata(init_bytes))
        except Exception as exc:
            result["init_data_error"] = str(exc)

    report("Scanning replay events...")
    event_files = [
        ("replay.tracker.events", "decode_replay_tracker_events", "tracker_event_count"),
        ("replay.game.events", "decode_replay_game_events", "game_event_count"),
        ("replay.message.events", "decode_replay_message_events", "message_event_count"),
    ]
    for member, decoder_name, count_key in event_files:
        data = read_member(member)
        if not data:
            continue
        try:
            decoder = getattr(protocol, decoder_name)
            result[count_key] = sum(1 for _ in decoder(data))
        except Exception as exc:
            result[f"{count_key}_error"] = str(exc)

    if selected_heroes:
        wanted = {h.strip().casefold() for h in selected_heroes if h.strip()}
        def walk(obj, trail="$"):
            hits = []
            if isinstance(obj, dict):
                for k, v in obj.items():
                    hits.extend(walk(v, f"{trail}.{k}"))
            elif isinstance(obj, list):
                for i, v in enumerate(obj):
                    hits.extend(walk(v, f"{trail}[{i}]"))
            elif isinstance(obj, str) and obj.casefold() in wanted:
                hits.append({"hero": obj, "location": trail})
            return hits
        result["selected_hero_matches"] = (
            walk(result.get("details")) + walk(result.get("init_data"))
        )
    return result
