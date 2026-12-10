import logging

import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from components.auth import require_user
from components.password_reset import render_admin_reset_links
from components.work_area_map import request_work_area_map
from database.connection import session_scope
from services.admin_service import (
	USER_ROLES,
	AdminError,
	list_accounts,
	update_account_access,
)
from services.auth_service import AuthorizationError
from services.location_service import (
	LocationError,
	create_work_area,
	geocode_address,
	list_work_areas,
	update_work_area,
)

logger = logging.getLogger(__name__)
admin_id, _ = require_user("admin")

st.title("Administração")
st.caption("Gerencie os acessos das contas da empresa.")

try:
	with session_scope() as session:
		accounts = list_accounts(session, admin_id)
except (AuthorizationError, SQLAlchemyError, RuntimeError):
	logger.exception("Falha ao carregar contas para administração.")
	st.error("Não foi possível carregar as contas.")
	st.stop()

st.dataframe(
	[
		{
			"Nome": account.nome,
			"E-mail": account.email,
			"Perfil": account.perfil,
			"Ativa": "Sim" if account.ativo else "Não",
		}
		for account in accounts
	],
	hide_index=True,
	width="stretch",
)

st.subheader("Acessos")
account_labels = {
	f"{account.nome} · {account.email}": account.id for account in accounts
}
selected_label = st.selectbox("Conta", list(account_labels))
selected_id = account_labels[selected_label]
selected_account = next(account for account in accounts if account.id == selected_id)

with st.form("account_access_form"):
	profile = st.selectbox(
		"Perfil",
		USER_ROLES,
		index=USER_ROLES.index(selected_account.perfil),
	)
	active = st.checkbox("Conta ativa", value=selected_account.ativo)
	submitted = st.form_submit_button("Salvar acesso", type="primary")

if submitted:
	try:
		with session_scope() as session:
			update_account_access(
				session, admin_id, selected_id, profile, active
			)
		st.success("Acesso atualizado.")
		st.rerun()
	except AdminError as exc:
		st.warning(str(exc))
	except (AuthorizationError, SQLAlchemyError, RuntimeError):
		logger.exception("Falha ao atualizar acesso da conta.")
		st.error("Não foi possível atualizar o acesso.")

	st.divider()
	render_admin_reset_links(admin_id)

st.divider()
st.subheader("Áreas de trabalho")
st.caption(
	"Os funcionários só poderão registrar ponto dentro de uma área ativa."
)

try:
	with session_scope() as session:
		work_areas = list_work_areas(session, admin_id)
except (AuthorizationError, SQLAlchemyError, RuntimeError):
	logger.exception("Falha ao carregar áreas de trabalho.")
	st.error("Não foi possível carregar as áreas.")
	st.stop()

with st.form("create_work_area_address_form"):
	create_address = st.text_input(
		"Buscar endereço da área",
		placeholder="Ex.: Avenida Paulista, 1000, São Paulo",
	)
	search_create_address = st.form_submit_button(
		"Buscar no mapa",
		type="secondary",
	)

if search_create_address:
	try:
		st.session_state["create_work_area_search_results"] = geocode_address(
			create_address
		)
		st.rerun()
	except LocationError as exc:
		st.warning(str(exc))

create_latitude = -23.5505
create_longitude = -46.6333
create_results = st.session_state.get("create_work_area_search_results", [])
if create_results:
	create_labels = {
		str(result["display_name"]): result for result in create_results
	}
	create_selected_label = st.selectbox(
		"Resultado do endereço",
		list(create_labels),
		key="create_work_area_address_result",
	)
	create_selected = create_labels[create_selected_label]
	create_latitude = float(create_selected["latitude"])
	create_longitude = float(create_selected["longitude"])

create_map_selection = request_work_area_map(
	key="create_work_area_map",
	latitude=create_latitude,
	longitude=create_longitude,
	radius=300,
)

with st.expander("Informar posição manualmente (se o mapa não carregar)"):
	create_manual_latitude = st.number_input(
		"Latitude",
		min_value=-90.0,
		max_value=90.0,
		value=create_latitude,
		format="%.6f",
		key=f"create_manual_latitude_{create_latitude:.6f}_{create_longitude:.6f}",
	)
	create_manual_longitude = st.number_input(
		"Longitude",
		min_value=-180.0,
		max_value=180.0,
		value=create_longitude,
		format="%.6f",
		key=f"create_manual_longitude_{create_latitude:.6f}_{create_longitude:.6f}",
	)

create_final_selection = create_map_selection or {
	"latitude": create_latitude,
	"longitude": create_longitude,
	"radius": 300,
}
if (
	abs(create_manual_latitude - create_latitude) > 0.000001
	or abs(create_manual_longitude - create_longitude) > 0.000001
):
	create_final_selection = {
		"latitude": create_manual_latitude,
		"longitude": create_manual_longitude,
		"radius": 300,
	}

with st.form("create_work_area_form"):
	name = st.text_input("Nome da área")
	radius = st.number_input(
		"Raio autorizado (metros)",
		min_value=1,
		max_value=10000,
		value=300,
		step=50,
	)
	active = st.checkbox("Área ativa", value=True)
	create_area = st.form_submit_button(
		"Cadastrar área",
		type="primary",
	)

