# TK-15 — Discovery Recall Audit (`qa/discovery-recall`)

## Commands
```powershell
cd qa/discovery-recall
# Offline synthetic regression tests
pytest -v test_discovery_recall.py

# Bounded live read-only recall audit over enabled verified boards
python audit_recall.py
```
