# ERPNext with this app installed. Change ERPNEXT_VERSION here and in compose.yml.
ARG ERPNEXT_VERSION=v16.64.1

FROM frappe/erpnext:${ERPNEXT_VERSION} AS app
COPY --chown=frappe:frappe . apps/branch_cash
RUN uv pip install --python env/bin/python --no-cache -e apps/branch_cash

FROM app AS test
# The packages Frappe's own test classes import. Versions follow frappe's pyproject.toml.
RUN uv pip install --python env/bin/python --no-cache \
	"coverage~=7.10.0" "Faker~=18.10.1" "freezegun~=1.5.5" "hypothesis~=6.77.0" \
	"responses==0.23.1" "unittest-xml-reporting~=3.2.0"
