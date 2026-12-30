"""Windows Media Foundation MP4 decoder for an explicit audio/video path.

The module uses Windows' inbox Media Foundation Source Reader through direct
COM vtable calls. It does not install or bundle a decoder. Video and audio are
decoded in one reader pass; sample PTS is kept in 100 ns units. This prototype
is a Windows-only built-in API path; it does not install or bundle codecs.
"""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path
import ctypes as C
from ctypes import wintypes as W
import os
import shutil
import tempfile

import numpy as np

from .frames import SampledFrame, SampledVideo, VideoMetadata


HNS_PER_SECOND = 10_000_000
SAMPLE_RATE = 16_000
TARGET_FPS = 25.0
TARGET_STEP_HNS = HNS_PER_SECOND // 25
DEFAULT_MAX_DECODED_VIDEO_BYTES = 512 * 1024 * 1024
DEFAULT_MAX_DECODED_AUDIO_BYTES = 64 * 1024 * 1024
DEFAULT_MAX_SPOOLED_VIDEO_BYTES = 2 * 1024 * 1024 * 1024
FIRST_AUDIO_STREAM = 0xFFFFFFFD
FIRST_VIDEO_STREAM = 0xFFFFFFFC
ANY_STREAM = 0xFFFFFFFE
FLAG_END_OF_STREAM = 0x00000002
FLAG_STREAM_TICK = 0x00000100


class MediaFoundationDecodeError(RuntimeError):
    """A codec, stream, or sample could not be decoded by Windows Media Foundation."""


class MissingAudioStreamError(MediaFoundationDecodeError):
    """The MP4 has no readable embedded audio stream."""


class UnsupportedMediaCodecError(MediaFoundationDecodeError):
    """Windows Media Foundation cannot negotiate a requested stream decoder."""


class MediaFoundationResourceLimitError(MediaFoundationDecodeError):
    """Decoded media exceeds a configured memory or temporary-disk budget."""


class MappedFrameStore:
    """Own a temporary RGB frame file and its read-only memory map."""

    def __init__(self, path: Path, shape: tuple[int, int, int, int]):
        self.path = path
        self._map = np.memmap(path, mode="r", dtype=np.uint8, shape=shape)
        self._closed = False

    def frame(self, index: int) -> np.ndarray:
        if self._closed:
            raise RuntimeError("disk-backed frame store is closed")
        return self._map[index]

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        mmap = getattr(self._map, "_mmap", None)
        try:
            if mmap is not None:
                mmap.close()
        finally:
            try:
                self.path.unlink(missing_ok=True)
            except OSError:
                pass

    def __del__(self):
        if hasattr(self, "_closed"):
            self.close()


def _check_spool_capacity(current_bytes: int, next_bytes: int,
                         budget_bytes: int, free_bytes: int) -> None:
    """Reject a frame before it exceeds the spool budget or free space."""
    if current_bytes + next_bytes > budget_bytes:
        raise MediaFoundationResourceLimitError(
            "decoded video exceeds the configured temporary-disk budget "
            f"({budget_bytes} bytes)")
    if free_bytes < next_bytes:
        raise MediaFoundationResourceLimitError(
            "insufficient free disk space to spool decoded RGB frames")


class GUID(C.Structure):
    _fields_ = [("Data1", W.DWORD), ("Data2", W.WORD), ("Data3", W.WORD),
                ("Data4", C.c_ubyte * 8)]

    @classmethod
    def parse(cls, value: str) -> "GUID":
        import uuid
        u = uuid.UUID(value)
        g = cls()
        g.Data1, g.Data2, g.Data3 = u.time_low, u.time_mid, u.time_hi_version
        g.Data4[:] = u.bytes[8:]
        return g


def _guid_tuple(value: GUID) -> tuple[int, int, int, bytes]:
    return int(value.Data1), int(value.Data2), int(value.Data3), bytes(value.Data4)


def _guid_text(value: GUID) -> str:
    import uuid
    d4 = bytes(value.Data4)
    return str(uuid.UUID(fields=(int(value.Data1), int(value.Data2), int(value.Data3),
                                 d4[0], d4[1], int.from_bytes(d4[2:], "big"))))


@dataclass(frozen=True, slots=True)
class DecodedFrame:
    source_index: int
    pts_100ns: int
    rgb: np.ndarray


