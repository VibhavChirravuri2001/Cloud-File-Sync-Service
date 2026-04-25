from dataclasses import dataclass, field
from time import perf_counter


@dataclass
class MetricsRegistry:
    uploads_total: int = 0
    failed_uploads: int = 0
    upload_latency_samples_ms: list[float] = field(default_factory=list)
    downloads_total: int = 0
    download_latency_samples_ms: list[float] = field(default_factory=list)
    conflicts_detected: int = 0
    restore_operations: int = 0
    background_job_failures: int = 0
    cache_hits: int = 0
    cache_misses: int = 0

    def snapshot(self) -> dict[str, float | int]:
        avg_upload = (
            sum(self.upload_latency_samples_ms) / len(self.upload_latency_samples_ms)
            if self.upload_latency_samples_ms
            else 0
        )
        avg_download = (
            sum(self.download_latency_samples_ms) / len(self.download_latency_samples_ms)
            if self.download_latency_samples_ms
            else 0
        )
        total_cache = self.cache_hits + self.cache_misses
        cache_hit_rate = self.cache_hits / total_cache if total_cache else 0
        return {
            "uploads_total": self.uploads_total,
            "failed_uploads": self.failed_uploads,
            "avg_upload_latency_ms": round(avg_upload, 2),
            "downloads_total": self.downloads_total,
            "avg_download_latency_ms": round(avg_download, 2),
            "conflicts_detected": self.conflicts_detected,
            "restore_operations": self.restore_operations,
            "background_job_failures": self.background_job_failures,
            "cache_hit_rate": round(cache_hit_rate, 4),
        }


metrics = MetricsRegistry()


class latency_timer:
    def __init__(self, samples: list[float]) -> None:
        self.samples = samples
        self.started_at = 0.0

    def __enter__(self) -> None:
        self.started_at = perf_counter()

    def __exit__(self, *_: object) -> None:
        self.samples.append((perf_counter() - self.started_at) * 1000)
