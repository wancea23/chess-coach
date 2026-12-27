<div align="center">

# ♟️ Chess Coach

**Game Review în stil Chess.com + Antrenor AI în română cu unelte Stockfish live**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Render-81b64c?style=for-the-badge)](https://chess-coach-y1di.onrender.com)
[![Python](https://img.shields.io/badge/Python-3.12+-3776ab?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Stockfish](https://img.shields.io/badge/Engine-Stockfish-262421?style=for-the-badge)](https://stockfishchess.org/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ed?style=for-the-badge&logo=docker&logoColor=white)](Dockerfile)

[🚀 Deschide Live Demo](https://chess-coach-y1di.onrender.com) · [✨ Funcții](#functii-principale) · [⚡ Rulare locală](#rulare-locala) · [☁️ Deploy Render](#deploy-render)

<br>

<img src="docs/preview-review.png" alt="Chess Coach — Game Review cu Stockfish și explicații AI în română" width="100%">

<sub>Instanța gratuită pe Render intră în sleep după 15 minute de inactivitate și pornește automat în ~30–50s la prima accesare.</sub>

</div>

<br>

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/preview-explore.png" alt="Explorează What-If Sandbox și Univers paralel" width="100%">
      <br>
      <b>Explorează (What-If Sandbox) &amp; ⑂ Univers paralel</b>
      <br>
      <sub>Mută liber piese pentru ambele culori, joacă automat răspunsul optim și vezi Top-2 continuări Stockfish.</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/preview-chat.png" alt="Chat AI cu unelte Stockfish live" width="100%">
      <br>
      <b>Chat AI cu Stockfish live</b>
      <br>
      <sub>Verifică variante prin <code>simulate_line</code> și <code>compare_moves</code> și răspunde clar, fără notație algebrică criptică.</sub>
    </td>
  </tr>
</table>

<br>

<table>
  <tr>
    <td width="34%" align="center">
      <img src="docs/preview-mobile.png" alt="Chess Coach Mobile UI (390x844)" width="240">
    </td>
    <td width="66%" valign="middle">
      <h3>📱 Gândit și pentru telefon (Touch &amp; Mobile-First)</h3>
      <ul>
        <li><b>Navigare sticky la degetul mare</b> — bară superioară compactă pentru partide/setări și bară de navigare fixată jos (<code>≥ 44px</code> țintă tactilă).</li>
        <li><b>Drawer automat pentru partide</b> — pornește închis pe mobil, se închide la alegerea meciului sau la atingerea fundalului.</li>
        <li><b>Tablă blocată la scroll</b> — <code>touch-action: none</code> pe piesele Chessground ca mutările pe ecran tactil să nu tragă pagina.</li>
        <li><b>Zero zoom accidental pe iOS</b> — câmpurile de text au <code>16px</code> nativ și panourile încap fără overflow orizontal.</li>
      </ul>
    </td>
  </tr>
</table>

---

<a id="functii-principale"></a>
## ✨ Funcții principale

- **Import Chess.com, Lichess sau PGN brut** — detectează automat culoarea jucată, încarcă ratingurile și afișează steagurile SVG ale țărilor.
- **Game Review complet pe Stockfish** — clasificări pe mutări (`Genială`, `Mutare cheie`, `Cea mai bună`, `Imprecizie`, `Greșeală`, `Gafă`, `Ocazie ratată`), grafic de evaluare interactiv, scor de acuratețe și reluare **Mutarea bună** pas cu pas.
- **Joacă de aici (`vs Bot`)** — continuă orice poziție contra Stockfish (Skill 0–20) cu evaluare live pe fiecare mutare și săgeți de comparație între mutarea ta și cea optimă.
- **Explorează liber (`What-If Sandbox`)** — testează idei pentru ambele culori, păstrează istoricul ramurii în **⑂ Univers paralel**, primește Top-2 candidați live și joacă instant cel mai bun răspuns.
- **Antrenor AI în două straturi (anti-halucinații)** — `facts.py` extrage faptele tactice verificate (schimburi SEE, furculițe, legări, piese fără apărare), iar `whatif.py` oferă modelului unelte Stockfish live (`simulate_line`, `compare_moves`, `inspect_position`).

---

<a id="scurtaturi"></a>
## ⌨️ Scurtături tastatură

| Tastă | Acțiune |
| :--- | :--- |
| `Enter` | Arată **Mutarea bună** / continuă linia / joacă **★ Răspuns bun** în Explorează / indiciu în **vs Bot** |
| `←` / `→` | Navighează înapoi și înainte prin mutări sau variante |
| `F` | Întoarce tabla (`Flip board`) |
| `Esc` | Închide setările sau iese din modul curent înapoi la partidă |

---

<a id="arhitectura"></a>
## 🧱 Arhitectură pe scurt

| Componentă | Rol |
| :--- | :--- |
| `app.py` | API FastAPI, job queue de analiză și servire statică |
| `engine.py` | Wrapper Stockfish, detectare momente cheie și notare live în modurile *Joacă* / *Explorează* |
| `facts.py` | Analiză tactică deterministă (SEE, furculițe, legări, apărători eliminați) |
| `whatif.py` | Parser SAN / română naturală și toolbox Stockfish pentru chat (`simulate_line`, `compare_moves`, `inspect_position`) |
| `coach.py` | Client LLM multi-turn (Gemini API gratuit cu rotație de chei / proxy local) + validator anti-notație |
| `sources.py` | Import Chess.com, cache steaguri, export Lichess și parser PGN |
| `static/` | Interfață vanilla JS + `chessground`, `flags.js` și mascotă pixel-art `mascot.js` |

---

<a id="rulare-locala"></a>
## ⚡ Rulare locală & Docker

**Python:**
```bash
pip install -r requirements.txt
# Setează STOCKFISH_PATH dacă binarul stockfish nu este în PATH sau %LOCALAPPDATA%\stockfish
python app.py --open
```

**Docker:**
```bash
docker build -t chess-coach .
docker run -p 7860:7860 -e GEMINI_API_KEY="cheia_ta_ai_studio" chess-coach
```

---

<a id="deploy-render"></a>
## ☁️ Deploy gratuit pe Render ($0, fără card)

1. Pe [render.com](https://render.com), alege **New → Web Service**, conectează repository-ul și selectează runtime **Docker** (plan **Free**).
2. Configurează variabilele de mediu:

| Variabilă | Valoare recomandată | Notă |
| :--- | :--- | :--- |
| `CHESS_COACH_CLOUD` | `1` | Activează modul cloud cu pool-ul Gemini API |
| `STOCKFISH_THREADS` | `1` | Optim pentru containerul Free (0.1 vCPU / 512 MB RAM) |
| `STOCKFISH_HASH` | `32` | Menține memoria Stockfish în limite sigure |
| `GEMINI_API_KEY` | *(cheie AI Studio)* | Opțional; acceptă mai multe chei separate prin virgulă cu rotație automată |

Fără `GEMINI_API_KEY` pe server, fiecare utilizator își poate introduce propria cheie gratuită din [Google AI Studio](https://aistudio.google.com) în butonul **Setări**, iar analiza Stockfish, sandbox-ul și jocul contra botului funcționează complet și fără nicio cheie AI.
