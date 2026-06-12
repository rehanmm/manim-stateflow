from pathlib import Path
import re

import manim_stateflow


def repo_root() -> Path:
    return Path(manim_stateflow.__file__).resolve().parents[2]


def test_reference_docs_cover_public_surface_without_promoting_wrappers():
    docs = repo_root() / "docs" / "reference.md"
    content = docs.read_text(encoding="utf-8")

    assert "Everyday API" in content
    assert "Lifecycle And Advanced Control" in content
    assert "Diagnostics" in content
    assert "Extension Internals" in content
    for name in [
        "self.state(...)",
        "lift(...)",
        "d.call(...)",
        "d.<ManimMobject>(...)",
        "state.animate_to(...)",
        "mobject.d.<method>(...)",
        "mobject.d.apply(...)",
        "mobject.d.on_frame(...)",
        "runtime_snapshot(...)",
    ]:
        assert name in content
    for name in ["d.Graph(...)", "d.Surface(...)", "d.Trace(...)", "d.DependencyGraph(...)"]:
        assert name not in content


def test_public_docs_teach_general_call_and_apply_not_convenience_wrappers():
    root = repo_root()
    docs = {
        path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
        for path in [root / "README.md", *sorted((root / "docs").rglob("*.md"))]
    }

    for path, content in docs.items():
        for name in ["d.Graph", "d.Surface", "d.Trace", "d.DependencyGraph"]:
            assert name not in content, f"{path} teaches {name}"

    guide = docs["docs/guide.md"]
    assert "d.call(...)" in guide
    assert ".d.apply(...)" in guide


def test_beginner_docs_keep_public_api_surface_simple():
    root = repo_root()
    beginner_docs = {
        "README.md": (root / "README.md").read_text(encoding="utf-8"),
        "docs/index.md": (root / "docs" / "index.md").read_text(encoding="utf-8"),
        "docs/quickstart.md": (root / "docs" / "quickstart.md").read_text(encoding="utf-8"),
        "docs/guide.md": (root / "docs" / "guide.md").read_text(encoding="utf-8"),
    }

    forbidden = [
        "DValue",
        "DNode",
        "DRender",
        "DMethodEffect",
        "DApplyEffect",
        "DFrameEffect",
        "register_mutator",
        "mobject.d.method",
        "state.anim(",
        "state.animate.to(",
        "targets=",
    ]
    for path, content in beginner_docs.items():
        for phrase in forbidden:
            assert phrase not in content, f"{path} promotes {phrase!r}"
        assert re.search(r"(?<!\.)\bd\.apply\(", content) is None, f"{path} promotes namespace d.apply(...)"

    assert "state -> lift -> d.<ManimMobject> / d.call -> mobject.d.<method>" in beginner_docs["README.md"]
    assert "`jump(...)` for discrete state changes" in beginner_docs["README.md"]
    assert "state -> lift -> d.Object / d.call -> mobject.d.<method>" in beginner_docs["docs/guide.md"]


def test_docs_have_expected_entry_points_and_assets():
    root = repo_root()
    readme = (root / "README.md").read_text(encoding="utf-8")
    manifest = (root / "MANIFEST.in").read_text(encoding="utf-8")
    index = (root / "docs" / "index.md").read_text(encoding="utf-8")

    assert "docs/guide.md" in readme
    assert "examples/01_quickstart.py" in readme
    assert "docs/reference.md" in readme
    assert 'pip install "manim-stateflow[manim] @ git+https://github.com/rehanmm/manim-stateflow.git"' in readme
    assert "[README](../README.md)" in index
    assert "[Guide](guide.md)" in index
    assert "[example catalog](../README.md#all-examples)" in index
    assert "[Troubleshooting](troubleshooting.md)" in index

    raw_gif_base = "https://raw.githubusercontent.com/rehanmm/manim-stateflow/main/docs/assets/gifs"
    for gif in [
        "quickstart.gif",
        "tiny-moving-dot.gif",
        "tiny-sine-point.gif",
        "tiny-mixed-state.gif",
        "core-pattern.gif",
        "frame-simulation-pattern.gif",
        "smooth-interpolation.gif",
        "jump-is-necessary.gif",
        "multiple-state-values-and-types.gif",
        "matrix-state.gif",
        "object-wiring.gif",
        "d-call-custom-builder.gif",
        "custom-python-object-state.gif",
        "call-vs-apply.gif",
        "reactive-surface-3d.gif",
    ]:
        assert f"docs/assets/gifs/{gif}" in readme
        assert f"{raw_gif_base}/{gif}" in readme
        assert (root / "docs" / "assets" / "gifs" / gif).exists()

    assert "recursive-include docs/assets/gifs *.gif" in manifest
    assert "recursive-include docs/assets/gif_sources *.py" in manifest


def test_readme_example_catalog_matches_example_files():
    root = repo_root()
    readme = (root / "README.md").read_text(encoding="utf-8")

    examples = [
        "examples/01_quickstart.py",
        "examples/beginner/01_core_pattern.py",
        "examples/beginner/02_frame_simulation_pattern.py",
        "examples/beginner/03_smooth_interpolation.py",
        "examples/beginner/04_jump_is_necessary.py",
        "examples/beginner/05_multiple_state_values_and_types.py",
        "examples/intermediate/06_matrix_state.py",
        "examples/intermediate/07_object_wiring.py",
        "examples/intermediate/08_d_call_custom_builder.py",
        "examples/intermediate/09_custom_python_object_state.py",
        "examples/intermediate/10_call_vs_apply.py",
        "examples/advanced/11_reactive_surface_3d.py",
    ]

    assert "## All Examples" in readme
    for relpath in examples:
        assert relpath in readme
        content = (root / relpath).read_text(encoding="utf-8")
        assert "Run with:" in content


def test_guide_and_troubleshooting_cover_core_caveats():
    root = repo_root()
    guide = (root / "docs" / "guide.md").read_text(encoding="utf-8")
    troubleshooting = (root / "docs" / "troubleshooting.md").read_text(encoding="utf-8")

    for phrase in [
        "State Independence",
        "self.state(1, 2)",
        "self.state(x=1, y=2)",
        ".d.apply(...)",
        ".d.on_frame(...)",
        "Normal Manim",
        "Manim Stateflow",
    ]:
        assert phrase in guide

    for phrase in [
        "Reactive math must be inside `lift(...)`",
        "# Wrong: this tries to compute immediately.",
        "# Right: this records that y depends on x.",
        "Object-To-Object Wiring",
        "runtime_snapshot(...)",
        "snapshot_stats()",
    ]:
        assert phrase in troubleshooting


def test_public_docs_do_not_reference_missing_example_files():
    root = repo_root()
    markdown_files = [root / "README.md", *sorted((root / "docs").rglob("*.md"))]

    for path in markdown_files:
        content = path.read_text(encoding="utf-8")
        for match in re.findall(r"(?<![A-Za-z0-9_-])(examples/[A-Za-z0-9_./-]+\.py)", content):
            assert (root / match).exists(), f"{path.relative_to(root)} references missing {match}"
        for match in re.findall(r"\]\((examples/[A-Za-z0-9_./-]+\.md)\)", content):
            target = path.parent / match
            assert target.exists(), f"{path.relative_to(root)} references missing {target.relative_to(root)}"
