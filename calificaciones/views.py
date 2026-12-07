from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from calificaciones import servicios
from calificaciones.formato import formatear_factor
from calificaciones.forms import IngresoForm
from calificaciones.models import Calificacion, Mercado, MetodoIngreso, Origen
from cuentas.models import CONSULTAR, INGRESAR
from cuentas.permisos import requiere_permiso

ORIGENES = [
    ("MANUAL", "Corredor – manual"),
    ("ARCHIVO", "Corredor – archivo"),
    ("SISTEMA", "Sistema"),
]


def _filtrar_origen(qs, origen):
    if origen == "SISTEMA":
        return qs.filter(origen=Origen.BOLSA)
    if origen in (MetodoIngreso.MANUAL, MetodoIngreso.ARCHIVO):
        return qs.filter(origen=Origen.CORREDOR, metodo_ingreso=origen)
    return qs


@requiere_permiso(CONSULTAR)
def lista(request):
    """Mantenedor con filtros (HU01, HU10). Solo datos visibles para el corredor (RN07)."""
    visibles = Calificacion.objects.vigentes_para(request.user.corredor)
    ejercicio_defecto = str(timezone.localdate().year - 1)
    filtros = {
        "ejercicio": request.GET.get("ejercicio", ejercicio_defecto),
        "mercado": request.GET.get("mercado", ""),
        "instrumento": request.GET.get("instrumento", ""),
        "origen": request.GET.get("origen", ""),
    }
    qs = visibles
    if filtros["ejercicio"].isdigit():
        qs = qs.filter(ejercicio=int(filtros["ejercicio"]))
    if filtros["mercado"] in Mercado.values:
        qs = qs.filter(mercado=filtros["mercado"])
    if filtros["instrumento"]:
        qs = qs.filter(instrumento=filtros["instrumento"])
    qs = _filtrar_origen(qs, filtros["origen"])

    filas = [
        {
            "cal": cal,
            "factor_afecto": formatear_factor(cal.factor_afecto),
            "factor_exento": formatear_factor(cal.factor_exento),
        }
        for cal in qs
    ]

    años = sorted(set(visibles.values_list("ejercicio", flat=True)) | {int(ejercicio_defecto)}, reverse=True)
    contexto = {
        "seccion": "calificaciones",
        "filtros": filtros,
        "filas": filas,
        "opciones_ejercicio": años,
        "opciones_mercado": Mercado.choices,
        "opciones_instrumento": sorted(set(visibles.values_list("instrumento", flat=True))),
        "opciones_origen": ORIGENES,
    }
    return render(request, "calificaciones/lista.html", contexto)


@requiere_permiso(INGRESAR)
@require_http_methods(["GET", "POST"])
def ingreso(request):
    """Ingreso manual por montos o factores directos, igual al prototipo
    (RF01, RF02; HU02, HU03, HU04)."""
    if request.method == "GET":
        form = IngresoForm(initial={"mercado": Mercado.RENTA_VARIABLE})
        return render(request, "calificaciones/ingreso.html", {"seccion": "ingreso", "form": form})

    form = IngresoForm(request.POST)
    accion = request.POST.get("accion")
    if accion == "calcular":
        form.validar_basicos = False
        form.calcular()
    elif accion == "guardar":
        basicos_ok = form.is_valid()
        composicion = form.composicion()
        if basicos_ok and composicion is not None:
            cal = servicios.ingresar(request.user, form.datos_basicos(), composicion)
            messages.success(
                request,
                f"Calificación guardada: {cal.instrumento} · ejercicio {cal.ejercicio} · "
                f"secuencia {cal.secuencia} · origen {cal.origen_texto}.",
            )
            return redirect("calificaciones:lista")
        if not basicos_ok and composicion is not None:
            form.pestana = "factores"
    status = 200 if accion in ("calcular", "guardar") else 400
    return render(request, "calificaciones/ingreso.html", {"seccion": "ingreso", "form": form}, status=status)
