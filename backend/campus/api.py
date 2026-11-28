from datetime import timedelta

from django.contrib.auth import authenticate
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import generics, mixins, serializers, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.filters import SearchFilter
from rest_framework.permissions import AllowAny, BasePermission, SAFE_METHODS
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from . import models, serializers as schema, services
from .reports import filter_requests, summarize


class Administrator(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.maintenance_admin


class CatalogPermission(Administrator):
    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            request.method in SAFE_METHODS or super().has_permission(request, view)
        )


class Register(generics.CreateAPIView):
    serializer_class = schema.Registration
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class Login(generics.GenericAPIView):
    serializer_class = schema.Login
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    @extend_schema(responses=inline_serializer(
        name="LoginResponse", fields={"token": serializers.CharField(), "user": schema.Profile()},
    ))
    @transaction.atomic
    def post(self, request):
        payload = self.get_serializer(data=request.data)
        payload.is_valid(raise_exception=True)
        user = authenticate(request, **payload.validated_data)
        if user is None:
            return Response({"detail": "Invalid username or password."}, status=401)
        models.User.objects.select_for_update().get(pk=user.pk)
        token, _ = Token.objects.get_or_create(user=user)
        if token.created <= timezone.now() - timedelta(hours=24):
            token.delete()
            token = Token.objects.create(user=user)
        return Response({"token": token.key, "user": schema.Profile(user).data})


class Logout(generics.GenericAPIView):
    serializer_class = schema.Profile

    def post(self, request):
        if isinstance(request.auth, Token):
            request.auth.delete()
        else:
            from django.contrib.auth import logout

            logout(request)
        return Response(status=204)


class Profile(generics.RetrieveUpdateAPIView):
    serializer_class = schema.Profile

    def get_object(self):
        return self.request.user


class Catalog(viewsets.ModelViewSet):
    permission_classes = [CatalogPermission]
    filter_backends = [SearchFilter]

    def get_queryset(self):
        if not self.request.user.is_authenticated or not self.request.user.maintenance_admin:
            return self.queryset.filter(active=True)
        return self.queryset.all()

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError as exc:
            raise ValidationError({"detail": "This item is in use. Deactivate it instead."}) from exc


class Buildings(Catalog):
    queryset = models.Building.objects.all()
    serializer_class = schema.Building
    search_fields = ["name", "code"]


class Rooms(Catalog):
    queryset = models.Room.objects.select_related("building")
    serializer_class = schema.Room
    search_fields = ["number", "description", "building__name"]

    def get_queryset(self):
        items = super().get_queryset()
        if not self.request.user.is_authenticated or not self.request.user.maintenance_admin:
            items = items.filter(building__active=True)
        building = self.request.query_params.get("building")
        if building:
            if not building.isdecimal() or len(building) > 18:
                raise ValidationError({"building": "Enter a valid building ID."})
            items = items.filter(building_id=int(building))
        return items


class Categories(Catalog):
    queryset = models.Category.objects.all()
    serializer_class = schema.Category
    search_fields = ["name", "description"]


class Requests(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    lookup_value_regex = r"[0-9]{1,19}"
    queryset = models.ServiceRequest.objects.none()
    serializer_class = schema.Request

    def get_serializer_class(self):
        return {"retrieve": schema.RequestDetail, "create": schema.Submission}.get(
            self.action, schema.Request
        )

    def get_queryset(self):
        if not self.request.user.is_authenticated:
            return self.queryset
        items = services.requests_for(self.request.user).select_related("room__building", "category", "technician")
        return filter_requests(items, self.request.query_params) if self.action == "list" else items

    def serialize_detail(self, item):
        return schema.RequestDetail(item, context=self.get_serializer_context()).data

    @extend_schema(request=schema.Submission, responses={201: schema.RequestDetail})
    def create(self, request):
        payload = self.get_serializer(data=request.data)
        payload.is_valid(raise_exception=True)
        values = dict(payload.validated_data)
        photo = values.pop("photo", None)
        return Response(self.serialize_detail(services.submit(request.user, values, photo)), status=201)

    def partial_update(self, request, pk=None):
        return Response(self.serialize_detail(services.edit(request.user, pk, schema.Request, request.data)))

    @extend_schema(request=schema.Action, responses=schema.RequestDetail)
    @action(detail=True, methods=["post"], url_path="actions")
    def workflow(self, request, pk=None):
        payload = schema.Action(data=request.data)
        payload.is_valid(raise_exception=True)
        if "photo" in payload.validated_data and payload.validated_data["action"] != "complete":
            raise ValidationError({"photo": "Use the attachment endpoint for additional photos."})
        return Response(self.serialize_detail(services.change(request.user, pk, **payload.validated_data)))

    @extend_schema(request=schema.Photo, responses={201: schema.Attachment})
    @action(detail=True, methods=["post"])
    def attachments(self, request, pk=None):
        payload = schema.Photo(data=request.data)
        payload.is_valid(raise_exception=True)
        item = services.add_photo(request.user, pk, payload.validated_data["photo"])
        return Response(schema.Attachment(item, context=self.get_serializer_context()).data, status=201)


class AttachmentFile(generics.GenericAPIView):
    serializer_class = schema.Attachment

    @extend_schema(responses={(200, "image/jpeg"): bytes})
    def get(self, request, pk):
        item = get_object_or_404(models.Attachment, pk=pk, service_request__in=services.requests_for(request.user))
        try:
            stream = item.image.open("rb")
        except FileNotFoundError as exc:
            raise Http404 from exc
        response = FileResponse(stream, content_type=item.content_type)
        response["Cache-Control"] = "private, no-store"
        return response


class Notifications(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    queryset = models.Notification.objects.none()
    serializer_class = schema.Notification
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        if not self.request.user.is_authenticated:
            return self.queryset
        return self.request.user.notifications.all()


class Reports(generics.GenericAPIView):
    permission_classes = [Administrator]
    serializer_class = schema.Request

    def get(self, request):
        return Response(summarize(filter_requests(models.ServiceRequest.objects.all(), request.query_params)))
