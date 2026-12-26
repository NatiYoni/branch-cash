#!/bin/bash
# Installs the app on a new site, runs every test, and checks coverage.
set -euo pipefail

setup=$(dirname "$0")/setup-site.sh
DEMO_PASSWORD="" bash "$setup" test.localhost | tr '\r' '\n' | grep -v "Updating DocTypes"
bench --site test.localhost set-config allow_tests true

cd sites
../env/bin/python -m coverage run --source=../apps/branch_cash/branch_cash --omit='*/tests/*,*/demo.py' \
	-m frappe.utils.bench_helper frappe --site test.localhost run-tests --app branch_cash
../env/bin/python -m coverage report --show-missing --fail-under=80
