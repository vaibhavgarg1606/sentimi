# legacy/

Original code from the first version of SENTIMI, kept for reference. **Nothing here is wired into the app.**

- `model/` - DistilBERT emotion fine-tuning and inference scripts (`distilbert_fine_tune.py`, `run_distilbert_emotion.py`, `preprocessing_dataset.py`, `cuda.py`). Moved untouched. They load data from `dataset/empatheticdialogues/preprocessed/conversation.csv` relative to the repo root; the dataset now lives at `ml/dataset/`, so these scripts will not find it without adjusting the path.
- `frontend/gemini.jsx` - the old browser-side Gemini call. It read an API key in the browser, which is why it was removed; the key is now used only by the backend.
- `frontend/reportWebVitals.js` - Create React App leftover.
- `screenshots/` - screenshots of the first UI. They show pages (such as a dashboard) that do not exist in the current app.

The training pipeline will be rebuilt under `ml/` in a later step (see the Roadmap in the README).
