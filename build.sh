#!/usr/bin/env bash
# Render build step: install deps, collect static assets, apply migrations.
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate
python manage.py createcachetable
python manage.py warm_set_cache
