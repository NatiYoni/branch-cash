#!/bin/bash
# Creates the site on the first start. Later starts apply new migrations.
set -euo pipefail

site=$1

wait-for-it -t 120 db:3306
wait-for-it -t 60 redis:6379

ls -1 apps > sites/apps.txt
bench set-config -g db_host db
bench set-config -gp db_port 3306
for name in cache queue socketio; do
	bench set-config -g "redis_$name" redis://redis:6379
done
bench set-config -gp socketio_port 9000
bench set-config -g webserver_host web
bench set-config -gp webserver_port 8000

if [[ -d "sites/$site" ]]; then
	bench --site "$site" migrate
else
	bench new-site "$site" \
		--mariadb-user-host-login-scope=% \
		--db-root-username=root --db-root-password="$DB_ROOT_PASSWORD" \
		--admin-password="$ADMIN_PASSWORD" \
		--install-app erpnext --install-app branch_cash --set-default
	if [[ -n "${DEMO_PASSWORD:-}" ]]; then
		bench --site "$site" execute branch_cash.demo.create --kwargs "{\"password\": \"$DEMO_PASSWORD\"}"
	fi
fi
