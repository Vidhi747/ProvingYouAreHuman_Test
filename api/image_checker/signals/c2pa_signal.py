"""C2PA provenance signal (Layer 1).

Optional dependency: c2pa-python (import name may vary by version).
This module never treats missing C2PA as fake evidence.
"""

from __future__ import annotations

from typing import Any

from api.image_checker.signals.base import flagged, ok, unavailable


def _load_c2pa_module():
    try:
        import c2pa  # type: ignore

        return c2pa
    except Exception:
        pass
    try:
        import c2pa_python  # type: ignore

        return c2pa_python
    except Exception:
        return None


class C2PASignal:
    name = "c2pa_provenance"

    def evaluate(self, image_bytes: bytes, *, content_type: str | None = None):
        if not isinstance(image_bytes, (bytes, bytearray)) or not image_bytes:
            return unavailable(
                self.name,
                "C2PA check could not run because image bytes were unavailable.",
                detail="No image bytes were provided to the C2PA analyzer.",
            )

        c2pa = _load_c2pa_module()
        if c2pa is None:
            return unavailable(
                self.name,
                "C2PA library is not installed.",
                detail="C2PA provenance check skipped; absent C2PA support is not manipulation evidence.",
                evidence={"library_available": False},
            )

        # Try a small set of API shapes defensively (c2pa-python has evolved across versions).
        try:
            manifest = None
            errors: list[str] = []
            mime = (content_type or "application/octet-stream").split(";", 1)[0].strip()

            # Common API shape: c2pa.read_ingredient_from_stream(format, stream)
            if hasattr(c2pa, "read_ingredient_from_stream"):
                try:
                    import io

                    manifest = c2pa.read_ingredient_from_stream(mime, io.BytesIO(bytes(image_bytes)))
                except Exception as exc:  # pragma: no cover - depends on installed c2pa version
                    errors.append(f"read_ingredient_from_stream:{type(exc).__name__}")

            # Common API shape: Reader(path/stream) or Reader(format, stream)
            if manifest is None and hasattr(c2pa, "Reader"):
                try:
                    import io

                    try:
                        reader = c2pa.Reader(mime, io.BytesIO(bytes(image_bytes)))  # type: ignore[call-arg]
                    except Exception:
                        reader = c2pa.Reader(io.BytesIO(bytes(image_bytes)))  # type: ignore[call-arg]
                    if hasattr(reader, "json"):
                        manifest = reader.json()
                    elif hasattr(reader, "get_manifest"):
                        manifest = reader.get_manifest()
                    else:
                        manifest = {"reader": str(reader)}
                except Exception as exc:  # pragma: no cover
                    errors.append(f"Reader:{type(exc).__name__}")

            if manifest is None:
                # Library is present but no supported API shape succeeded.
                detail = "C2PA library is installed but no supported reader API was found."
                if errors:
                    detail += " Attempts: " + ", ".join(errors[:3])
                return unavailable(
                    self.name,
                    "C2PA check is unavailable for the installed library version.",
                    detail=detail,
                    evidence={"library_available": True, "attempt_errors": errors[:5]},
                )

            manifest_text = str(manifest)
            lowered = manifest_text.lower()
            if not manifest or lowered in {"{}", "none", "null", ""}:
                return ok(
                    self.name,
                    "No C2PA manifest/credentials were found.",
                    value=0.0,
                    detail="Absence of C2PA is common and is not treated as proof of manipulation.",
                    evidence={"library_available": True, "manifest_present": False},
                )

            # Heuristic validation for returned manifest objects/dicts.
            invalid_markers = ["invalid", "validation failed", "signature mismatch", "tampered"]
            valid_markers = ["claim", "assertion", "signature", "manifest"]

            has_invalid = any(marker in lowered for marker in invalid_markers)
            has_valid = any(marker in lowered for marker in valid_markers)

            if has_invalid:
                return flagged(
                    self.name,
                    "C2PA metadata was found but appears invalid or inconsistent.",
                    value=0.9,
                    detail="C2PA parsing/validation indicators suggest invalid or tampered provenance metadata.",
                    severity="critical",
                    evidence={"library_available": True, "manifest_present": True, "validation_state": "invalid"},
                )

            if has_valid:
                return ok(
                    self.name,
                    "C2PA manifest data was found.",
                    value=0.0,
                    detail="Manifest presence was detected. Full cryptographic validation depends on runtime C2PA API capabilities.",
                    evidence={"library_available": True, "manifest_present": True, "validation_state": "present_unverified"},
                )

            return unavailable(
                self.name,
                "C2PA manifest was returned in an unrecognized format.",
                detail="Could not confidently classify C2PA status; treating as unavailable.",
                evidence={"library_available": True, "manifest_present": True, "validation_state": "unknown_format"},
            )
        except Exception as exc:  # noqa: BLE001
            return unavailable(
                self.name,
                "C2PA analysis failed.",
                detail=f"{type(exc).__name__}: {exc}",
                evidence={"library_available": True},
            )