@dataclass(frozen=True, slots=True)
class AudioPacket:
    pts_100ns: int
    pcm_s16le: np.ndarray


@dataclass(frozen=True, slots=True)
class DecodedMp4:
    path: Path
    width: int
    height: int
    frames: tuple[DecodedFrame, ...]
    audio_packets: tuple[AudioPacket, ...]
    audio_mono_16k: np.ndarray
    audio_start_pts_100ns: int
    video_start_pts_100ns: int
    video_native_subtype: str
    audio_native_subtype: str
    audio_source_sample_rate: int
    audio_source_channels: int
    audio_gaps_samples: int
    audio_overlaps_samples: int
    frame_store: MappedFrameStore | None = None

    def close(self) -> None:
        """Release the temporary disk-backed frame store, if present."""
        if self.frame_store is not None:
            self.frame_store.close()


def _method(obj: int, slot: int, restype, argtypes, *args):
    table = C.cast(obj, C.POINTER(C.POINTER(C.c_void_p))).contents
    function = C.WINFUNCTYPE(restype, C.c_void_p, *argtypes)(table[slot])
    return function(obj, *args)


def _check(hr: int, operation: str) -> None:
    if hr < 0:
        raise MediaFoundationDecodeError(
            f"{operation} failed (HRESULT 0x{hr & 0xFFFFFFFF:08X})")


def _release(obj: int | None) -> None:
    if obj:
        _method(obj, 2, W.ULONG, [])


def _guid_attr(obj: int, key: GUID) -> GUID:
    value = GUID()
    _check(_method(obj, 10, C.c_long, [C.POINTER(GUID), C.POINTER(GUID)],
                   C.byref(key), C.byref(value)), "IMFAttributes.GetGUID")
    return value


def _u32_attr(obj: int, key: GUID) -> int:
    value = W.UINT()
    _check(_method(obj, 7, C.c_long, [C.POINTER(GUID), C.POINTER(W.UINT)],
                   C.byref(key), C.byref(value)), "IMFAttributes.GetUINT32")
    return value.value


def _u64_attr(obj: int, key: GUID) -> int:
    value = C.c_ulonglong()
    _check(_method(obj, 8, C.c_long, [C.POINTER(GUID), C.POINTER(C.c_ulonglong)],
                   C.byref(key), C.byref(value)), "IMFAttributes.GetUINT64")
    return value.value


def _set_guid(obj: int, key: GUID, value: GUID) -> None:
    _check(_method(obj, 24, C.c_long, [C.POINTER(GUID), C.POINTER(GUID)],
                   C.byref(key), C.byref(value)), "IMFAttributes.SetGUID")


def _set_u32(obj: int, key: GUID, value: int) -> None:
    _check(_method(obj, 21, C.c_long, [C.POINTER(GUID), W.UINT],
                   C.byref(key), value), "IMFAttributes.SetUINT32")


def _copy_sample_bytes(sample: int, visible_rows: int | None = None) -> tuple[bytes, int | None]:
    buffer = C.c_void_p()
    buffer_count = W.UINT()
    _check(_method(sample, 39, C.c_long, [C.POINTER(W.UINT)], C.byref(buffer_count)),
           "IMFSample.GetBufferCount")
    if buffer_count.value == 1:
        _check(_method(sample, 40, C.c_long, [W.UINT, C.POINTER(C.c_void_p)],
                       0, C.byref(buffer)), "IMFSample.GetBufferByIndex")
    else:
        _check(_method(sample, 41, C.c_long, [C.POINTER(C.c_void_p)], C.byref(buffer)),
               "IMFSample.ConvertToContiguousBuffer")
    try:
        if visible_rows is not None:
            two_d = C.c_void_p()
            iid = GUID.parse("7DC9D5F9-9ED9-44EC-9BBF-0600BB589FBB")
            qi_hr = _method(buffer.value, 0, C.c_long,
                            [C.POINTER(GUID), C.POINTER(C.c_void_p)],
                            C.byref(iid), C.byref(two_d))
            if qi_hr >= 0 and two_d.value:
                try:
                    scanline, pitch = C.c_void_p(), C.c_int32()
                    _check(_method(two_d.value, 3, C.c_long,
                                   [C.POINTER(C.c_void_p), C.POINTER(C.c_int32)],
                                   C.byref(scanline), C.byref(pitch)), "IMF2DBuffer.Lock2D")
                    try:
                        row_size = abs(pitch.value)
                        if not scanline.value or row_size == 0:
                            raise MediaFoundationDecodeError("2D video buffer has invalid scanline/pitch")
                        rows = [C.string_at(scanline.value + row * pitch.value, row_size)
                                for row in range(visible_rows)]
                        return b"".join(rows), pitch.value
                    finally:
                        _check(_method(two_d.value, 4, C.c_long, []), "IMF2DBuffer.Unlock2D")
                finally:
                    _release(two_d.value)
        address, max_length, current_length = C.c_void_p(), W.UINT(), W.UINT()
        _check(_method(buffer.value, 3, C.c_long,
                       [C.POINTER(C.c_void_p), C.POINTER(W.UINT), C.POINTER(W.UINT)],
                       C.byref(address), C.byref(max_length), C.byref(current_length)),
               "IMFMediaBuffer.Lock")
        try:
            if current_length.value == 0:
                raise MediaFoundationDecodeError("decoded media sample has an empty buffer")
            return C.string_at(address.value, current_length.value), None
        finally:
            _check(_method(buffer.value, 4, C.c_long, []), "IMFMediaBuffer.Unlock")
    finally:
        _release(buffer.value)


