# Contributing

Manim Stateflow is test-first. New features should include:

- a small unit test
- a runnable review scene when behavior is visual
- docs that explain when to use the feature

Before releasing, run:

```powershell
python -m pytest tests -q
python -m build
python -m twine check dist/*
```

Remove generated build artifacts after verification.
