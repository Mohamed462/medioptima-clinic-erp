# Known Issues & Risk Register

## Risk Register
1. **Model Deserialization Fragility across Python/Sklearn Versions**: Pickled models from untracked environments can crash when loaded in newer Python/sklearn versions.
   - *Mitigation*: Train and serialize with locked version in our verified environment; store metadata in clean JSON.
2. **SQLite Concurrent Writes in Streamlit**: Streamlit uses multi-threaded Python execution.
   - *Mitigation*: Enable SQLite WAL mode (`PRAGMA journal_mode = WAL;`) and thread-safe connection handling per query.
3. **Double-Booking Edge Cases**: Simultaneous booking requests could race.
   - *Mitigation*: Atomic transaction with conflict check within the SQLite write transaction.