def _audio_packets_to_float32(packets: tuple[AudioPacket, ...]) -> tuple[np.ndarray, int, int]:
    if not packets:
        raise MediaFoundationDecodeError("MP4 contains no decoded audio samples")
    ordered = sorted(packets, key=lambda p: p.pts_100ns)
    if any(b.pts_100ns < a.pts_100ns for a, b in zip(ordered, ordered[1:])):
        raise MediaFoundationDecodeError("audio presentation timestamps are not ordered")
    start_pts = ordered[0].pts_100ns
    pieces: list[np.ndarray] = []
    cursor = 0
    gaps = overlaps = 0
    for packet in ordered:
        pcm = packet.pcm_s16le
        start = int(round((packet.pts_100ns - start_pts) * SAMPLE_RATE / HNS_PER_SECOND))
        if start > cursor:
            gap = start - cursor
            pieces.append(np.zeros(gap, dtype=np.float32))
            gaps += gap
            cursor += gap
        elif start < cursor:
            trim = cursor - start
            overlaps += trim
            if trim >= pcm.size:
                continue
            pcm = pcm[trim:]
        converted = pcm.astype(np.float32) / 32768.0
        pieces.append(converted)
        cursor += converted.size
    waveform = np.ascontiguousarray(np.concatenate(pieces), dtype=np.float32)
    if waveform.size == 0 or not np.isfinite(waveform).all():
        raise MediaFoundationDecodeError("decoded PCM is empty or non-finite")
    return waveform, gaps, overlaps


