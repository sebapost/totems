"""Catálogo central: colas, servicios y ventanillas (TD-07). Ver docs/glosario.md."""

from datetime import time

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models

PATRON_PREFIJO = r"^[A-Z]{1,3}$"


class OrdenCola(models.TextChoices):
    EMISION = "emision", "Orden de emisión"
    ALTERNANCIA = "alternancia", "Alternancia ponderada entre sus servicios"


class AsignacionCola(models.TextChoices):
    SOLICITUD = "solicitud", "A solicitud del operador"
    AUTOMATICA = "automatica", "Automática a un puesto libre"


class SeleccionPuesto(models.TextChoices):
    MAYOR_TIEMPO = "mayor_tiempo", "Puesto libre hace más tiempo"
    ROTACION = "rotacion", "Rotación entre puestos"


class Cola(models.Model):
    """Reglas de orden en atencion.motor; se documentan en docs/glosario.md."""

    nombre = models.CharField(max_length=80, unique=True)
    orden = models.CharField(max_length=12, choices=OrdenCola.choices, default=OrdenCola.EMISION)
    regla_preferencial = models.BooleanField(
        default=False, help_text="Los turnos preferenciales se atienden antes que los ordinarios."
    )
    posicion_ciclo = models.PositiveIntegerField(
        default=0, editable=False, help_text="Lugar del ciclo de alternancia que sigue."
    )
    asignacion = models.CharField(
        max_length=12, choices=AsignacionCola.choices, default=AsignacionCola.SOLICITUD
    )
    seleccion_puesto = models.CharField(
        max_length=12,
        choices=SeleccionPuesto.choices,
        default=SeleccionPuesto.MAYOR_TIEMPO,
        help_text="Solo para la asignación automática.",
    )
    ultima_ventanilla = models.ForeignKey(
        "Ventanilla",
        null=True,
        blank=True,
        editable=False,
        on_delete=models.SET_NULL,
        related_name="+",
        help_text="Último puesto que recibió un turno automático (rotación).",
    )

    class Meta:
        ordering = ["nombre"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(orden__in=OrdenCola.values), name="cola_orden_valido"
            ),
            models.CheckConstraint(
                condition=models.Q(asignacion__in=AsignacionCola.values),
                name="cola_asignacion_valida",
            ),
            models.CheckConstraint(
                condition=models.Q(seleccion_puesto__in=SeleccionPuesto.values),
                name="cola_seleccion_valida",
            ),
        ]

    def __str__(self) -> str:
        return self.nombre


class PoliticaDestino(models.TextChoices):
    """Qué hacer si la ventanilla fija de un botón no está atendiendo (TD-08)."""

    ESPERAR = "esperar", "Conservar la reserva en espera"
    SUSPENDER = "suspender", "Suspender la emisión con aviso en el tótem"
    REDIRIGIR = "redirigir", "Redirigir a otra ventanilla autorizada"


class Servicio(models.Model):
    nombre_publico = models.CharField(max_length=80)
    prefijo = models.CharField(
        max_length=3,
        unique=True,
        validators=[RegexValidator(PATRON_PREFIJO, "Use de una a tres letras mayúsculas (A-Z).")],
        help_text="Inicio del código público del turno, por ejemplo A en A012.",
    )
    cola = models.ForeignKey(Cola, on_delete=models.PROTECT, related_name="servicios")
    habilitado = models.BooleanField(
        default=True,
        help_text="Deshabilitado impide nuevas emisiones y conserva los turnos existentes.",
    )
    hora_apertura = models.TimeField()
    hora_cierre = models.TimeField()
    politica_destino = models.CharField(
        max_length=10,
        choices=PoliticaDestino.choices,
        default=PoliticaDestino.ESPERAR,
        help_text="Si la ventanilla fija del botón está cerrada o en pausa.",
    )
    ventanilla_redireccion = models.ForeignKey(
        "Ventanilla",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
        help_text="Solo para la política de redirección; debe atender este servicio.",
    )
    peso = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(10)],
        help_text="Veces que aparece en el ciclo de alternancia de su cola.",
    )

    class Meta:
        ordering = ["prefijo"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(peso__range=(1, 10)), name="servicio_peso_entre_1_y_10"
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        politica_destino=PoliticaDestino.REDIRIGIR,
                        ventanilla_redireccion__isnull=False,
                    )
                    | models.Q(
                        politica_destino__in=[PoliticaDestino.ESPERAR, PoliticaDestino.SUSPENDER],
                        ventanilla_redireccion__isnull=True,
                    )
                ),
                name="servicio_redireccion_solo_al_redirigir",
            ),
            models.CheckConstraint(
                condition=models.Q(prefijo__regex=PATRON_PREFIJO),
                name="servicio_prefijo_mayusculas",
            ),
            models.CheckConstraint(
                condition=models.Q(hora_apertura__lt=models.F("hora_cierre")),
                name="servicio_abre_antes_de_cerrar",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.prefijo} · {self.nombre_publico}"

    def clean(self) -> None:
        redireccion = self.ventanilla_redireccion
        if redireccion is not None and self.pk and not redireccion.atiende(self):
            raise ValidationError(
                {"ventanilla_redireccion": f"{redireccion} no está autorizada para este servicio."}
            )

    def admite_emision(self, hora: time) -> bool:
        return self.habilitado and self.hora_apertura <= hora < self.hora_cierre


class Ventanilla(models.Model):
    nombre = models.CharField(max_length=40, unique=True)
    rotulo_publico = models.CharField(max_length=40)
    servicios = models.ManyToManyField(Servicio, related_name="ventanillas", blank=True)
    pausada = models.BooleanField(
        default=False, editable=False, help_text="En pausa no recibe nuevas asignaciones."
    )
    libre_desde = models.DateTimeField(
        null=True, blank=True, editable=False, help_text="Desde cuándo espera un turno."
    )

    class Meta:
        ordering = ["nombre"]

    def __str__(self) -> str:
        return self.nombre

    def atiende(self, servicio: Servicio) -> bool:
        return self.servicios.filter(pk=servicio.pk).exists()

    def esta_atendiendo(self) -> bool:
        """Abierta por un operador y sin pausa."""
        return not self.pausada and self.autorizaciones.filter(en_uso=True).exists()
