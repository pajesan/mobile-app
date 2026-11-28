from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from . import models, services


class Profile(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()

    def get_role(self, user) -> str:
        return models.User.Role.ADMIN if user.maintenance_admin else user.role
    class Meta:
        model = models.User
        fields = ["id", "username", "first_name", "last_name", "email", "role"]
        read_only_fields = ["username", "role"]


class Registration(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)

    class Meta:
        model = models.User
        fields = ["id", "username", "password", "first_name", "last_name", "email"]

    def validate(self, values):
        try:
            validate_password(values["password"], models.User(**values))
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return values

    def create(self, validated_data):
        return models.User.objects.create_user(**validated_data)


class Login(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(trim_whitespace=False, max_length=128, write_only=True)


class Building(serializers.ModelSerializer):
    class Meta:
        model = models.Building
        fields = "__all__"


class Room(serializers.ModelSerializer):
    class Meta:
        model = models.Room
        fields = "__all__"

    def validate_building(self, building):
        if self.instance and building.pk != self.instance.building_id:
            if models.ServiceRequest.objects.filter(room=self.instance).exists():
                raise serializers.ValidationError("A room with request history cannot change buildings.")
        return building


class Category(serializers.ModelSerializer):
    class Meta:
        model = models.Category
        fields = "__all__"


class Photo(serializers.Serializer):
    photo = serializers.FileField()

    def validate_photo(self, upload):
        return services.prepare_photo(upload)


class Attachment(serializers.ModelSerializer):
    url = serializers.HyperlinkedIdentityField(view_name="attachment-file")

    class Meta:
        model = models.Attachment
        fields = ["id", "url", "completion", "created_at"]


class Request(serializers.ModelSerializer):
    building = serializers.IntegerField(source="room.building_id", read_only=True)
    building_name = serializers.CharField(source="room.building.name", read_only=True)
    room_number = serializers.CharField(source="room.number", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)
    technician_name = serializers.CharField(source="technician.username", read_only=True, default=None)

    class Meta:
        model = models.ServiceRequest
        fields = [
            "id", "number", "status", "priority", "requester", "technician", "technician_name",
            "category", "category_name", "room", "room_number", "building", "building_name",
            "description", "submitted_at", "completed_at", "closed_at", "completion_notes",
        ]
        read_only_fields = ["status", "priority", "requester", "technician", "submitted_at",
                            "completed_at", "closed_at", "completion_notes"]

    def validate_room(self, room):
        if not room.active or not room.building.active:
            raise serializers.ValidationError("Select an active room in an active building.")
        return room

    def validate_category(self, category):
        if not category.active:
            raise serializers.ValidationError("Select an active category.")
        return category


class Submission(Request):
    photo = serializers.FileField(required=False, write_only=True)

    class Meta(Request.Meta):
        fields = Request.Meta.fields + ["photo"]

    def validate_photo(self, upload):
        return services.prepare_photo(upload)


class RequestDetail(Request):
    attachments = Attachment(many=True, read_only=True)
    history = serializers.SerializerMethodField()
    work_updates = serializers.SerializerMethodField()
    assignments = serializers.SerializerMethodField()

    class Meta(Request.Meta):
        fields = Request.Meta.fields + ["attachments", "history", "work_updates", "assignments"]

    def get_history(self, item) -> list[dict]:
        return list(item.history.values("action", "status", "remarks", "created_at", "actor__username"))

    def get_work_updates(self, item) -> list[dict]:
        return list(item.work_updates.values("notes", "created_at", "technician__username"))

    def get_assignments(self, item) -> list[dict]:
        return list(item.assignments.values("created_at", "technician__username", "assigned_by__username"))


class Action(Photo):
    photo = serializers.FileField(required=False)
    action = serializers.ChoiceField(choices=list(services.ACTIONS))
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=4000)
    technician = serializers.IntegerField(required=False, min_value=1)
    priority = serializers.ChoiceField(required=False, choices=models.ServiceRequest.Priority.choices)


class Notification(serializers.ModelSerializer):
    class Meta:
        model = models.Notification
        fields = ["id", "service_request", "message", "read", "created_at"]
        read_only_fields = ["service_request", "message", "created_at"]