def decode_mp4(path: str | Path, *,
               max_decoded_video_bytes: int = DEFAULT_MAX_DECODED_VIDEO_BYTES,
               max_decoded_audio_bytes: int = DEFAULT_MAX_DECODED_AUDIO_BYTES,
               spool_frames_to_disk: bool = False,
               spool_dir: str | Path | None = None,
               max_spooled_video_bytes: int = DEFAULT_MAX_SPOOLED_VIDEO_BYTES) -> DecodedMp4:
    """Decode MP4 audio/video once within explicit decoded-memory budgets.

    By default, decoded RGB payloads are retained in memory and governed by
    ``max_decoded_video_bytes``. API callers can instead spool exact RGB frames
    to a temporary file while retaining their original PTS; the configured
    disk budget and currently available free space are checked as frames arrive.
    Audio PCM remains memory-bounded by ``max_decoded_audio_bytes``.
    """
    if C.sizeof(C.c_void_p) != 8 or C.sizeof(W.DWORD) != 4:
        raise MediaFoundationDecodeError("this prototype requires Windows x64")
    for name, value in (("max_decoded_video_bytes", max_decoded_video_bytes),
                        ("max_decoded_audio_bytes", max_decoded_audio_bytes),
                        ("max_spooled_video_bytes", max_spooled_video_bytes)):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{name} must be a positive integer")
    if not isinstance(spool_frames_to_disk, bool):
        raise ValueError("spool_frames_to_disk must be a bool")
    media_path = Path(path).resolve()
    if not media_path.is_file():
        raise FileNotFoundError(f"video file not found: {media_path}")
    try:
        mfplat, mfreadwrite = C.WinDLL("mfplat.dll"), C.WinDLL("mfreadwrite.dll")
    except (AttributeError, OSError) as exc:
        raise MediaFoundationDecodeError("Windows Media Foundation is unavailable") from exc

    HRESULT = C.c_long
    startup = mfplat.MFStartup
    startup.argtypes, startup.restype = [W.DWORD, W.DWORD], HRESULT
    shutdown = mfplat.MFShutdown
    shutdown.argtypes, shutdown.restype = [], HRESULT
    create_attrs = mfplat.MFCreateAttributes
    create_attrs.argtypes, create_attrs.restype = [C.POINTER(C.c_void_p), W.UINT], HRESULT
    create_type = mfplat.MFCreateMediaType
    create_type.argtypes, create_type.restype = [C.POINTER(C.c_void_p)], HRESULT
    create_reader = mfreadwrite.MFCreateSourceReaderFromURL
    create_reader.argtypes = [W.LPCWSTR, C.c_void_p, C.POINTER(C.c_void_p)]
    create_reader.restype = HRESULT

    reader = attrs = video_type = audio_type = native_video = native_audio = current_video = None
    started = False
    spool_path: Path | None = None
    spool_file = None
    frame_store: MappedFrameStore | None = None
    try:
        _check(startup(0x00020070, 0), "MFStartup")
        started = True
        attrs = C.c_void_p()
        _check(create_attrs(C.byref(attrs), 1), "MFCreateAttributes")
        _set_u32(attrs.value, GUID.parse("FB394F3D-CCF1-42EE-BBB3-F9B845D5681D"), 1)
        reader = C.c_void_p()
        _check(create_reader(str(media_path), attrs, C.byref(reader)),
               "MFCreateSourceReaderFromURL")
        _check(_method(reader.value, 4, HRESULT, [W.DWORD, W.BOOL], ANY_STREAM, False),
               "disable all source streams")

        native_video = C.c_void_p()
        _check(_method(reader.value, 5, HRESULT,
                       [W.DWORD, W.DWORD, C.POINTER(C.c_void_p)],
                       FIRST_VIDEO_STREAM, 0, C.byref(native_video)),
               "find video stream")
        major_key = GUID.parse("48EBA18E-F8C9-4687-BF11-0A74C9F96A8F")
        subtype_key = GUID.parse("F7E34C9A-42E8-4714-B74B-CB29D72C35E5")
        video_major = _guid_attr(native_video.value, major_key)
        video_subtype = _guid_attr(native_video.value, subtype_key)
        if _guid_tuple(video_major) != _guid_tuple(
                GUID.parse("73646976-0000-0010-8000-00AA00389B71")):
            raise MediaFoundationDecodeError("first video stream has unexpected major type")

        native_audio = C.c_void_p()
        audio_hr = _method(reader.value, 5, HRESULT,
                           [W.DWORD, W.DWORD, C.POINTER(C.c_void_p)],
                           FIRST_AUDIO_STREAM, 0, C.byref(native_audio))
        if audio_hr < 0:
            raise MissingAudioStreamError("MP4 contains no readable audio stream")
        audio_subtype = _guid_attr(native_audio.value, subtype_key)
        audio_source_rate = _u32_attr(
            native_audio.value, GUID.parse("5FAEEAE7-0290-4C31-9E8A-C534F68D9DBA"))
        audio_source_channels = _u32_attr(
            native_audio.value, GUID.parse("37E48BF5-645E-4C5B-89DE-ADA9E29B696A"))

        _check(_method(reader.value, 4, HRESULT, [W.DWORD, W.BOOL],
                       FIRST_VIDEO_STREAM, True), "select video stream")
        _check(_method(reader.value, 4, HRESULT, [W.DWORD, W.BOOL],
                       FIRST_AUDIO_STREAM, True), "select audio stream")

        video_type = C.c_void_p()
        _check(create_type(C.byref(video_type)), "create RGB32 media type")
        _set_guid(video_type.value, major_key, GUID.parse("73646976-0000-0010-8000-00AA00389B71"))
        _set_guid(video_type.value, subtype_key, GUID.parse("00000016-0000-0010-8000-00AA00389B71"))
        try:
            _check(_method(reader.value, 7, HRESULT, [W.DWORD, C.c_void_p, C.c_void_p],
                           FIRST_VIDEO_STREAM, None, video_type), "negotiate RGB32 video output")
        except MediaFoundationDecodeError as exc:
            raise UnsupportedMediaCodecError(
                f"Windows Media Foundation cannot decode this MP4 video codec: {exc}") from exc

        audio_type = C.c_void_p()
        _check(create_type(C.byref(audio_type)), "create PCM media type")
        _set_guid(audio_type.value, major_key, GUID.parse("73647561-0000-0010-8000-00AA00389B71"))
        _set_guid(audio_type.value, subtype_key, GUID.parse("00000001-0000-0010-8000-00AA00389B71"))
        for key, value in [("37E48BF5-645E-4C5B-89DE-ADA9E29B696A", 1),
                           ("5FAEEAE7-0290-4C31-9E8A-C534F68D9DBA", SAMPLE_RATE),
                           ("F2DEB57F-40FA-4764-AA33-ED4F2D1FF669", 16),
                           ("322DE230-9EEB-43BD-AB7A-FF412251541D", 2),
                           ("1AAB75C8-CFEF-451C-AB95-AC034B8E1731", SAMPLE_RATE * 2)]:
            _set_u32(audio_type.value, GUID.parse(key), value)
        try:
            _check(_method(reader.value, 7, HRESULT, [W.DWORD, C.c_void_p, C.c_void_p],
                           FIRST_AUDIO_STREAM, None, audio_type), "negotiate mono 16 kHz PCM output")
        except MediaFoundationDecodeError as exc:
            raise UnsupportedMediaCodecError(
                f"Windows Media Foundation cannot decode or convert this MP4 audio codec: {exc}") from exc

        current_video = C.c_void_p()
        _check(_method(reader.value, 6, HRESULT, [W.DWORD, C.POINTER(C.c_void_p)],
                       FIRST_VIDEO_STREAM, C.byref(current_video)), "read decoded video type")
        frame_size = _u64_attr(current_video.value,
                               GUID.parse("1652C33D-D6B2-4012-B834-72030849A37D"))
        width, height = (frame_size >> 32) & 0xFFFFFFFF, frame_size & 0xFFFFFFFF
        try:
            stride_bits = _u32_attr(current_video.value,
                                    GUID.parse("644B4E48-1E02-4516-B0EB-C01CA9D49AC6"))
            stride = C.c_int32(stride_bits).value
        except MediaFoundationDecodeError:
            stride = width * 4
        if not width or not height or abs(stride) < width * 4:
            raise MediaFoundationDecodeError("decoded RGB32 dimensions/stride are invalid")
        _release(current_video.value)
        current_video = None

        frames: list[DecodedFrame] = []
        if spool_frames_to_disk:
            directory = Path(spool_dir) if spool_dir is not None else Path(tempfile.gettempdir())
            directory.mkdir(parents=True, exist_ok=True)
            fd, name = tempfile.mkstemp(prefix="detection_engine_rgb_", suffix=".tmp", dir=directory)
            spool_path = Path(name)
            spool_file = os.fdopen(fd, "wb")
        packets: list[AudioPacket] = []
        retained_video_bytes = 0
        retained_audio_bytes = 0
        ended: set[int] = set()
        stream_major: dict[int, tuple[int, int, int, bytes]] = {}
        video_type_key = _guid_tuple(GUID.parse("73646976-0000-0010-8000-00AA00389B71"))
        audio_type_key = _guid_tuple(GUID.parse("73647561-0000-0010-8000-00AA00389B71"))
        while len(ended) < 2:
            actual, flags, timestamp, sample = W.DWORD(), W.DWORD(), C.c_longlong(), C.c_void_p()
            _check(_method(reader.value, 9, HRESULT,
                           [W.DWORD, W.DWORD, C.POINTER(W.DWORD), C.POINTER(W.DWORD),
                            C.POINTER(C.c_longlong), C.POINTER(C.c_void_p)],
                           ANY_STREAM, 0, C.byref(actual), C.byref(flags),
                           C.byref(timestamp), C.byref(sample)), "read decoded sample")
            if flags.value & FLAG_STREAM_TICK:
                pass
            if flags.value & FLAG_END_OF_STREAM:
                ended.add(actual.value)
                if not sample.value:
                    continue
            if not sample.value:
                if not (flags.value & FLAG_STREAM_TICK):
                    raise MediaFoundationDecodeError(
                        f"empty sample on stream {actual.value} flags=0x{flags.value:08X}")
                continue
            index = actual.value
            if index not in stream_major:
                current = C.c_void_p()
                _check(_method(reader.value, 6, HRESULT,
                               [W.DWORD, C.POINTER(C.c_void_p)], index, C.byref(current)),
                       "identify decoded stream type")
                try:
                    stream_major[index] = _guid_tuple(_guid_attr(current.value, major_key))
                finally:
                    _release(current.value)
            is_video = stream_major[index] == video_type_key
            content, sample_pitch = _copy_sample_bytes(
                sample.value, visible_rows=height if is_video else None)
            _release(sample.value)
            if is_video:
                frame_bytes = int(width) * int(height) * 3
                if not spool_frames_to_disk and retained_video_bytes + frame_bytes > max_decoded_video_bytes:
                    raise MediaFoundationResourceLimitError(
                        "decoded video exceeds the configured in-memory frame budget "
                        f"({max_decoded_video_bytes} bytes); use shorter/lower-resolution media "
                        "or a worker with an explicitly larger budget")
                row_bytes = abs(sample_pitch if sample_pitch is not None else stride)
                if row_bytes < width * 4 or len(content) < row_bytes * height:
                    raise MediaFoundationDecodeError(
                        f"RGB32 buffer cannot represent visible frame: bytes={len(content)}, pitch={row_bytes}, width={width}, height={height}")
                rows = np.frombuffer(content, dtype=np.uint8)
                if sample_pitch is not None:
                    rows = rows.reshape(height, row_bytes)
                else:
                    if len(content) % row_bytes:
                        # Some inbox transforms expose a visible media-type
                        # stride but allocate the backing surface to 16-pixel
                        # width and height alignment. Accept only a uniquely
                        # inferable padded layout; otherwise fail closed.
                        padded_rows = ((height + 15) // 16) * 16
                        if padded_rows == 0 or len(content) % padded_rows:
                            raise MediaFoundationDecodeError(
                                "RGB32 buffer has an unsupported padded layout")
                        inferred_stride = len(content) // padded_rows
                        if (inferred_stride < width * 4 or inferred_stride % 16 or
                                padded_rows - height >= 16):
                            raise MediaFoundationDecodeError(
                                "RGB32 padded stride could not be safely inferred")
                        row_bytes = inferred_stride
                    buffer_rows = len(content) // row_bytes
                    if buffer_rows < height:
                        raise MediaFoundationDecodeError("RGB32 buffer has fewer rows than visible frame")
                    rows = rows.reshape(buffer_rows, row_bytes)
                    rows = rows[-height:] if stride < 0 else rows[:height]
                rows = rows[:, :width * 4]
                rgba = rows.reshape(height, width, 4)
                if sample_pitch is None and stride < 0:
                    rgba = rgba[::-1]
                rgb = np.ascontiguousarray(rgba[:, :, 2::-1])
                if spool_file is not None and spool_path is not None:
                    _check_spool_capacity(
                        retained_video_bytes, frame_bytes, max_spooled_video_bytes,
                        shutil.disk_usage(spool_path.parent).free)
                    spool_file.write(memoryview(rgb))
                    frames.append(DecodedFrame(len(frames), timestamp.value, None))
                else:
                    frames.append(DecodedFrame(len(frames), timestamp.value, rgb))
                retained_video_bytes += frame_bytes
            elif stream_major[index] == audio_type_key:
                if len(content) % 2:
                    raise MediaFoundationDecodeError("PCM16 sample has an odd byte length")
                if retained_audio_bytes + len(content) > max_decoded_audio_bytes:
                    raise MediaFoundationResourceLimitError(
                        "decoded audio exceeds the configured in-memory PCM budget "
                        f"({max_decoded_audio_bytes} bytes); use a shorter clip")
                samples = np.frombuffer(content, dtype="<i2").copy()
                packets.append(AudioPacket(timestamp.value, samples))
                retained_audio_bytes += len(content)
            if len(ended) > 2:
                break

        if not frames:
            raise MediaFoundationDecodeError("video stream decoded no frames")
        if not packets:
            raise MediaFoundationDecodeError("MP4 contains audio but decoder returned no PCM samples")
        if any(b.pts_100ns <= a.pts_100ns for a, b in zip(frames, frames[1:])):
            raise MediaFoundationDecodeError("video presentation timestamps are not strictly increasing")
        if any(b.pts_100ns < a.pts_100ns for a, b in zip(packets, packets[1:])):
            raise MediaFoundationDecodeError("audio presentation timestamps move backwards")
        waveform, gaps, overlaps = _audio_packets_to_float32(tuple(packets))
        if spool_file is not None and spool_path is not None:
            spool_file.flush()
            spool_file.close()
            spool_file = None
            frame_store = MappedFrameStore(spool_path, (len(frames), int(height), int(width), 3))
            frames = [DecodedFrame(frame.source_index, frame.pts_100ns,
                                   frame_store.frame(frame.source_index)) for frame in frames]
        return DecodedMp4(media_path, int(width), int(height), tuple(frames), tuple(packets),
                          waveform, packets[0].pts_100ns, frames[0].pts_100ns,
                          _guid_text(video_subtype), _guid_text(audio_subtype),
                          int(audio_source_rate), int(audio_source_channels), gaps, overlaps,
                          frame_store)
    finally:
        if spool_file is not None:
            try:
                spool_file.close()
            finally:
                if spool_path is not None:
                    spool_path.unlink(missing_ok=True)
        elif spool_path is not None and frame_store is None:
            spool_path.unlink(missing_ok=True)
        for obj in (current_video, native_audio, native_video, audio_type, video_type, reader, attrs):
            _release(obj.value if isinstance(obj, C.c_void_p) else obj)
        if started:
            _check(shutdown(), "MFShutdown")


def resample_video_25fps(decoded: DecodedMp4) -> tuple[SampledVideo, tuple[int, ...], tuple[int, ...]]:
    """Sample-and-hold decoded frames on a 25 FPS grid anchored at video PTS.

    Returns the SyncNet-compatible FPI-shaped sequence, each selected source
    frame index, and each selected source PTS. The grid timestamp is retained
    separately in SampledFrame.timestamp_seconds.
    """
    if not decoded.frames:
        raise ValueError("video contains no decoded frames")
    pts = [frame.pts_100ns for frame in decoded.frames]
    if any(b <= a for a, b in zip(pts, pts[1:])):
        raise ValueError("video PTS must be strictly increasing")
    start, end = pts[0], pts[-1]
    count = (end - start) // TARGET_STEP_HNS + 1
    if count < 7:
        raise ValueError("video is too short for SyncNet crop smoothing; at least seven 25 FPS frames are required")
    selected: list[SampledFrame] = []
    indices: list[int] = []
    source_pts: list[int] = []
    cursor = 0
    for grid_index in range(count):
        target = start + grid_index * TARGET_STEP_HNS
        cursor = max(0, bisect_right(pts, target, lo=cursor) - 1)
        frame = decoded.frames[cursor]
        selected.append(SampledFrame(grid_index, grid_index / TARGET_FPS, frame.rgb))
        indices.append(frame.source_index)
        source_pts.append(frame.pts_100ns)
    metadata = VideoMetadata(str(decoded.path), TARGET_FPS, decoded.width,
                             decoded.height, count, count / TARGET_FPS)
    return SampledVideo(metadata, tuple(selected)), tuple(indices), tuple(source_pts)


def audio_aligned_to_video(decoded: DecodedMp4) -> np.ndarray:
    """Rebase audio by its measured start PTS onto the video start timeline."""
    delta = int(round((decoded.audio_start_pts_100ns - decoded.video_start_pts_100ns)
                      * SAMPLE_RATE / HNS_PER_SECOND))
    if delta >= 0:
        result = np.pad(decoded.audio_mono_16k, (delta, 0))
    else:
        result = decoded.audio_mono_16k[min(-delta, decoded.audio_mono_16k.size):]
    result = np.ascontiguousarray(result, dtype=np.float32)
    if result.size == 0:
        raise ValueError("audio does not overlap the video timeline")
    return result
