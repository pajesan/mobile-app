from io import BytesIO
from uuid import uuid4

from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from PIL import Image, ImageOps
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import Assignment, Attachment, Notification, RequestEvent, ServiceRequest, User, WorkUpdate

Status = ServiceRequest.Status


def requests_for(user):
    items = ServiceRequest.objects.all()
    if user.maintenance_admin:
        return items
    field = "technician" if user.role == User.Role.TECHNICIAN else "requester"
    return items.filter(**{field: user})


def record(item, actor, action, remarks="", recipients=()):
    RequestEvent.objects.create(service_request=item, actor=actor, action=action,
                                status=item.status, remarks=remarks)
    Notification.objects.bulk_create([
        Notification(recipient_id=pk, service_request=item,
                     message=f"{item.number}: {action.replace('_', ' ').capitalize()}")
        for pk in set(recipients) if pk and pk != actor.pk
    ])


def prepare_photo(upload):
    if upload.size > 5 * 1024 * 1024:
        raise ValidationError({"photo": "Choose an image up to 5 MB."})
    try:
        with Image.open(upload, formats=["JPEG", "PNG", "WEBP"]) as source:
            if source.width * source.height > 20_000_000:
                raise ValueError("Image dimensions exceed the limit.")
            output = BytesIO()
            ImageOps.exif_transpose(source).convert("RGB").save(output, format="JPEG", quality=85)
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ValidationError({"photo": "Choose a valid JPEG, PNG, or WebP image."}) from exc
    return ContentFile(output.getvalue(), name=f"{uuid4().hex}.jpg")


def attach(item, actor, photo, completion=False):
    return Attachment.objects.create(service_request=item, uploaded_by=actor,
                                     image=photo, content_type="image/jpeg", completion=completion)


@transaction.atomic
def submit(actor, values, photo=None):
    if actor.maintenance_admin or actor.role != User.Role.REQUESTER:
        raise PermissionDenied()
    item = ServiceRequest.objects.create(requester=actor, **values)
    admins = User.objects.filter(is_active=True).filter(
        Q(role=User.Role.ADMIN) | Q(is_superuser=True)
    ).values_list("pk", flat=True)
    record(item, actor, "submitted", recipients=admins)
    if photo:
        attach(item, actor, photo)
    return item


@transaction.atomic
def edit(actor, pk, serializer_class, values):
    item = get_object_or_404(requests_for(actor).select_for_update(), pk=pk)
    if item.requester_id != actor.pk or item.status != Status.SUBMITTED:
        raise PermissionDenied("Only the requester can edit a submitted request.")
    serializer = serializer_class(item, data=values, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    record(item, actor, "edited")
    return item


ACTIONS = {
    "review": (Status.REVIEW, {Status.SUBMITTED}),
    "assign": (None, {Status.REVIEW, Status.ASSIGNED, Status.PROGRESS}),
    "priority": (None, set(Status.values) - {Status.CLOSED}),
    "start": (Status.PROGRESS, {Status.ASSIGNED}),
    "progress": (None, {Status.PROGRESS}),
    "complete": (Status.COMPLETED, {Status.PROGRESS}),
    "close": (Status.CLOSED, {Status.COMPLETED}),
}


def allowed_actions(actor, item):
    if actor.maintenance_admin:
        actions = ("review", "assign", "priority", "close")
    elif actor.role == User.Role.TECHNICIAN and actor.pk == item.technician_id:
        actions = ("start", "progress", "complete")
    elif actor.role == User.Role.REQUESTER and actor.pk == item.requester_id:
        actions = ("close",)
    else:
        actions = ()
    return [action for action in actions if item.status in ACTIONS[action][1]]


@transaction.atomic
def change(actor, pk, action, remarks="", technician=None, priority=None, photo=None):
    item = get_object_or_404(requests_for(actor).select_for_update(), pk=pk)
    if action not in allowed_actions(actor, item):
        raise PermissionDenied("This workflow action is unavailable.")
    recipients = [item.requester_id, item.technician_id]
    next_status = ACTIONS[action][0]
    if action == "assign":
        user = User.objects.filter(pk=technician, role=User.Role.TECHNICIAN, is_active=True).first()
        if not user or user.pk == item.technician_id:
            raise ValidationError({"technician": "Choose a different active technician."})
        item.technician = user
        if item.status == Status.REVIEW:
            next_status = Status.ASSIGNED
        Assignment.objects.create(service_request=item, assigned_by=actor, technician=user)
        recipients.append(user.pk)
        remarks = f"Assigned to {user.username}. {remarks}".strip()
    elif action == "priority":
        if priority not in ServiceRequest.Priority.values:
            raise ValidationError({"priority": "Choose a valid priority."})
        remarks = f"Priority changed from {item.priority} to {priority}. {remarks}".strip()
        item.priority = priority
    elif action == "progress":
        if not remarks:
            raise ValidationError({"remarks": "Enter work performed."})
        WorkUpdate.objects.create(service_request=item, technician=actor, notes=remarks)
    elif action == "complete":
        evidence_exists = item.attachments.filter(completion=True, uploaded_by=actor).exists()
        if not remarks or not (photo or evidence_exists):
            raise ValidationError({"detail": "Completion notes and evidence are required."})
        item.completed_at = timezone.now()
        item.completion_notes = remarks
        if photo:
            attach(item, actor, photo, completion=True)
    elif action == "close":
        item.closed_at = timezone.now()
        action = "closed" if actor.maintenance_admin else "acknowledged"
    if next_status:
        item.status = next_status
    item.save()
    record(item, actor, action, remarks, recipients)
    return item


@transaction.atomic
def add_photo(actor, pk, photo):
    item = get_object_or_404(requests_for(actor).select_for_update(), pk=pk)
    before = item.requester_id == actor.pk and item.status == Status.SUBMITTED
    after = "complete" in allowed_actions(actor, item)
    if not (before or after):
        raise PermissionDenied()
    record(item, actor, "photo_added")
    return attach(item, actor, photo, completion=after)
