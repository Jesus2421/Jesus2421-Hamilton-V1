def idle_timeout_elapsed(last_activity_at: float, now: float, timeout_seconds: float) -> bool:
    return now - last_activity_at >= timeout_seconds
