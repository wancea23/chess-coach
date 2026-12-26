FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends stockfish && rm -rf /var/lib/apt/lists/*

ENV PATH="/usr/games:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CHESS_COACH_CLOUD=1 \
    HOST=0.0.0.0 \
    PORT=7860 \
    STOCKFISH_THREADS=2 \
    STOCKFISH_HASH=64

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py coach.py engine.py facts.py sources.py whatif.py ./
COPY static ./static

RUN useradd -m -u 1000 user && mkdir -p /home/user/.local/share && chown -R user:user /app /home/user
USER user

EXPOSE 7860
CMD ["python", "app.py"]
