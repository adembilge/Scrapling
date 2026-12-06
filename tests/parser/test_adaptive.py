from pathlib import Path
from typing import Dict

import pytest

from scrapling import Selector


class TestParserAdaptive:
    def test_element_relocation(self):
        """Test relocating element after structure change"""
        original_html = """
                <div class="container">
                    <section class="products">
                        <article class="product" id="p1">
                            <h3>Product 1</h3>
                            <p class="description">Description 1</p>
                        </article>
                        <article class="product" id="p2">
                            <h3>Product 2</h3>
                            <p class="description">Description 2</p>
                        </article>
                    </section>
                </div>
                """
        changed_html = """
                <div class="new-container">
                    <div class="product-wrapper">
                        <section class="products">
                            <article class="product new-class" data-id="p1">
                                <div class="product-info">
                                    <h3>Product 1</h3>
                                    <p class="new-description">Description 1</p>
                                </div>
                            </article>
                            <article class="product new-class" data-id="p2">
                                <div class="product-info">
                                    <h3>Product 2</h3>
                                    <p class="new-description">Description 2</p>
                                </div>
                            </article>
                        </section>
                    </div>
                </div>
                """

        old_page = Selector(original_html, url="example.com", adaptive=True)
        new_page = Selector(changed_html, url="example.com", adaptive=True)

        # 'p1' was used as ID and now it's not and all the path elements have changes
        # Also at the same time testing `adaptive` vs combined selectors
        _ = old_page.css("#p1, #p2", auto_save=True)[0]
        relocated = new_page.css("#p1", adaptive=True)

        assert relocated is not None
        assert relocated[0].attrib["data-id"] == "p1"
        assert relocated[0].has_class("new-class")
        assert relocated[0].css(".new-description")[0].text == "Description 1"

    def test_relocation_auto_save_no_match_above_threshold(self):
        """Adaptive relocation with `auto_save=True` must not crash when no element
        clears the `percentage` threshold (relocate() returns an empty list)."""
        original_html = """
                <div class="container">
                    <article class="product" id="target">
                        <h3>Widget</h3>
                        <p class="desc">A widget</p>
                    </article>
                </div>
                """
        # Unrelated structure so nothing can match a high threshold
        changed_html = "<html><body><span>totally unrelated content</span></body></html>"

        old_page = Selector(original_html, url="example.com", adaptive=True)
        new_page = Selector(changed_html, url="example.com", adaptive=True)

        old_page.css("#target", identifier="target", auto_save=True)

        # Before the fix this raised `IndexError: list index out of range` because the
        # guard checked `elements is not None` but relocate() returns [] (never None).
        result = new_page.css(
            "#target", identifier="target", adaptive=True, auto_save=True, percentage=95
        )
        assert list(result) == []

    @pytest.mark.parametrize("options", [{}, {"auto_save": True}, {"adaptive": True}])
    def test_combined_selectors_return_a_union(self, options: Dict[str, bool], tmp_path: Path) -> None:
        """A comma-separated selector returns each element once, in document order, like a non-adaptive Selector"""
        html = """
                <div class="product">
                    <span class="price sale">$8.00</span>
                    <span class="price">$10.00</span>
                </div>
                <h2>Reviews</h2>
                <h1>Blue mug</h1>
                """
        storage_args = {"storage_file": str(tmp_path / "elements.db"), "url": "https://example.com"}
        page = Selector(html, adaptive=True, storage_args=storage_args)

        assert page.css(".price::text, .sale::text", **options).getall() == ["$8.00", "$10.00"]
        assert [element.tag for element in page.css("h1, h2, h1", **options)] == ["h2", "h1"]
        assert [element.tag for element in page.css("h1, .missing", **options)] == ["h1"]
        assert len(page.css(".missing, .gone", **options)) == 0

    def test_combined_selectors_union_with_relocated_elements(self, tmp_path: Path) -> None:
        """Relocated elements are merged with the direct matches of the other selectors in document order"""
        storage_args = {"storage_file": str(tmp_path / "elements.db"), "url": "https://example.com"}
        old_page = Selector(
            '<div><p id="first" class="intro">Hello there</p><span class="note">Note</span></div>',
            adaptive=True,
            storage_args=storage_args,
        )
        old_page.css("#first, .note", auto_save=True)

        new_page = Selector(
            '<div><p id="renamed" class="intro">Hello there</p><span class="note">Note</span></div>',
            adaptive=True,
            storage_args=storage_args,
        )
        elements = new_page.css(".note, #first", adaptive=True)

        assert [element.attrib.get("id", element.tag) for element in elements] == ["renamed", "span"]
