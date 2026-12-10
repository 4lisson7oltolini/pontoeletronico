"""Browser geolocation collection for time-punch authorization."""

import streamlit as st


GEOLOCATION_COMPONENT = st.components.v2.component(
    "ponto_facil_geolocation",
    html="""
<div id="status" style="font-size:14px;color:#475569;">
    Solicitando localização...
</div>
""",
    js="""
export default function(component) {
    const { data, setStateValue } = component;
    if (!data) return;

    const status = document.querySelector("#status");
    if (!navigator.geolocation) {
        if (status) status.textContent = "Localização não suportada neste navegador.";
        setStateValue("location", {
            error: "Este navegador não oferece localização.",
        });
        return;
    }

    navigator.geolocation.getCurrentPosition(
        (position) => {
            if (status) status.textContent = "Localização obtida. Pronta para validar.";
            setStateValue("location", {
                latitude: position.coords.latitude,
                longitude: position.coords.longitude,
                accuracy: position.coords.accuracy,
                collected_at: position.timestamp / 1000,
            });
        },
        (error) => {
            const message = error.code === 1
                ? "Permissão de localização recusada."
                : "Não foi possível obter sua localização.";
            if (status) status.textContent = message;
            setStateValue("location", { error: message });
        },
        {
            enableHighAccuracy: true,
            timeout: 15000,
            maximumAge: 0,
        }
    );
}
""",
)


def request_geolocation(key: str) -> dict | None:
    result = GEOLOCATION_COMPONENT(
        data={"requested": True},
        key=key,
        default={"location": None},
        on_location_change=lambda: None,
    )
    location = getattr(result, "location", None)
    return location if isinstance(location, dict) else None
