from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group
from unfold.admin import ModelAdmin
from unfold.decorators import display
from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm

from .models import User

admin.site.unregister(Group)


@admin.register(Group)
class GroupAdmin(BaseGroupAdmin, ModelAdmin):
    pass


@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm

    list_display = ['display_user', 'email', 'display_level', 'daily_goal_minutes', 'display_role', 'date_joined', 'last_login']
    list_filter = ['cefr_level', 'is_staff', 'is_active', 'date_joined']
    search_fields = ['username', 'email', 'first_name', 'last_name']
    ordering = ['-date_joined']
    list_filter_submit = True

    fieldsets = BaseUserAdmin.fieldsets + (
        ('Learning', {'fields': ('cefr_level', 'daily_goal_minutes')}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('Learning', {'fields': ('email', 'cefr_level')}),
    )

    @display(description='User', header=True)
    def display_user(self, obj):
        return obj.get_full_name() or obj.username, obj.username

    @display(description='CEFR', label=True)
    def display_level(self, obj):
        return obj.cefr_level

    @display(description='Role', label={'Admin': 'danger', 'Staff': 'warning', 'Learner': 'success'})
    def display_role(self, obj):
        if obj.is_superuser:
            return 'Admin'
        return 'Staff' if obj.is_staff else 'Learner'


# Show simplejwt's token tables with the Unfold look as well
from rest_framework_simplejwt.token_blacklist import admin as token_admin  # noqa: E402
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken  # noqa: E402

for model, base in ((OutstandingToken, token_admin.OutstandingTokenAdmin), (BlacklistedToken, token_admin.BlacklistedTokenAdmin)):
    admin.site.unregister(model)
    admin.site.register(model, type(base.__name__, (base, ModelAdmin), {}))
