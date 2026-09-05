from html.parser import HTMLParser
from pathlib import Path
import unittest


class SourceLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.anchor = None
        self.in_pre = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'pre':
            self.in_pre = True
        if tag == 'a':
            if self.anchor is not None:
                raise AssertionError('Nested links')
            self.anchor = attrs
            if 'source-file' in attrs.get('class', '').split():
                if self.in_pre:
                    raise AssertionError('Rewrote a code example')
                self.links.append(attrs)

    def handle_endtag(self, tag):
        if tag == 'a':
            self.anchor = None
        if tag == 'pre':
            self.in_pre = False


class PresentationSourceLinksTests(unittest.TestCase):
    def test_comparison_contains_the_complete_actual_sources(self):
        class Code(HTMLParser):
            def __init__(self):
                super().__init__()
                self.files = {}
                self.active = None

            def handle_starttag(self, tag, attrs):
                if tag == 'code':
                    self.active = dict(attrs).get('data-compare-source')
                    if self.active:
                        self.files[self.active] = ''

            def handle_data(self, text):
                if self.active:
                    self.files[self.active] += text

            def handle_endtag(self, tag):
                if tag == 'code':
                    self.active = None

        root = Path(__file__).resolve().parents[2]
        parser = Code()
        parser.feed((root / 'wiki/presentations/frog-snake-execution-models.html').read_text(encoding='utf-8'))
        self.assertEqual(set(parser.files), {'src/sw/runtime/snake_compare_c.c', 'src/sw/assets/snake.bas'})
        for path, code in parser.files.items():
            self.assertEqual(code, (root / path).read_text(encoding='utf-8'), path)

    def test_source_links_resolve_and_preserve_the_lecture(self):
        root = Path(__file__).resolve().parents[2]
        prefix = 'https://github.com/amichai-bd/frog-bui/blob/main/'
        for deck in ('frog-snake-execution-models.html', 'frog-basic-computer.html'):
            parser = SourceLinks()
            parser.feed((root / 'wiki/presentations' / deck).read_text(encoding='utf-8'))
            self.assertGreater(len(parser.links), 10)
            for link in parser.links:
                self.assertTrue(link['href'].startswith(prefix))
                path = link['href'].removeprefix(prefix)
                self.assertTrue((root / path).is_file(), path)
                self.assertEqual(link['target'], '_blank')
                self.assertIn('noopener', link['rel'].split())
                self.assertEqual(link['title'], path + ' (opens in a new tab)')

    def test_game_rule_labels_link_to_the_actual_implementations(self):
        root = Path(__file__).resolve().parents[2]
        source = (root / 'wiki/presentations/frog-snake-execution-models.html').read_text(encoding='utf-8')
        slide = source.split('id="slide-2-title"')[1].split('id="slide-3-title"')[0]
        for path in ('src/sw/runtime/snake_compare_c.c', 'src/sw/assets/snake.bas'):
            self.assertIn(f'href="https://github.com/amichai-bd/frog-bui/blob/main/{path}"', slide)
            self.assertIn(f'>{Path(path).name}</a>', slide)


if __name__ == '__main__':
    unittest.main()
