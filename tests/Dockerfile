# Image de TEST uniquement : elle ne contient pas le kit, monte en lecture seule
# par compose.yaml. L'image distribuee aux alliances viendra plus tard.
FROM python:3.12.16-slim-trixie
COPY tests/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --disable-pip-version-check -r /tmp/requirements.txt
