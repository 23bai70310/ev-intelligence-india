FROM python:3.12-slim
WORKDIR /app
COPY v2/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY ev_registrations_clean.csv ev_charging_stations_clean.csv /app/
COPY v2 /app/v2
RUN useradd -m appuser && mkdir -p /app/v2/runtime && chown -R appuser /app/v2/runtime
USER appuser
EXPOSE 8000
CMD ["uvicorn", "v2.app:app", "--host", "0.0.0.0", "--port", "8000"]
