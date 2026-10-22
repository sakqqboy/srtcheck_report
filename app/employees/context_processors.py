from .services import selected_user


def current_operator(request):
    return {"selected_user": selected_user(request)}
