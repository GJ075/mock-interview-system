import array
import math
import re
import sys
import wave
from dataclasses import dataclass

_SPOKEN_TOKEN = re.compile(r"[一-鿿]|[A-Za-z0-9]+")
FILLER_WORDS = ("嗯", "啊", "呃", "额", "那个", "然后", "就是", "其实", "怎么说", "这个")
FRAME_SECONDS = 0.02
MIN_PAUSE_SECONDS = 0.3


@dataclass
class AudioStats:
    duration_sec: float
    speech_duration_sec: float
    silence_sec: float
    silence_ratio: float
    pause_count: int
    longest_pause_sec: float


def count_spoken_chars(text: str) -> int:
    return len(_SPOKEN_TOKEN.findall(text))


def _filler_stats(text: str) -> tuple[int, float, dict[str, int]]:
    details = {word: text.count(word) for word in FILLER_WORDS if text.count(word) > 0}
    filler_count = sum(details.values())
    chars = max(1, count_spoken_chars(text))
    return filler_count, round(filler_count / chars, 4), details


def analyze_wav(wav_path: str) -> AudioStats:
    with wave.open(wav_path, "rb") as wav:
        channels = wav.getnchannels()
        sample_width = wav.getsampwidth()
        sample_rate = wav.getframerate()
        frame_count = wav.getnframes()
        raw = wav.readframes(frame_count)

    if channels != 1 or sample_width != 2 or sample_rate <= 0 or not raw:
        raise ValueError("音频必须为 16kHz 单声道 16-bit PCM")

    samples = array.array("h")
    samples.frombytes(raw)
    if sys.byteorder == "big":
        samples.byteswap()

    frame_length = max(1, int(sample_rate * FRAME_SECONDS))
    num_frames = len(samples) // frame_length
    duration_sec = len(samples) / float(sample_rate)
    if num_frames == 0:
        return AudioStats(duration_sec, 0.0, duration_sec, 1.0, 0, 0.0)

    rms_values: list[float] = []
    for index in range(num_frames):
        start = index * frame_length
        frame = samples[start:start + frame_length]
        energy = sum(value * value for value in frame) / frame_length
        rms_values.append(math.sqrt(energy))

    sorted_rms = sorted(rms_values)
    noise_floor = sorted_rms[int(len(sorted_rms) * 0.2)]
    peak = sorted_rms[-1]
    threshold = max(60.0, noise_floor * 2.0, peak * 0.06)
    active = [rms >= threshold for rms in rms_values] if peak >= 30.0 else [False] * num_frames

    active_count = sum(1 for flag in active if flag)
    frame_duration = frame_length / float(sample_rate)
    speech_duration = active_count * frame_duration
    silence_duration = max(0.0, duration_sec - speech_duration)
    silence_ratio = silence_duration / duration_sec if duration_sec > 0 else 1.0

    active_indices = [index for index, flag in enumerate(active) if flag]
    pause_count = 0
    longest_pause = 0.0
    if active_indices:
        first_active, last_active = active_indices[0], active_indices[-1]
        run = 0
        for index in range(first_active, last_active + 1):
            if not active[index]:
                run += 1
                continue
            if run > 0:
                pause_seconds = run * frame_duration
                if pause_seconds >= MIN_PAUSE_SECONDS:
                    pause_count += 1
                    longest_pause = max(longest_pause, pause_seconds)
                run = 0

    return AudioStats(
        duration_sec=duration_sec,
        speech_duration_sec=speech_duration,
        silence_sec=silence_duration,
        silence_ratio=silence_ratio,
        pause_count=pause_count,
        longest_pause_sec=longest_pause,
    )


def segment_rate_stats(segments: list[dict] | None) -> dict:
    """由 ASR 分段 [{start,end,text}] 真算分段语速及稳定性。

    每段语速 = 该段字数 / 段时长 * 60（字/分钟），过短分段（<0.3s）噪声大予以剔除；
    稳定性用变异系数 cv = 标准差/均值 表示，cv 越小语速越稳。无可用分段时各值为空/None，
    调用方据此标注无数据，而不是编造稳定性分数。
    """
    rates: list[float] = []
    for segment in segments or []:
        if not isinstance(segment, dict):
            continue
        try:
            start = float(segment.get("start") or 0.0)
            end = float(segment.get("end") or 0.0)
        except (TypeError, ValueError):
            continue
        duration = end - start
        chars = count_spoken_chars(str(segment.get("text") or ""))
        if duration < 0.3 or chars <= 0:
            continue
        rates.append(round(chars / duration * 60.0, 1))
    if not rates:
        return {
            "segment_count": 0,
            "segment_rates_cpm": [],
            "segment_rate_mean_cpm": None,
            "segment_rate_stdev_cpm": None,
            "segment_rate_cv": None,
        }
    mean = sum(rates) / len(rates)
    variance = sum((rate - mean) ** 2 for rate in rates) / len(rates)
    stdev = math.sqrt(variance)
    return {
        "segment_count": len(rates),
        "segment_rates_cpm": rates,
        "segment_rate_mean_cpm": round(mean, 1),
        "segment_rate_stdev_cpm": round(stdev, 1),
        # 只有一段时无从谈稳定性，cv 标 None 而非 0（避免误判为极稳）
        "segment_rate_cv": round(stdev / mean, 4) if len(rates) >= 2 and mean > 0 else None,
    }


def build_speech_features(
    audio_stats: AudioStats,
    transcript: str,
    asr_confidence: float | None,
    asr_provider: str,
    asr_model: str,
    *,
    corrected: bool = False,
    segments: list[dict] | None = None,
) -> dict:
    spoken_chars = count_spoken_chars(transcript)
    duration = max(audio_stats.duration_sec, 0.1)
    speech_rate = round(spoken_chars / duration * 60.0, 1)
    filler_count, filler_ratio, filler_words = _filler_stats(transcript)
    return {
        "duration_sec": round(audio_stats.duration_sec, 3),
        "speech_duration_sec": round(audio_stats.speech_duration_sec, 3),
        "silence_sec": round(audio_stats.silence_sec, 3),
        "silence_ratio": round(audio_stats.silence_ratio, 4),
        "pause_count": audio_stats.pause_count,
        "longest_pause_sec": round(audio_stats.longest_pause_sec, 3),
        "speech_rate_cpm": speech_rate,
        "spoken_char_count": spoken_chars,
        "filler_count": filler_count,
        "filler_ratio": filler_ratio,
        "filler_words": filler_words,
        "asr_confidence": round(asr_confidence, 4) if asr_confidence is not None else None,
        "asr_provider": asr_provider,
        "asr_model": asr_model,
        "transcript_corrected": corrected,
        **segment_rate_stats(segments),
    }


def recompute_text_features(
    existing_features: dict,
    corrected_text: str,
    original_asr_text: str | None,
) -> dict:
    features = dict(existing_features or {})
    duration = max(float(features.get("duration_sec") or 0.0), 0.1)
    spoken_chars = count_spoken_chars(corrected_text)
    filler_count, filler_ratio, filler_words = _filler_stats(corrected_text)
    features.update(
        {
            "speech_rate_cpm": round(spoken_chars / duration * 60.0, 1),
            "spoken_char_count": spoken_chars,
            "filler_count": filler_count,
            "filler_ratio": filler_ratio,
            "filler_words": filler_words,
            "transcript_corrected": corrected_text.strip() != (original_asr_text or "").strip(),
        }
    )
    return features
