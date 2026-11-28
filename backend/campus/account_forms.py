from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User

MANAGED_ROLES = [(value, label) for value, label in User.Role.choices if value != User.Role.ADMIN]


class ManagedAccountForm(forms.ModelForm):
    role = forms.ChoiceField(choices=MANAGED_ROLES)

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "role", "is_active"]

    def clean(self):
        values = super().clean()
        if self.instance.pk and (not values.get("is_active") or values.get("role") != User.Role.TECHNICIAN):
            if self.instance.jobs.filter(status__in=["assigned", "in_progress"]).exists():
                raise forms.ValidationError("Reassign this technician's active jobs before changing the account.")
        return values


class NewAccountForm(UserCreationForm):
    role = forms.ChoiceField(choices=MANAGED_ROLES)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["username", "first_name", "last_name", "email", "role"]
