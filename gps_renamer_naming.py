import re
from datetime import datetime
from pathlib import Path


_INVALID_FILENAME_CHARACTERS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WHITESPACE = re.compile(r"\s+")
_ADDRESS_WORD_SEPARATOR = re.compile(r"([\s\-']+)")


def _clean_filename_component(value, fallback):
    text = str(value or "").strip()
    text = _INVALID_FILENAME_CHARACTERS.sub(" ", text)
    text = _WHITESPACE.sub(" ", text).strip(" .")
    return text or fallback


def format_address_component(value):
    if not str(value or "").strip():
        return "Brak_danych"
    text = _clean_filename_component(value, "Brak_danych")
    result = []
    for token in _ADDRESS_WORD_SEPARATOR.split(text):
        if not token or token.isspace() or token in {"-", "'"}:
            result.append(token)
            continue
        lowered = token.lower()
        first_letter = next((i for i, char in enumerate(lowered) if char.isalpha()), None)
        if first_letter is not None:
            lowered = (
                lowered[:first_letter]
                + lowered[first_letter].upper()
                + lowered[first_letter + 1:]
            )
        result.append(lowered)
    return "".join(result)


def format_camera_label(make, model):
    make = _WHITESPACE.sub(" ", str(make or "").strip())
    model = _WHITESPACE.sub(" ", str(model or "").strip())
    make_tokens = make.split()
    model_tokens = model.split()
    make_folded = [token.casefold() for token in make_tokens]
    model_folded = [token.casefold() for token in model_tokens]

    if model:
        if make_folded and model_folded[:len(make_folded)] == make_folded:
            remaining_tokens = model_tokens[len(make_folded):]
            remaining_folded = model_folded[len(make_folded):]
            while remaining_folded[:len(make_folded)] == make_folded:
                remaining_tokens = remaining_tokens[len(make_folded):]
                remaining_folded = remaining_folded[len(make_folded):]
            label = " ".join(model_tokens[:len(make_folded)] + remaining_tokens)
        elif make_folded and model_folded[0] in make_folded:
            label = model
        else:
            label = " ".join(part for part in (make, model) if part)
    else:
        label = make

    return _clean_filename_component(label, "Nieznany aparat")


def build_proposed_names(rows):
    ordered = sorted(
        (dict(row) for row in rows),
        key=lambda row: (
            row.get("dt") is None,
            row.get("dt") or datetime.max,
            Path(row["path"]).name.casefold(),
            Path(row["path"]).name,
        ),
    )
    counters = {}
    for row in ordered:
        camera = row.get("camera", {})
        camera_name = format_camera_label(
            camera.get("make", ""),
            camera.get("model", ""),
        )
        date_value = row.get("dt")
        date_text = (
            date_value.strftime("%Y-%m-%d")
            if date_value
            else str(row.get("date") or "Brak_daty")
        )
        parts = (
            format_address_component(row.get("city")),
            format_address_component(row.get("street")),
            _clean_filename_component(row.get("number"), "Brak_danych"),
            camera_name,
            date_text,
        )
        prefix = " - ".join(parts)
        counter_key = prefix.casefold()
        counters[counter_key] = counters.get(counter_key, 0) + 1
        row["camera_label"] = camera_name
        row["proposed"] = (
            f"{prefix} - {counters[counter_key]:03d}"
            f"{Path(row['path']).suffix or '.jpg'}"
        )
    return ordered
