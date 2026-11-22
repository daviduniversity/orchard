from .services import menu_for_user


def menu(request):
    return {"menu_items": menu_for_user(getattr(request, "user", None))}
