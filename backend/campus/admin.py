from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.forms import ModelForm, ValidationError

from .models import Building, Category, Room, ServiceRequest, User


@admin.register(User)
class Accounts(UserAdmin):
    list_display = ("username", "email", "role", "is_active")
    list_filter = ("role", "is_active")
    fieldsets = UserAdmin.fieldsets + (("Campus role", {"fields": ("role",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("Campus role", {"fields": ("role",)}),)

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    has_add_permission = has_change_permission = has_delete_permission = has_view_permission


class CatalogAdmin(admin.ModelAdmin):
    list_filter = ("active",)

    def has_module_permission(self, request):
        return request.user.maintenance_admin

    def has_view_permission(self, request, obj=None):
        return request.user.maintenance_admin

    has_add_permission = has_change_permission = has_delete_permission = has_view_permission


@admin.register(Building)
class Buildings(CatalogAdmin):
    list_display = ("code", "name", "active")
    search_fields = ("code", "name")


class RoomForm(ModelForm):
    class Meta:
        model = Room
        fields = "__all__"

    def clean_building(self):
        building = self.cleaned_data["building"]
        if self.instance.pk and self.instance.building_id != building.pk:
            if ServiceRequest.objects.filter(room=self.instance).exists():
                raise ValidationError("Rooms with request history cannot move buildings.")
        return building


@admin.register(Room)
class Rooms(CatalogAdmin):
    form = RoomForm
    list_display = ("number", "building", "active")
    search_fields = ("number", "description", "building__name")


@admin.register(Category)
class Categories(CatalogAdmin):
    list_display = ("name", "active")
    search_fields = ("name", "description")


class CampusAdminSite(admin.AdminSite):
    site_header = "Campus facilities management"
    site_title = "Campus facilities"
    index_title = "Manage facilities and accounts"
    site_url = "/"

    def has_permission(self, request):
        return request.user.is_authenticated and request.user.maintenance_admin


site = CampusAdminSite(name="admin")
site.register(Building, Buildings)
site.register(Room, Rooms)
site.register(Category, Categories)
site.register(User, Accounts)
