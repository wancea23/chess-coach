FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl tar \
    && mkdir -p /tmp/sf \
    && curl -fsSL https://github.com/official-stockfish/Stockfish/releases/download/sf_19/stockfish-linux-x86-64-universal.tar.gz \
       | tar -xz -C /tmp/sf \
    && SF_BIN="$(find /tmp/sf -type f -executable -name 'stockfish*' | head -n 1)" \
    && install -m 755 "$SF_BIN" /usr/local/bin/stockfish \
    && printf 'uci\nquit\n' | /usr/local/bin/stockfish | grep -q 'id name Stockfish 19' \
    && rm -rf /tmp/sf /var/lib/apt/lists/*

ENV PATH="/usr/games:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CHESS_COACH_CLOUD=1 \
    HOST=0.0.0.0 \
    PORT=7860 \
    STOCKFISH_PATH=/usr/local/bin/stockfish \
    STOCKFISH_THREADS=1 \
    STOCKFISH_HASH=32

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py coach.py engine.py facts.py sources.py whatif.py ./
COPY static ./static

RUN useradd -m -u 1000 user && mkdir -p /home/user/.local/share && chown -R user:user /app /home/user
USER user

EXPOSE 7860
CMD ["python", "app.py"]
