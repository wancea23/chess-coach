# Chess Coach — Game Review & AI Antrenor în Română

**Live Demo:** [https://chess-coach-y1di.onrender.com](https://chess-coach-y1di.onrender.com) *(Render Free Docker — intră în sleep după 15 min de inactivitate și se trezește singur în ~30–50s)*

Aplicație web FastAPI + Stockfish + Chessground în stil **Chess.com Game Review**, cu explicații în română și simulări live prin Stockfish.

## Funcții principale
- **Import Chess.com, Lichess sau PGN brut** (cu detecție automată a părții jucate și steaguri ale țărilor)
- **Game Review complet Stockfish**: clasificări pe mutări (`Brilliant`, `Great`, `Best`, `Blunder` etc.), grafic de evaluare, **Mutarea bună** pas cu pas
- **Joacă de aici (`vs Bot`)**: antrenament contra Stockfish cu evaluare instant a fiecărei mutări și săgeți de comparație
- **Explorează liber (`What-If Sandbox`)**: mută piese pentru ambele culori, vezi `⑂ Univers paralel`, Top-2 continuări Stockfish și `★ Răspuns bun` (`Enter`)
- **Chat Antrenor AI cu unelte Stockfish live**: `simulate_line`, `compare_moves` și `inspect_position` (compară inclusiv alternative la ultima mutare jucată)

## Deploy gratuit online (Render Free Docker — $0, fără card)
1. Pe [render.com](https://render.com), alege **New → Web Service**, conectează repository-ul și selectează runtime **Docker** (plan **Free**).
2. Setează variabilele de mediu:
   - `CHESS_COACH_CLOUD=1`
   - `STOCKFISH_THREADS=1`
   - `STOCKFISH_HASH=32`
   - `GEMINI_API_KEY` *(opțional, cheie gratuită de pe [aistudio.google.com](https://aistudio.google.com); suportă și mai multe chei separate prin virgulă cu rotație automată)*.
3. Fără cheie pe server, utilizatorii își pot introduce propria cheie în butonul **Setări** din aplicație — iar analiza Stockfish, sandbox-ul și jocul contra botului funcționează complet și fără nicio cheie AI.

## Rulare locală (Windows / Linux / Docker)
```bash
pip install -r requirements.txt
# Setează STOCKFISH_PATH dacă stockfish nu e în PATH sau %LOCALAPPDATA%\stockfish
python app.py --open
```

Sau cu Docker:
```bash
docker build -t chess-coach .
docker run -p 7860:7860 -e GEMINI_API_KEY=... chess-coach
```
