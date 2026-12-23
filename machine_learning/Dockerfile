FROM python:3.12-slim
WORKDIR /app
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_CACHE_DIR=/tmp/numba
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt backend/
COPY machine_learning/requirements.txt machine_learning/
RUN pip install --no-cache-dir -r backend/requirements.txt -r machine_learning/requirements.txt
COPY backend/ ./backend/
COPY machine_learning/ ./machine_learning/
USER 10001
ENTRYPOINT ["python","-m","machine_learning.train"]
