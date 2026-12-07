from django.contrib.auth.decorators import login_required
from django.db.models import Max
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_safe

from calificaciones.models import Calificacion


@require_safe
def live(request):
    """Confirma que Django responde; no certifica disponibilidad de las bases."""
    response = JsonResponse({"status": "ok", "phase": 1})
    response["Cache-Control"] = "no-store"
    return response


@login_required
def inicio(request):
    usuario = request.user
    contexto = {"seccion": "inicio", "ejercicio": timezone.localdate().year - 1}
    if usuario.corredor_id is not None:
        visibles = Calificacion.objects.vigentes_para(usuario.corredor)
        contexto.update(
            total_ejercicio=visibles.filter(ejercicio=contexto["ejercicio"]).count(),
            total_vigentes=visibles.count(),
            ultima=visibles.aggregate(m=Max("actualizado_en"))["m"],
        )
    return render(request, "inicio.html", contexto)


@login_required
def pendiente(request, seccion, titulo):
    """Secciones del prototipo que se construyen en entregas posteriores."""
    return render(request, "pendiente.html", {"seccion": seccion, "titulo": titulo})
