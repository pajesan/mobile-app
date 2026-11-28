from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from campus import models, services


class Command(BaseCommand):
    help = "Create fictional campus facilities, accounts, and one maintenance request."

    def add_arguments(self, parser):
        parser.add_argument("--password", required=True)

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo records require DJANGO_DEBUG=1.")
        password = options["password"]
        if len(password) < 12:
            raise CommandError("Use a demo password of at least 12 characters.")
        accounts = {}
        for name, role in [
            ("demo_student", models.User.Role.REQUESTER),
            ("demo_technician", models.User.Role.TECHNICIAN),
            ("demo_manager", models.User.Role.ADMIN),
        ]:
            user, created = models.User.objects.get_or_create(
                username=name, defaults={"role": role, "email": f"{name}@example.test"},
            )
            if not created and user.role != role:
                raise CommandError(f"{name} already exists with a different role.")
            if created:
                user.set_password(password)
                user.save(update_fields=["password"])
            accounts[name] = user
        building, _ = models.Building.objects.get_or_create(code="ORCH", defaults={"name": "Orchid Hall"})
        room, _ = models.Room.objects.get_or_create(
            building=building, number="101", defaults={"description": "Fictional science classroom"},
        )
        for label in [
            "Electrical Maintenance", "Plumbing Maintenance", "Furniture Repair", "Classroom Facilities",
            "Building Maintenance", "IT Equipment", "Air Conditioning", "Other",
        ]:
            models.Category.objects.get_or_create(name=label)
        category = models.Category.objects.get(name="Plumbing Maintenance")
        description = "Demonstration: the left classroom sink drips after the valve closes."
        student = accounts["demo_student"]
        if not models.ServiceRequest.objects.filter(requester=student, description=description).exists():
            services.submit(student, {"category": category, "room": room, "description": description})
        self.stdout.write(self.style.SUCCESS("Fictional demo records are available."))
