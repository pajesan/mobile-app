from datetime import timedelta
from io import BytesIO
from tempfile import TemporaryDirectory

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .models import Building, Category, Room, ServiceRequest, User


class CampusTests(APITestCase):
    password = "Capstone-dash-5946!"

    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user("student", password=cls.password)
        cls.other = User.objects.create_user("other", password=cls.password)
        cls.tech = User.objects.create_user("tech", password=cls.password, role=User.Role.TECHNICIAN)
        cls.other_tech = User.objects.create_user("other_tech", password=cls.password, role=User.Role.TECHNICIAN)
        cls.manager = User.objects.create_user("manager", password=cls.password, role=User.Role.ADMIN)
        cls.building = Building.objects.create(name="Orchid Hall", code="ORCH")
        cls.room = Room.objects.create(building=cls.building, number="101")
        cls.category = Category.objects.create(name="Plumbing")
        cls.values = {"category": cls.category.pk, "room": cls.room.pk, "description": "Leaking sink"}

    def setUp(self):
        cache.clear()
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        override = self.settings(MEDIA_ROOT=media.name, SECURE_SSL_REDIRECT=False)
        override.enable()
        self.addCleanup(override.disable)

    def api_login(self, user):
        self.client.credentials()
        result = self.client.post("/api/auth/login/", {"username": user.username, "password": self.password})
        self.assertEqual(result.status_code, 200, result.data)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {result.data['token']}")
        return result.data["token"]

    def photo(self):
        data = BytesIO()
        Image.new("RGB", (4, 4), "green").save(data, "PNG")
        return SimpleUploadedFile("demo.png", data.getvalue(), content_type="image/png")

    def post_action(self, path, action, **values):
        return self.client.post(path + "actions/", {"action": action, **values}, format="multipart")

    def test_registration_profile_logout_and_expiry(self):
        result = self.client.post("/api/auth/register/", {
            "username": "new-student", "password": self.password, "role": "administrator",
        })
        self.assertEqual(result.status_code, 201, result.data)
        user = User.objects.get(username="new-student")
        self.assertEqual(user.role, User.Role.REQUESTER)
        key = self.api_login(user)
        result = self.client.patch("/api/profile/", {"first_name": "Ari", "role": "technician"})
        self.assertEqual(result.data["first_name"], "Ari")
        self.assertEqual(result.data["role"], "requester")
        self.assertEqual(self.client.post("/api/auth/logout/").status_code, 204)
        self.assertEqual(self.client.get("/api/profile/").status_code, 401)
        self.assertFalse(Token.objects.filter(key=key).exists())
        key = self.api_login(user)
        Token.objects.filter(key=key).update(created=timezone.now() - timedelta(days=2))
        self.assertEqual(self.client.get("/api/profile/").status_code, 401)
        self.assertNotEqual(self.api_login(user), key)

    def test_catalog_crud_and_active_only(self):
        self.api_login(self.student)
        self.assertEqual(self.client.post("/api/buildings/", {"name": "Test", "code": "TEST"}).status_code, 403)
        self.api_login(self.manager)
        building = self.client.post("/api/buildings/", {"name": "Test", "code": "TEST"})
        self.assertEqual(building.status_code, 201)
        bid = building.data["id"]
        room = self.client.post("/api/rooms/", {"building": bid, "number": "310"})
        self.assertEqual(room.status_code, 201, room.data)
        rid = room.data["id"]
        self.assertEqual(self.client.patch(f"/api/rooms/{rid}/", {"description": "Lab"}).status_code, 200)
        cat = self.client.post("/api/categories/", {"name": "Electrical"})
        self.assertEqual(cat.status_code, 201)
        cid = cat.data["id"]
        self.assertEqual(self.client.patch(f"/api/categories/{cid}/", {"active": False}).status_code, 200)
        self.assertEqual(self.client.patch(f"/api/buildings/{bid}/", {"active": False}).status_code, 200)
        self.api_login(self.student)
        self.assertFalse(self.client.get(f"/api/rooms/?building={bid}").data["results"])
        self.assertEqual(self.client.get(f"/api/categories/{cid}/").status_code, 404)
        self.api_login(self.manager)
        self.assertEqual(self.client.delete(f"/api/rooms/{rid}/").status_code, 204)
        self.assertEqual(self.client.delete(f"/api/buildings/{bid}/").status_code, 204)
        self.assertEqual(self.client.delete(f"/api/categories/{cid}/").status_code, 204)

    def test_maintenance_lifecycle_api_and_web(self):
        self.api_login(self.student)
        invalid = self.client.post("/api/requests/", {
            **self.values, "photo": SimpleUploadedFile("fake.png", b"not an image", content_type="image/png"),
        }, format="multipart")
        self.assertEqual(invalid.status_code, 400, invalid.data)
        valid = self.client.post("/api/requests/", {**self.values, "photo": self.photo()}, format="multipart")
        self.assertEqual(valid.status_code, 201, valid.data)
        pk = valid.data["id"]
        path = f"/api/requests/{pk}/"
        desk = f"/requests/{pk}/"
        attachment_path = f"/api/attachments/{valid.data['attachments'][0]['id']}/file/"
        self.assertEqual(self.client.patch(path, {"description": "Sink leaks continuously"}).status_code, 200)
        self.assertEqual(self.client.get(attachment_path).status_code, 200)
        self.assertEqual(self.post_action(path, "priority", priority="critical").status_code, 403)
        self.api_login(self.other)
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.get(attachment_path).status_code, 404)
        self.api_login(self.manager)
        self.assertEqual(self.post_action(path, "assign", technician=self.tech.pk).status_code, 403)
        self.client.credentials()
        self.assertTrue(self.client.login(username=self.manager.username, password=self.password))
        self.assertContains(self.client.get(desk), "Sink leaks continuously")
        for action, values in [
            ("review", {}), ("priority", {"priority": "high"}), ("assign", {"technician": self.tech.pk}),
        ]:
            self.assertRedirects(self.client.post(desk, {"action": action, **values}), desk)
        self.assertEqual(ServiceRequest.objects.get(pk=pk).status, "assigned")
        self.client.logout()
        self.api_login(self.other_tech)
        self.assertEqual(self.post_action(path, "start").status_code, 404)
        self.api_login(self.tech)
        self.assertEqual(self.client.get("/api/requests/").data["count"], 1)
        self.assertEqual(self.client.get(attachment_path).status_code, 200)
        self.assertEqual(self.post_action(path, "start").status_code, 200)
        self.assertEqual(self.post_action(path, "progress", remarks="Replaced the washer.").status_code, 200)
        self.assertEqual(self.post_action(path, "complete", remarks="Leak fixed.").status_code, 400)
        done = self.post_action(path, "complete", remarks="Leak fixed.", photo=self.photo())
        self.assertEqual(done.status_code, 200, done.data)
        self.assertEqual(len(done.data["attachments"]), 2)
        self.assertEqual(len(done.data["work_updates"]), 1)
        alerts = self.client.get("/api/notifications/").data["results"]
        self.assertTrue(any("Assign" in item["message"] for item in alerts))
        self.assertTrue(self.client.patch(f"/api/notifications/{alerts[0]['id']}/", {"read": True}).data["read"])
        self.api_login(self.student)
        self.assertEqual(self.client.patch(path, {"description": "late"}).status_code, 403)
        self.assertEqual(self.client.get(path).data["completion_notes"], "Leak fixed.")
        self.assertEqual(self.post_action(path, "close").data["status"], "closed")
        self.assertEqual(self.client.get("/api/reports/").status_code, 403)
        self.api_login(self.manager)
        report = self.client.get("/api/reports/").data
        self.assertEqual((report["total"], report["status"]["closed"], report["unresolved"]), (1, 1, 0))
        self.assertIsNotNone(report["average_hours"])
        item = ServiceRequest.objects.get(pk=pk)
        self.assertEqual(list(item.history.values_list("action", flat=True)),
                         ["submitted", "edited", "review", "priority", "assign", "start", "progress", "complete", "acknowledged"])
        self.assertEqual(item.priority, "high")
        self.assertEqual(item.assignments.get().technician, self.tech)

    def test_administrator_manages_technician_accounts(self):
        self.assertTrue(self.client.login(username=self.student.username, password=self.password))
        self.assertEqual(self.client.get("/accounts/").status_code, 403)
        self.client.logout()
        self.assertTrue(self.client.login(username=self.manager.username, password=self.password))
        self.assertContains(self.client.get("/"), "Average turnaround (hours)")
        self.assertContains(self.client.get("/reports/"), "Reports and analytics")
        self.assertContains(self.client.get("/accounts/"), self.tech.username)
        values = {"username": "new-tech", "role": "administrator",
                  "password1": self.password, "password2": self.password}
        self.assertEqual(self.client.post("/accounts/new/", values).status_code, 200)
        self.assertFalse(User.objects.filter(username="new-tech").exists())
        values["role"] = "technician"
        self.assertRedirects(self.client.post("/accounts/new/", values), "/accounts/")
        user = User.objects.get(username="new-tech")
        self.assertTrue(user.check_password(self.password))
        self.assertEqual(user.role, User.Role.TECHNICIAN)
        self.assertEqual(self.client.get(f"/accounts/{self.manager.pk}/").status_code, 404)

    def test_reassignment_and_admin_closure(self):
        self.api_login(self.student)
        created = self.client.post("/api/requests/", self.values)
        self.assertEqual(created.status_code, 201)
        path = f"/api/requests/{created.data['id']}/"
        self.api_login(self.manager)
        self.assertEqual(self.post_action(path, "review").status_code, 200)
        self.assertEqual(self.post_action(path, "assign", technician=self.tech.pk).status_code, 200)
        active = self.client.get("/api/reports/?status=assigned").data
        self.assertEqual(active["unresolved"], 1)
        self.assertEqual(active["technicians"][0], {"count": 1, "name": self.tech.username})
        self.assertEqual(active["buildings"], [{"name": "Orchid Hall", "count": 1}])
        self.assertEqual(active["categories"], [{"name": "Plumbing", "count": 1}])
        self.assertEqual(self.post_action(path, "assign", technician=self.other_tech.pk).status_code, 200)
        self.api_login(self.tech)
        self.assertEqual(self.client.get(path).status_code, 404)
        self.api_login(self.other_tech)
        self.assertEqual(self.post_action(path, "start").status_code, 200)
        photo = self.client.post(path + "attachments/", {"photo": self.photo()}, format="multipart")
        self.assertEqual(photo.status_code, 201)
        self.assertTrue(photo.data["completion"])
        self.assertEqual(self.post_action(path, "complete", remarks="Repaired.").status_code, 200)
        self.api_login(self.manager)
        result = self.post_action(path, "close", remarks="Verified repair.")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data["history"][-1]["action"], "closed")
        self.assertEqual(len(result.data["assignments"]), 2)
