from pathlib import Path

from jinja2 import Environment, FileSystemLoader


_TEMPLATES_ROOT = Path(__file__).resolve().parents[1] / "templates"


def _filters_module():
    env = Environment(loader=FileSystemLoader(str(_TEMPLATES_ROOT)))
    return env.get_template("_filters.html").module


def _shared_module():
    env = Environment(loader=FileSystemLoader(str(_TEMPLATES_ROOT)))
    return env.get_template("_shared.html").module


def test_select_input_multi_select_renders_without_list_suffix():
    module = _filters_module()
    rendered = module.select_input(
        "category",
        "Category",
        [("a", "First"), ("b", "Second")],
        selected=["a"],
        multiple=True,
    )
    html = str(rendered)
    assert 'name="category"' in html
    assert 'multiple size="4"' in html
    assert '<option value="a" selected' in html


def test_select_input_can_emit_list_suffix_when_requested():
    module = _filters_module()
    rendered = module.select_input(
        "category",
        "Category",
        [("a", "First")],
        multiple=True,
        list_suffix=True,
    )
    html = str(rendered)
    assert 'name="category[]"' in html


def test_select_input_size_attribute_applies_to_singleton():
    module = _filters_module()
    rendered = module.select_input("category", "Category", [("x", "X")], size=6)
    html = str(rendered)
    assert 'size="6"' in html
    assert "multiple" not in html


def test_select_input_list_suffix_can_be_disabled():
    module = _filters_module()
    rendered = module.select_input(
        "chart",
        "Charts",
        [("c", "Chart")],
        multiple=True,
        list_suffix=False,
    )
    html = str(rendered)
    assert 'name="chart"' in html
    assert "chart[]" not in html


def test_sortable_header_exposes_data_hint():
    module = _shared_module()
    rendered = module.sortable_header(
        "Amount", sort_type="numeric", hint="Transaction amount", align="align-right"
    )
    html = str(rendered)
    assert 'data-hint="Transaction amount"' in html
    assert 'title="Transaction amount"' in html
    assert 'class="align-right"' in html
