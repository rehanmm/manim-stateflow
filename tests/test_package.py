from pathlib import Path
import importlib.util

import pytest

import manim_stateflow


def repo_root() -> Path:
    return Path(manim_stateflow.__file__).resolve().parents[2]


def test_package_exports_version():
    assert manim_stateflow.__version__ == "0.1.0a1"


def test_package_includes_type_marker():
    marker = Path(manim_stateflow.__file__).with_name("py.typed")
    assert marker.exists()


def test_package_includes_d_stub_for_editor_hover_docs():
    stub = Path(manim_stateflow.__file__).with_name("d.pyi")
    assert stub.exists()
    content = stub.read_text(encoding="utf-8")
    for name in ["Dot", "Line", "Text", "Sphere", "Annulus"]:
        assert f"def {name}(" in content


def test_package_includes_adapter_stub_for_common_dot_methods():
    stub = Path(manim_stateflow.__file__).with_name("adapter.pyi")
    assert stub.exists()
    content = stub.read_text(encoding="utf-8")
    for name in ["move_to", "next_to", "set_opacity", "set_color", "scale", "shift"]:
        assert f"def {name}(" in content
    assert "def __getattr__(self, method_name: str) -> Callable[..., Mobject]" in content


def test_core_apis_have_editor_hover_docs():
    package_dir = Path(manim_stateflow.__file__).parent

    scene_stub = (package_dir / "scene.pyi").read_text(encoding="utf-8")
    core_stub = (package_dir / "core.pyi").read_text(encoding="utf-8")
    inspect_stub = (package_dir / "inspect.pyi").read_text(encoding="utf-8")

    assert "def state" in scene_stub
    assert "Create one reactive source value" in scene_stub
    assert "Create named reactive source values" in scene_stub
    assert "def lift" in core_stub
    assert "Create a derived reactive value" in core_stub
    assert "def runtime_snapshot" in inspect_stub


def test_runtime_core_apis_have_docstrings():
    assert "Create one or more reactive source values" in manim_stateflow.ReactiveScene.state.__doc__
    assert "Create a derived reactive value" in manim_stateflow.lift.__doc__


def test_adapter_apply_has_dependency_driven_docstring():
    from manim_stateflow.adapter import ReactiveMobjectAdapter

    doc = " ".join(ReactiveMobjectAdapter.apply.__doc__.split())
    assert "dependency-driven" in doc
    assert "different from a Manim updater" in doc


def test_adapter_on_frame_has_frame_driven_docstring():
    from manim_stateflow.adapter import ReactiveMobjectAdapter

    doc = " ".join(ReactiveMobjectAdapter.on_frame.__doc__.split())
    assert "every Manim frame" in doc
    assert "pause/resume and cleanup" in doc


def test_docs_examples_import_when_manim_is_available():
    pytest.importorskip("manim")
    root = repo_root()
    for relpath in [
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
    ]:
        path = root / relpath
        spec = importlib.util.spec_from_file_location(path.stem, path)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)


def test_d_stub_hover_docs_put_manim_docs_before_reactive_note():
    stub = Path(manim_stateflow.__file__).with_name("d.pyi")
    content = stub.read_text(encoding="utf-8")
    annulus_start = content.index("def Annulus(")
    reactive_note = content.index("Manim Stateflow:", annulus_start)
    manim_doc = content.index("Region between two concentric", annulus_start)

    assert manim_doc < reactive_note


def test_d_stub_hover_docs_explain_reactive_argument_rules():
    stub = Path(manim_stateflow.__file__).with_name("d.pyi")
    content = stub.read_text(encoding="utf-8")

    assert "An object is reactive only when at least one argument contains a reactive value." in content
    assert "A reactive value is a value returned by self.state(...) or lift(...)." in content
    assert "Normal values are passed to Manim unchanged and are never tracked." in content
    assert "runtime" in content
    assert "mode_override" in content


def test_d_stub_hover_signatures_include_manim_constructor_arguments():
    stub = Path(manim_stateflow.__file__).with_name("d.pyi")
    content = stub.read_text(encoding="utf-8")
    rectangle_start = content.index("def Rectangle(")
    rectangle_signature = content[rectangle_start:content.index("\n", rectangle_start)]

    expected_arguments = [
        "color: ParsableManimColor",
        "height: float = 2.0",
        "width: float = 4.0",
        "grid_xstep: float | None = None",
        "grid_ystep: float | None = None",
        "mark_paths_closed: bool = True",
        "close_new_points: bool = True",
    ]
    for argument in expected_arguments:
        assert argument in rectangle_signature
    assert "runtime: DRuntime | None" in rectangle_signature
    assert "mode_override: str | None" in rectangle_signature


def test_public_scene_api_is_exported():
    assert manim_stateflow.ReactiveScene is not None
    assert manim_stateflow.ReactiveThreeDScene is not None
    assert manim_stateflow.ReactiveMobjectAdapter is not None
    assert manim_stateflow.d is not None
    assert manim_stateflow.runtime_snapshot is not None
