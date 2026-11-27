from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied

from .models import Role
from .services import user_has_role


class RoleRequiredMixin(LoginRequiredMixin):
    """Пропускає лише користувачів із ролями з allowed_roles.

    Неавтентифікованого користувача перенаправляє на сторінку входу,
    автентифікованому з іншою роллю повертає 403.
    """

    allowed_roles = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not user_has_role(request.user, self.allowed_roles):
            raise PermissionDenied("Недостатньо прав для перегляду цієї сторінки.")
        return super().dispatch(request, *args, **kwargs)


class OwnerRequiredMixin(RoleRequiredMixin):
    """Доступ лише для власника (фінанси, звіти)."""

    allowed_roles = (Role.OWNER,)
