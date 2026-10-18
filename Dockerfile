# N-WFC floor-plan generator API.
#   docker build -t nwfc-floorplan .
#   docker run --rm -p 8000:8000 nwfc-floorplan
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 NWFC_API_WORKERS=4

WORKDIR /app
COPY requirements.txt requirements-api.txt ./
# matplotlib is needed for the optional PNG rendering; streamlit is not needed by the API,
# so install only the API's dependencies plus numpy/matplotlib.
RUN pip install --no-cache-dir numpy matplotlib fastapi uvicorn

COPY src ./src
COPY data/tileset_core.json data/grid_cache_prebuilt.json ./data/

# data/ must be writable: the grid cache (data/grid_cache.json) is created on first use
RUN useradd --create-home app && chown -R app /app
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health').status == 200 else 1)"

CMD ["uvicorn", "api:app", "--app-dir", "src", "--host", "0.0.0.0", "--port", "8000"]
