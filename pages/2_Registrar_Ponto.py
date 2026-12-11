import logging

import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from components.auth import require_user
from components.geolocation import request_geolocation
from database.connection import session_scope
from services.ponto_service import (
    PUNCH_SEQUENCE,
    PontoError,
    latest_punch,
    register_punch,
)
from services.solicitacao_service import (
    SolicitacaoError,
    create_exclusion_request,
)

logger = logging.getLogger(__name__)
user_id, _ = require_user("funcionario")

st.title("Registrar ponto")
st.write("As marcações usam o horário do servidor no fuso configurado. Registros não são sobrescritos.")
st.caption("Ative a localização do dispositivo. O ponto somente será autorizado dentro de uma área configurada.")
location = request_geolocation("employee_punch_geolocation")
if isinstance(location, dict) and location.get("error"):
    st.error(location["error"])
elif location is not None:
    st.success("Localização coletada. Você já pode registrar o ponto.")

labels = {
    "entrada": "Entrada",
    "saida_intervalo": "Saída para intervalo",
    "retorno_intervalo": "Retorno do intervalo",
    "saida": "Saída final",
}
for punch_type in PUNCH_SEQUENCE:
    if st.button(
        labels[punch_type], key=f"punch_{punch_type}", type="primary", width="stretch"
    ):
        try:
            with session_scope() as session:
                punch = register_punch(
                    session,
                    user_id,
                    punch_type,
                    location=location,
                )
            st.success(f"{labels[punch_type]} registrada às {punch.data_hora:%H:%M:%S}.")
        except PontoError as exc:
            st.warning(str(exc))
        except (SQLAlchemyError, RuntimeError):
            logger.exception("Falha ao registrar marcação.")
            st.error("Não foi possível registrar o ponto. Tente novamente.")

st.divider()
st.subheader("Cancelamento")
with st.form("exclude_latest_punch"):
    exclusion_reason = st.text_area(
        "Justificativa",
        value="Ponto registrado por engano.",
        max_chars=1000,
        key="latest_punch_exclusion_reason",
    )
    exclude_latest = st.form_submit_button(
        "Excluir ultimo ponto registrado", type="secondary"
    )

if exclude_latest:
    try:
        with session_scope() as session:
            punch, effective_time = latest_punch(session, user_id)
            if punch is None:
                raise SolicitacaoError("Não há nenhum ponto registrado.")
            create_exclusion_request(
                session,
                user_id,
                punch.id,
                exclusion_reason,
            )
        st.success(
            "Pedido de exclusão enviado para análise do RH/admin."
        )
        st.rerun()
    except SolicitacaoError as exc:
        st.warning(str(exc))
    except (SQLAlchemyError, RuntimeError):
        logger.exception("Falha ao solicitar exclusão do último ponto.")
        st.error("Não foi possível solicitar a exclusão.")
