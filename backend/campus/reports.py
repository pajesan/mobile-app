from django.db.models import Avg, Count, F, Q
from rest_framework import serializers

from .models import ServiceRequest, User


class Filters(serializers.Serializer):
    status = serializers.ChoiceField(choices=ServiceRequest.Status.choices, required=False)
    priority = serializers.ChoiceField(choices=ServiceRequest.Priority.choices, required=False)
    from_date = serializers.DateField(required=False)
    to_date = serializers.DateField(required=False)
    search = serializers.CharField(required=False, max_length=180)
    assigned = serializers.BooleanField(required=False)

    def validate(self, values):
        if "from_date" in values and "to_date" in values and values["from_date"] > values["to_date"]:
            raise serializers.ValidationError("Start date must precede end date.")
        return values


def filter_requests(items, parameters):
    filters = Filters(data={key: value for key, value in parameters.items() if value != ""})
    filters.is_valid(raise_exception=True)
    values = filters.validated_data
    for key, field in [
        ("status", "status"), ("priority", "priority"), ("from_date", "submitted_at__date__gte"),
        ("to_date", "submitted_at__date__lte"),
    ]:
        if key in values:
            items = items.filter(**{field: values[key]})
    if "search" in values:
        term = values["search"]
        items = items.filter(Q(description__icontains=term) | Q(number__icontains=term)
                             | Q(room__building__name__icontains=term))
    if "assigned" in values:
        items = items.filter(technician__isnull=not values["assigned"])
    return items


def summarize(items):
    items = items.order_by()
    counts = dict.fromkeys(ServiceRequest.Status.values, 0)
    counts.update({row["status"]: row["count"] for row in items.values("status").annotate(count=Count("pk"))})
    unresolved = items.exclude(status__in=["completed", "closed"])
    duration = items.filter(completed_at__isnull=False).aggregate(
        average=Avg(F("completed_at") - F("submitted_at"))
    )["average"]
    technicians = User.objects.filter(role=User.Role.TECHNICIAN).annotate(
        count=Count("jobs", filter=Q(jobs__in=unresolved))
    ).order_by("-count", "username")
    return {
        "total": sum(counts.values()), "status": counts,
        "unresolved": sum(counts.values()) - counts["completed"] - counts["closed"],
        "average_hours": round(duration.total_seconds() / 3600, 2) if duration is not None else None,
        "categories": list(items.values(name=F("category__name")).annotate(count=Count("pk")).order_by("-count", "name")),
        "buildings": list(items.values(name=F("room__building__name")).annotate(count=Count("pk")).order_by("-count", "name")),
        "technicians": [{"name": row["username"], "count": row["count"]} for row in technicians.values("username", "count")],
    }
