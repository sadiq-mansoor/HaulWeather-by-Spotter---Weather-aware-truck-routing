from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from rest_framework import serializers


class TripInput(serializers.Serializer):
    load = serializers.FloatField(max_value=50000)
    spacing = serializers.JSONField(required=False, allow_null=True)
    demo = serializers.BooleanField(default=False)
    scenario = serializers.ChoiceField(
        choices=("storm", "closure"), required=False, allow_null=True
    )
    departure = serializers.CharField(required=False)
    departureLocal = serializers.CharField(required=False)
    leaveInOneHour = serializers.BooleanField(default=False)

    def validate_load(self, weight):
        import math

        if isinstance(self.initial_data["load"], bool) or not math.isfinite(weight) or weight <= 0:
            raise serializers.ValidationError("Cargo weight must be above 0 and at most 50,000 lb.")
        return weight

    def validate_spacing(self, spacing):
        if spacing is not None and (type(spacing) is not int or spacing not in (10, 25, 50)):
            raise serializers.ValidationError("Spacing must be 10, 25 or 50 miles.")
        return spacing


def parse_departure(data, zone, now=None):
    from datetime import timedelta

    if data.get("leaveInOneHour"):
        return (now or datetime.now(UTC)) + timedelta(hours=1)
    try:
        if "departureLocal" in data:
            wall = datetime.fromisoformat(data["departureLocal"])
            if wall.tzinfo is not None:
                raise ValueError
            tz = ZoneInfo(zone)
            candidates = set()
            for fold in (0, 1):
                utc = wall.replace(tzinfo=tz, fold=fold).astimezone(UTC)
                if utc.astimezone(tz).replace(tzinfo=None) == wall:
                    candidates.add(utc)
            if len(candidates) != 1:
                raise ValueError(
                    "This origin-local time is skipped or repeated by daylight saving. Choose another time."
                )
            return candidates.pop()
        departure = datetime.fromisoformat(data["departure"])
        if departure.utcoffset() is None:
            raise ValueError
        return departure.astimezone(UTC)
    except (KeyError, OverflowError, ValueError) as exc:
        raise ValueError(
            str(exc)
            if "daylight saving" in str(exc)
            else "Enter an origin-local departure or an ISO timestamp with offset."
        ) from None
