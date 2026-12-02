from django.conf import settings
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from app.employees.services import selected_user
from app.validation.station_glossary import station_names
from app.validation.translation_check import split_pid
from app.imports.models import SourceRowSnapshot
from app.imports.schema import channel_config, snapshot_columns
from .offline import available as offline_available

from .forms import TranslationForm
from .services import EXAMPLES, TranslationError, ai_configured, translate


@never_cache
@sensitive_post_parameters("thai_text")
@require_http_methods(["GET", "POST"])
def index(request):
    if settings.APP_ENV != "dev":
        raise Http404()
    if selected_user(request) is None:
        return redirect("home")
    form = TranslationForm(request.POST if request.method == "POST" else None)
    result, error, status = None, None, 200
    if request.method == "POST":
        if form.is_valid():
            try:
                result = translate(form.cleaned_data["thai_text"], request.POST.get("engine", "ai"))
            except TranslationError as exc:
                error, status = str(exc), exc.status
        else:
            status = 422
    response = render(request, "pid_translate.html", {
        "form": form, "result": result, "translation_error": error,
        "ai_ready": ai_configured(), "examples": EXAMPLES,
        "station_count": len(station_names()),
        "offline_ready": offline_available(),
    }, status=status)
    response["Referrer-Policy"] = "same-origin"
    return response


@never_cache
@require_http_methods(["GET", "POST"])
def source_draft(request, snapshot_id, channel):
    if settings.APP_ENV != "dev" or channel not in {"PID", "TTS"}:
        raise Http404()
    actor = selected_user(request)
    if actor is None:
        return redirect("home")
    snapshot = get_object_or_404(SourceRowSnapshot.objects.select_related("batch__source", "batch__mapping"), pk=snapshot_id, batch__source__is_mock=False)
    if snapshot.formatted_cells.get("A", "").strip() != actor.display_name:
        raise Http404()
    config = channel_config(channel, snapshot_columns(snapshot))
    original = snapshot.formatted_cells.get(config["text"], "")
    if not original.strip():
        raise Http404()
    if request.method == "GET":
        return redirect(reverse("my_records") + f"?channel={channel}")
    thai, _ = split_pid(original)
    result, error, status = None, None, 200
    try:
        engine = "ai" if request.POST.get("engine") == "ai" else "offline"
        result = translate(thai, engine)
    except TranslationError as exc:
        error, status = str(exc), exc.status
    response = JsonResponse({
        "text": result.text if result else None,
        "copy_allowed": result.copy_allowed if result else False,
        "message": "\n".join(result.warnings) if result and not result.copy_allowed else "",
        "error": error,
    }, status=status)
    response["Referrer-Policy"] = "same-origin"
    return response