if create_area:
	if not name.strip():
		st.warning("Informe o nome da área.")
	else:
		try:
			with session_scope() as session:
				create_work_area(
					session,
					admin_id,
					name,
					float(create_final_selection["latitude"]),
					float(create_final_selection["longitude"]),
					int(radius),
					active,
				)
			st.success("Área de trabalho cadastrada.")
			st.rerun()
		except LocationError as exc:
			st.warning(str(exc))
		except (AuthorizationError, SQLAlchemyError, RuntimeError):
			logger.exception("Falha ao cadastrar área de trabalho.")
			st.error("Não foi possível cadastrar a área.")

if work_areas:
	st.dataframe(
		[
			{
				"Nome": area.nome,
				"Latitude": float(area.latitude),
				"Longitude": float(area.longitude),
				"Raio (m)": area.raio_metros,
				"Ativa": "Sim" if area.ativo else "Não",
			}
			for area in work_areas
		],
		hide_index=True,
		width="stretch",
	)

	area_labels = {area.nome: area.id for area in work_areas}
	selected_label = st.selectbox("Área para editar", list(area_labels))
	selected_area = next(
		area for area in work_areas if area.id == area_labels[selected_label]
	)

	edit_search_key = f"edit_work_area_search_results_{selected_area.id}"
	with st.form(f"edit_work_area_address_form_{selected_area.id}"):
		edit_address = st.text_input(
			"Buscar endereço da área",
			placeholder="Ex.: Avenida Paulista, 1000, São Paulo",
			key=f"edit_work_area_address_{selected_area.id}",
		)
		search_edit_address = st.form_submit_button(
			"Buscar no mapa",
			type="secondary",
		)
	if search_edit_address:
		try:
			st.session_state[edit_search_key] = geocode_address(edit_address)
			st.rerun()
		except LocationError as exc:
			st.warning(str(exc))

	edit_latitude = float(selected_area.latitude)
	edit_longitude = float(selected_area.longitude)
	edit_results = st.session_state.get(edit_search_key, [])
	if edit_results:
		edit_labels = {
			str(result["display_name"]): result for result in edit_results
		}
		edit_selected_label = st.selectbox(
			"Resultado do endereço",
			list(edit_labels),
			key=f"edit_work_area_address_result_{selected_area.id}",
		)
		edit_selected = edit_labels[edit_selected_label]
		edit_latitude = float(edit_selected["latitude"])
		edit_longitude = float(edit_selected["longitude"])

	edit_map_selection = request_work_area_map(
		key=f"edit_work_area_map_{selected_area.id}",
		latitude=edit_latitude,
		longitude=edit_longitude,
		radius=int(selected_area.raio_metros),
	)

	with st.expander("Informar posição manualmente (se o mapa não carregar)"):
		edit_manual_latitude = st.number_input(
			"Latitude",
			min_value=-90.0,
			max_value=90.0,
			value=edit_latitude,
			format="%.6f",
			key=f"edit_manual_latitude_{selected_area.id}_{edit_latitude:.6f}_{edit_longitude:.6f}",
		)
		edit_manual_longitude = st.number_input(
			"Longitude",
			min_value=-180.0,
			max_value=180.0,
			value=edit_longitude,
			format="%.6f",
			key=f"edit_manual_longitude_{selected_area.id}_{edit_latitude:.6f}_{edit_longitude:.6f}",
		)

	edit_final_selection = edit_map_selection or {
		"latitude": edit_latitude,
		"longitude": edit_longitude,
		"radius": int(selected_area.raio_metros),
	}
	if (
		abs(edit_manual_latitude - edit_latitude) > 0.000001
		or abs(edit_manual_longitude - edit_longitude) > 0.000001
	):
		edit_final_selection = {
			"latitude": edit_manual_latitude,
			"longitude": edit_manual_longitude,
			"radius": int(selected_area.raio_metros),
		}

	with st.form("edit_work_area_form"):
		edit_name = st.text_input("Nome", value=selected_area.nome)
		edit_radius = st.number_input(
			"Raio autorizado (metros)",
			min_value=1,
			max_value=10000,
			value=int(selected_area.raio_metros),
			step=50,
			key="edit_work_area_radius",
		)
		edit_active = st.checkbox(
			"Área ativa",
			value=selected_area.ativo,
			key="edit_work_area_active",
		)
		update_area = st.form_submit_button(
			"Salvar área",
			type="primary",
		)

	if update_area:
		if not edit_name.strip():
			st.warning("Informe o nome da área.")
		else:
			try:
				with session_scope() as session:
					update_work_area(
						session,
						admin_id,
						selected_area.id,
						edit_name,
						float(edit_final_selection["latitude"]),
						float(edit_final_selection["longitude"]),
						int(edit_radius),
						edit_active,
					)
				st.success("Área atualizada.")
				st.rerun()
			except LocationError as exc:
				st.warning(str(exc))
			except (AuthorizationError, SQLAlchemyError, RuntimeError):
				logger.exception("Falha ao atualizar área de trabalho.")
				st.error("Não foi possível atualizar a área.")