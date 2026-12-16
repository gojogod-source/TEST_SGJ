
from pathlib import Path
from typing import Any


def _plain(value: Any):
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")

    if isinstance(value, dict):
        return {
            str(_plain(k)): _plain(v)
            for k, v in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]

    if isinstance(value, (str, int, float, bool)) or value is None:
        return value

    return str(value)


def analyze_replay(replay_path: str, selected_heroes=None, progress=None):
    path = Path(replay_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Replay file not found: {path}"
        )

    if path.suffix.lower() != ".stormreplay":
        raise ValueError(
            "Please select a .StormReplay file."
        )

    try:
        import mpyq
        from heroprotocol import versions
    except ImportError as exc:
        raise RuntimeError(
            "Replay parser dependency is missing."
        ) from exc

    def report(message):
        if progress:
            progress(message)

    report("Opening replay archive...")

    try:
        archive = mpyq.MPQArchive(str(path))
    except Exception as exc:
        raise RuntimeError(
            f"Could not open the replay as an MPQ archive: {exc}"
        ) from exc

    # Read the replay header from the MPQ user data header.
    # It is NOT a separate file named replay.header.
    report("Reading replay header...")

    archive_header = getattr(archive, "header", None)

    if not isinstance(archive_header, dict):
        raise RuntimeError(
            "The MPQ archive header is missing or invalid."
        )

    user_data_header = archive_header.get("user_data_header")

    if not isinstance(user_data_header, dict):
        magic = archive_header.get("magic", "unknown")
        raise RuntimeError(
            "The MPQ archive does not contain a readable "
            f"user data header. MPQ magic: {magic!r}"
        )

    header_bytes = user_data_header.get("content")

    if not header_bytes:
        raise RuntimeError(
            "The MPQ user data header contains no replay header data."
        )

    report("Decoding replay header...")

    try:
        latest_protocol = versions.latest()
        header = latest_protocol.decode_replay_header(
            header_bytes
        )
    except Exception as exc:
        raise RuntimeError(
            f"Could not decode the replay header: {exc}"
        ) from exc

    version = _plain(header.get("m_version", {}))

    base_build = (
        version.get("m_baseBuild")
        if isinstance(version, dict)
        else None
    )

    if base_build is None:
        raise RuntimeError(
            "Could not determine the replay's game build."
        )

    report(
        f"Loading replay protocol for build {base_build}..."
    )
    
    try:
        protocol = versions.build(base_build)

    except Exception:
        if base_build > 96477:
            protocol = latest_protocol
            report(
                f"Warning: Build {base_build} is newer than "
                "the installed protocol. Using the latest "
                "available protocol as a fallback."
            )
        else:
            raise RuntimeError(
                f"Replay build {base_build} is not supported "
                "by the installed parser."
            )
    def read_member(name):
        try:
            return archive.read_file(name)
        except Exception:
            return None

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
            result["details"] = _plain(
                protocol.decode_replay_details(details_bytes)
            )
        except Exception as exc:
            result["details_error"] = (
                f"{type(exc).__name__}: {exc}"
            )
    else:
        result["details_error"] = (
            "Could not read replay.details from the archive."
        )

    report("Decoding initialization data...")

    init_bytes = read_member("replay.initData")

    if init_bytes:
        try:
            result["init_data"] = _plain(
                protocol.decode_replay_initdata(init_bytes)
            )
        except Exception as exc:
            result["init_data_error"] = (
                f"{type(exc).__name__}: {exc}"
            )
    else:
        result["init_data_error"] = (
            "Could not read replay.initData from the archive."
        )

    report("Scanning replay events...")

    event_files = [
        (
            "replay.tracker.events",
            "decode_replay_tracker_events",
            "tracker_event_count"
        ),
        (
            "replay.game.events",
            "decode_replay_game_events",
            "game_event_count"
        ),
        (
            "replay.message.events",
            "decode_replay_message_events",
            "message_event_count"
        ),
    ]

    for member, decoder_name, count_key in event_files:
        data = read_member(member)

        if not data:
            continue

        try:
            decoder = getattr(protocol, decoder_name)
            result[count_key] = sum(
                1 for _ in decoder(data)
            )
        except Exception as exc:
            result[f"{count_key}_error"] = (
                f"{type(exc).__name__}: {exc}"
            )

    if selected_heroes:
        wanted = {
            hero.strip().casefold()
            for hero in selected_heroes
            if hero.strip()
        }

        def walk(obj, trail="$"):
            hits = []

            if isinstance(obj, dict):
                for key, value in obj.items():
                    hits.extend(
                        walk(value, f"{trail}.{key}")
                    )

            elif isinstance(obj, list):
                for index, value in enumerate(obj):
                    hits.extend(
                        walk(value, f"{trail}[{index}]")
                    )

            elif isinstance(obj, str):
                if obj.casefold() in wanted:
                    hits.append({
                        "hero": obj,
                        "location": trail
                    })

            return hits

        result["selected_hero_matches"] = (
            walk(result.get("details"))
            + walk(result.get("init_data"))
        )

    report("Replay analysis extraction completed.")

    return result
