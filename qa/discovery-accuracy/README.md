# Discovery Accuracy & India Eligibility Audit (`qa/discovery-accuracy`)

Repeatable diagnostic harness and synthetic regression suite for TK-03 / TK-05 discovery accuracy.

## Commands
```powershell
# Run synthetic regression tests
cd qa/discovery-accuracy
pytest -q test_discovery_accuracy.py

# Run diagnostic summary on synthetic fixtures
python diagnose.py

# Run bounded live diagnostic against enabled verified ATS boards
python diagnose.py --live
```
