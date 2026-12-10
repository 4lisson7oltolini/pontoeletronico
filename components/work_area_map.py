"""OpenStreetMap/Leaflet selector for configurable work areas."""

import streamlit as st


WORK_AREA_MAP_COMPONENT = st.components.v2.component(
    "ponto_facil_work_area_map",
    html="""
<div style="font-family:inherit;">
    <div style="display:flex;gap:8px;margin-bottom:8px;">
        <input id="address-search" type="search"
            placeholder="Buscar endereço"
            style="flex:1;padding:8px;border:1px solid #cbd5e1;border-radius:6px;">
        <button id="address-button" type="button"
            style="padding:8px 12px;border:0;border-radius:6px;background:#1e3a8a;color:white;">
            Buscar
        </button>
    </div>
    <div id="work-area-map" style="height:380px;width:100%;border-radius:8px;"></div>
    <div id="work-area-status" style="margin-top:8px;font-size:13px;color:#475569;">
        Clique no mapa ou arraste o marcador para escolher a posição.
    </div>
</div>
""",
    js="""
export default function(component) {
    const { data, setStateValue } = component;
    if (!data) return;

    const status = document.querySelector("#work-area-status");
    const searchInput = document.querySelector("#address-search");
    const searchButton = document.querySelector("#address-button");
    const mapElement = document.querySelector("#work-area-map");

    const loadCss = () => {
        if (document.querySelector('link[data-ponto-leaflet]')) return;
        const link = document.createElement("link");
        link.dataset.pontoLeaflet = "true";
        link.rel = "stylesheet";
        link.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
        link.integrity = "sha256-p4NxAoJBhIINfQ3sontEeH2A0pB7nQyKCPM+NQ8A6F0=";
        link.crossOrigin = "";
        document.head.appendChild(link);
    };

    const loadLeaflet = () => new Promise((resolve, reject) => {
        if (window.L) {
            resolve(window.L);
            return;
        }
        const existing = document.querySelector("script[data-ponto-leaflet]");
        if (existing) {
            existing.addEventListener("load", () => resolve(window.L), { once: true });
            existing.addEventListener("error", reject, { once: true });
            return;
        }
        const script = document.createElement("script");
        script.dataset.pontoLeaflet = "true";
        script.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
        script.integrity = "sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=";
        script.crossOrigin = "";
        script.onload = () => resolve(window.L);
        script.onerror = reject;
        document.head.appendChild(script);
    });

    loadCss();
    loadLeaflet().then((L) => {
        if (!mapElement || mapElement._leafletMap) return;

        let initialLat = Number(data.latitude);
        let initialLng = Number(data.longitude);
        if (!Number.isFinite(initialLat) || initialLat === 0) initialLat = -23.5505;
        if (!Number.isFinite(initialLng) || initialLng === 0) initialLng = -46.6333;
        const radius = Math.max(1, Math.min(10000, Number(data.radius) || 300));

        const map = L.map(mapElement).setView([initialLat, initialLng], 16);
        mapElement._leafletMap = map;
        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
            maxZoom: 19,
            attribution: "&copy; OpenStreetMap contributors",
        }).addTo(map);

        const marker = L.marker([initialLat, initialLng], { draggable: true }).addTo(map);
        const circle = L.circle([initialLat, initialLng], {
            radius,
            color: "#1e3a8a",
            fillColor: "#3b82f6",
            fillOpacity: 0.15,
        }).addTo(map);

        const publish = (lat, lng) => {
            marker.setLatLng([lat, lng]);
            circle.setLatLng([lat, lng]);
            if (status) {
                status.textContent =
                    `Posição selecionada: ${lat.toFixed(6)}, ${lng.toFixed(6)}`;
            }
            setStateValue("selection", {
                latitude: lat,
                longitude: lng,
                radius,
            });
        };

        publish(initialLat, initialLng);

        map.on("click", (event) => publish(event.latlng.lat, event.latlng.lng));
        marker.on("drag", (event) => {
            const position = event.target.getLatLng();
            circle.setLatLng(position);
            if (status) {
                status.textContent =
                    `Posição selecionada: ${position.lat.toFixed(6)}, ${position.lng.toFixed(6)}`;
            }
        });
        marker.on("dragend", (event) => {
            const position = event.target.getLatLng();
            publish(position.lat, position.lng);
        });

        const searchAddress = async () => {
            const query = searchInput ? searchInput.value.trim() : "";
            if (!query) {
                if (status) status.textContent = "Digite um endereço para buscar.";
                return;
            }
            if (status) status.textContent = "Buscando endereço...";
            try {
                const url = new URL("https://nominatim.openstreetmap.org/search");
                url.searchParams.set("format", "json");
                url.searchParams.set("limit", "5");
                url.searchParams.set("addressdetails", "1");
                url.searchParams.set("q", query);
                const response = await fetch(url, {
                    headers: { "Accept-Language": "pt-BR" },
                });
                if (!response.ok) throw new Error("Busca indisponível");
                const results = await response.json();
                if (!Array.isArray(results) || results.length === 0) {
                    if (status) status.textContent = "Endereço não encontrado.";
                    return;
                }
                const result = results[0];
                const lat = Number(result.lat);
                const lng = Number(result.lon);
                map.setView([lat, lng], 18);
                publish(lat, lng);
                if (status) {
                    status.textContent =
                        `Endereço encontrado: ${result.display_name}`;
                }
            } catch (error) {
                if (status) status.textContent =
                    "Não foi possível buscar o endereço. Use o mapa ou clique na posição.";
            }
        };

        if (searchButton) searchButton.onclick = searchAddress;
        if (searchInput) {
            searchInput.onkeydown = (event) => {
                if (event.key === "Enter") {
                    event.preventDefault();
                    searchAddress();
                }
            };
        }
    }).catch(() => {
        if (status) {
            status.textContent =
                "Não foi possível carregar o mapa. Verifique sua conexão.";
        }
    });
}
""",
)


def request_work_area_map(
    *,
    key: str,
    latitude: float = -23.5505,
    longitude: float = -46.6333,
    radius: int = 300,
) -> dict | None:
    result = WORK_AREA_MAP_COMPONENT(
        data={
            "latitude": latitude,
            "longitude": longitude,
            "radius": radius,
        },
        key=key,
        default={"selection": None},
        on_selection_change=lambda: None,
    )
    selection = getattr(result, "selection", None)
    return selection if isinstance(selection, dict) else None
