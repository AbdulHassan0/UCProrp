FROM python:3.12-slim
WORKDIR /app
COPY *.py *.html *.css *.js *.json *.md ./
RUN test -s phase2.js && test -s TEST-ev-config.json && python -m json.tool TEST-ev-config.json >/dev/null
COPY deployment/document_vault.py ./deployment/document_vault.py
RUN pip install --no-cache-dir 'psycopg[binary]>=3.2,<4' 'cryptography>=44,<49' && useradd --uid 10001 --create-home procoveryapp
USER procoveryapp
CMD ["python","private_server.py","--db","/state/operator.sqlite3"]
