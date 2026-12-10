"""Work-area geofence validation and administration."""

import math
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import AreaTrabalho, EvidenciaLocalizacao
from services.audit_service import record_audit_event
from services.auth_service import AuthorizationError, assert_user_role, get_active_user
from utils.datetime_utils import app_timezone, now_local

EARTH_RADIUS_METERS = 6_371_000
MAX_LOCATION_ACCURACY_METERS = 100
MAX_LOCATION_AGE_SECONDS = 120


class LocationError(ValueError):
    pass


def geocode_address(address: str) -> list[dict[str, str | float]]:
    query = address.strip()
    if not query:
        raise LocationError("Informe o endereço da área.")
    if len(query) > 300:
        raise LocationError("O endereço informado é muito longo.")

    parameters = urlencode(
        {
            "q": query,
            "format": "json",
            "limit": "5",
            "addressdetails": "1",
            "accept-language": "pt-BR",
        }
    )
    request = Request(
        f"https://nominatim.openstreetmap.org/search?{parameters}",
        headers={
            "User-Agent": "PontoFacil/1.0",
            "Accept": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise LocationError(
            "Não foi possível consultar o endereço. Tente novamente."
        ) from exc

    results: list[dict[str, str | float]] = []
    for item in payload if isinstance(payload, list) else []:
        try:
            latitude = float(item["lat"])
            longitude = float(item["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            continue
        results.append(
            {
                "display_name": str(item.get("display_name") or query),
                "latitude": latitude,
                "longitude": longitude,
            }
        )
    if not results:
        raise LocationError("Endereço não encontrado.")
    return results


def _require_admin(session: Session, actor_id: int) -> None:
    actor = get_active_user(session, actor_id)
    assert_user_role(actor, ("admin",))


def haversine_meters(
    latitude_a: float,
    longitude_a: float,
    latitude_b: float,
    longitude_b: float,
) -> float:
    lat_a = math.radians(latitude_a)
    lat_b = math.radians(latitude_b)
    delta_lat = math.radians(latitude_b - latitude_a)
    delta_lon = math.radians(longitude_b - longitude_a)
    value = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat_a) * math.cos(lat_b) * math.sin(delta_lon / 2) ** 2
    )
    return EARTH_RADIUS_METERS * 2 * math.atan2(math.sqrt(value), math.sqrt(1 - value))


def list_work_areas(session: Session, actor_id: int) -> list[AreaTrabalho]:
    _require_admin(session, actor_id)
    return list(session.scalars(select(AreaTrabalho).order_by(AreaTrabalho.nome, AreaTrabalho.id)))


def create_work_area(
    session: Session,
    actor_id: int,
    name: str,
    latitude: float,
    longitude: float,
    radius_meters: int,
    active: bool = True,
) -> AreaTrabalho:
    _require_admin(session, actor_id)
    area_name = name.strip()
    if not area_name or len(area_name) > 120:
        raise LocationError("Informe o nome da área (até 120 caracteres).")
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        raise LocationError("As coordenadas da área são inválidas.")
    if radius_meters < 1 or radius_meters > 10000:
        raise LocationError("O raio deve estar entre 1 e 10.000 metros.")

    area = AreaTrabalho(
        nome=area_name,
        latitude=Decimal(str(round(latitude, 6))),
        longitude=Decimal(str(round(longitude, 6))),
        raio_metros=radius_meters,
        ativo=active,
        criado_em=now_local(),
    )
    session.add(area)
    session.flush()
    record_audit_event(
        session,
        "work_area.created",
        actor_id=actor_id,
        entity="area_trabalho",
        entity_id=area.id,
        details={"name": area_name, "radius_meters": radius_meters, "active": active},
    )
    session.commit()
    session.refresh(area)
    return area


def update_work_area(
    session: Session,
    actor_id: int,
    area_id: int,
    name: str,
    latitude: float,
    longitude: float,
    radius_meters: int,
    active: bool,
) -> AreaTrabalho:
    _require_admin(session, actor_id)
    area_name = name.strip()
    if not area_name or len(area_name) > 120:
        raise LocationError("Informe o nome da área (até 120 caracteres).")
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        raise LocationError("As coordenadas da área são inválidas.")
    if radius_meters < 1 or radius_meters > 10000:
        raise LocationError("O raio deve estar entre 1 e 10.000 metros.")

    area = session.scalar(
        select(AreaTrabalho).where(AreaTrabalho.id == area_id).with_for_update()
    )
    if area is None:
        raise LocationError("Área de trabalho não encontrada.")
    area.nome = area_name
    area.latitude = Decimal(str(round(latitude, 6)))
    area.longitude = Decimal(str(round(longitude, 6)))
    area.raio_metros = radius_meters
    area.ativo = active
    record_audit_event(
        session,
        "work_area.updated",
        actor_id=actor_id,
        entity="area_trabalho",
        entity_id=area.id,
        details={"name": area_name, "radius_meters": radius_meters, "active": active},
    )
    session.commit()
    session.refresh(area)
    return area


def validate_punch_location(
    session: Session,
    user_id: int,
    location: dict[str, Any] | None,
) -> tuple[AreaTrabalho, Decimal, Decimal, Decimal]:
    if not isinstance(location, dict):
        raise LocationError("Ative a localização do navegador para registrar o ponto.")

    try:
        latitude = float(location["latitude"])
        longitude = float(location["longitude"])
        accuracy = float(location["accuracy"])
        collected_at = float(location["collected_at"])
    except (KeyError, TypeError, ValueError):
        raise LocationError("Não foi possível obter uma localização válida.")

    if not math.isfinite(latitude) or not -90 <= latitude <= 90:
        raise LocationError("Latitude inválida.")
    if not math.isfinite(longitude) or not -180 <= longitude <= 180:
        raise LocationError("Longitude inválida.")
    if not math.isfinite(accuracy) or accuracy < 0:
        raise LocationError("Precisão da localização inválida.")
    if accuracy > MAX_LOCATION_ACCURACY_METERS:
        raise LocationError(
            f"A localização está imprecisa. Precisão máxima aceita: "
            f"{MAX_LOCATION_ACCURACY_METERS:g} metros."
        )

    now = now_local()
    location_time = datetime.fromtimestamp(collected_at, tz=app_timezone())
    age = abs((now - location_time).total_seconds())
    if age > MAX_LOCATION_AGE_SECONDS:
        raise LocationError("A localização expirou. Atualize-a antes de bater o ponto.")

    areas = list(
        session.scalars(select(AreaTrabalho).where(AreaTrabalho.ativo.is_(True)))
    )
    if not areas:
        raise LocationError("Não há área de trabalho ativa configurada.")

    matches: list[tuple[float, AreaTrabalho]] = []
    for area in areas:
        distance = haversine_meters(
            latitude,
            longitude,
            float(area.latitude),
            float(area.longitude),
        )
        if distance <= area.raio_metros:
            matches.append((distance, area))

    if not matches:
        raise LocationError("Você está fora das áreas de trabalho autorizadas.")

    distance, area = min(matches, key=lambda item: item[0])
    return (
        area,
        Decimal(str(round(latitude, 6))),
        Decimal(str(round(longitude, 6))),
        Decimal(str(round(accuracy, 2))),
    )


def record_location_evidence(
    session: Session,
    punch_id: int,
    user_id: int,
    location: dict[str, Any],
    area: AreaTrabalho,
    latitude: Decimal,
    longitude: Decimal,
    accuracy: Decimal,
) -> EvidenciaLocalizacao:
    distance = haversine_meters(
        float(latitude),
        float(longitude),
        float(area.latitude),
        float(area.longitude),
    )
    collected_at = datetime.fromtimestamp(
        float(location["collected_at"]),
        tz=app_timezone(),
    )
    evidence = EvidenciaLocalizacao(
        registro_ponto_id=punch_id,
        usuario_id=user_id,
        area_id=area.id,
        latitude=latitude,
        longitude=longitude,
        precisao_metros=accuracy,
        distancia_metros=Decimal(str(round(distance, 2))),
        coletada_em=collected_at,
        validada_em=now_local(),
    )
    session.add(evidence)
    return evidence
