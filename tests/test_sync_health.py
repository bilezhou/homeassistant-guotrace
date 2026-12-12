"""Quality indicators for normalized snapshots."""
import pytest


@pytest.mark.parametrize(
    ("previous", "current", "warn"),
    [(50, 26, True), (26, 50, True), (10, 1, True), (1, 0, True),
     (50, 49, False), (2, 3, False), (0, 0, False), (23, 23, False)],
)
def test_snapshot_range_notice(models, previous, current, warn):
    def snapshot(count):
        parcels = [models.Parcel("a", "demo", str(i)) for i in range(count)]
        return models.ParcelSnapshot("a", "demo", parcels, "2026-12-12T09:00:00Z")

    after = snapshot(current)
    assert bool(after.coverage_notice(snapshot(previous))) is warn
    assert after.coverage_notice(None) == ""
    assert after.counts["total"] == current
    other = snapshot(previous)
    other.account_id = "other"
    assert not after.coverage_notice(other)
