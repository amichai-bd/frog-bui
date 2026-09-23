from html.parser import HTMLParser
from pathlib import Path
import hashlib
import html
import json
import re
import subprocess
import unittest
import xml.etree.ElementTree as ET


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


class OverviewEvidenceTests(unittest.TestCase):
    """The final overview is a source-backed talk, not an unbounded demo."""

    root = Path(__file__).resolve().parents[2]
    asset = root / 'wiki/presentations/assets/frog-overview-provenance.json'

    def test_source_statistics_snapshot(self):
        evidence = json.loads(self.asset.read_text(encoding='utf-8'))
        stats = evidence['source_statistics']
        paths = subprocess.check_output(
            ['git', 'ls-files', 'src/rtl', 'src/sw', 'src/dv'],
            cwd=self.root, text=True,
        ).splitlines()
        for label, group in stats['groups'].items():
            selected = [p for p in paths if p.startswith(group['root'])
                        and Path(p).suffix in group['extensions']
                        and p not in stats['excluded_files']]
            count = 0
            for path in selected:
                source = (self.root / path).read_text(encoding='utf-8')
                generated = False
                for line in source.splitlines():
                    if 'BEGIN GENERATED FROG MEMORY MAP' in line:
                        self.assertFalse(generated, path)
                        generated = True
                    elif 'END GENERATED FROG MEMORY MAP' in line:
                        self.assertTrue(generated, path)
                        generated = False
                    elif not generated and line.strip():
                        count += 1
                self.assertFalse(generated, path)
            self.assertEqual(len(selected), group['files'], label)
            self.assertEqual(count, group['nonblank_lines'],
                             f'{label}: refresh the overview snapshot explicitly when measured source changes')

    def test_every_slide_matches_the_english_manifest_and_bounded_timing(self):
        source = (self.root / 'wiki/presentations/frog-system-overview.html').read_text(encoding='utf-8')
        manifest = json.loads((self.asset.parent / 'frog-overview-slides.json').read_text(encoding='utf-8'))
        slides = re.findall(r'<section class="slide\b[^>]*data-slide.*?</section>', source, re.S)
        self.assertEqual(len(slides), 30)
        self.assertEqual(len(manifest['slides']), 30)
        self.assertNotRegex(source, r'[\u0590-\u05ff]')
        self.assertEqual(manifest['language'], 'en')
        seconds = [int(re.search(r'data-seconds="(\d+)"', s)[1]) for s in slides]
        self.assertEqual(sum(seconds), manifest['planned_seconds'])
        self.assertEqual(sum(seconds), 44 * 60 + 15)
        self.assertEqual(sum(seconds[2:5]), 120)
        ids = set(re.findall(r'\sid="([^"]+)"', source))
        for number, (slide, entry) in enumerate(zip(slides, manifest['slides']), 1):
            self.assertEqual(entry['number'], number)
            self.assertEqual(entry['seconds'], seconds[number - 1])
            self.assertIn(f'id="{entry["id"]}"', slide)
            self.assertIn(f'data-guide="{entry["guide"]}"', slide)
            self.assertEqual(html.unescape(re.search(r'<h[12][^>]*>(.*?)</h[12]>', slide, re.S)[1]), entry['title'])
            self.assertIn(f'href="#{entry["id"]}"', source)
            self.assertTrue(entry['source_slides'])
            for anchor in entry['popup_anchors']:
                self.assertIn(anchor, ids)
                self.assertIn(f'data-deep-dive="{anchor}"', slide)
            for anchor in entry['demo_anchors']:
                self.assertIn(anchor, ids)
            for path in entry['sources']:
                self.assertTrue((self.root / path).is_file(), path)
            self.assertIn('[Sources]', slide)
            guide = re.search(fr'<template id="{entry["guide"]}".*?</template>', source, re.S)[0]
            self.assertIn('lang="en"', guide)
            self.assertIn('dir="ltr"', guide)
            self.assertEqual(guide.count('role="tabpanel"'), 4)
            for label in ('Main explanation', 'Takeaway', 'Terms / visual', 'Sources',
                          'Non-spoken presenter cue', 'Limits / likely questions', 'Next', 'Planned time'):
                self.assertIn(label, guide)
            explanation = re.search(r'<p data-main-explanation[^>]*>(.*?)</p>', guide, re.S)[1]
            self.assertGreaterEqual(len(explanation.split()), 40)
            self.assertLessEqual(len(explanation.split()), 80)
            self.assertRegex(guide, r'https://github.com/amichai-bd/frog-bui/blob/[0-9a-f]{40}/')
        self.assertEqual(source.count('data-stepper='), 2)
        for snippet in re.findall(r'<pre[^>]*>\s*<code[^>]*>(.*?)</code>\s*</pre>', source, re.S):
            self.assertTrue(html.unescape(snippet).strip(), 'An empty code preview cannot teach a command')
        cli = re.search(r'<template id="deep-cli-commands".*?</template>', source, re.S)[0]
        self.assertEqual(cli.count('--dry-run '), 3)
        for path in re.findall(r'https://github.com/amichai-bd/frog-bui/blob/[0-9a-f]{40}/([^"<>]+)', source):
            self.assertTrue((self.root / path.partition('#')[0]).is_file(), path)

    def test_recordings_and_resource_claims_retain_provenance(self):
        evidence = json.loads(self.asset.read_text(encoding='utf-8'))
        for name, recorded in evidence['replays'].items():
            path = self.asset.parent / name
            # Git may check out SVG text with CRLF. Hash canonical LF bytes.
            canonical = path.read_bytes().replace(b'\r\n', b'\n')
            self.assertEqual(hashlib.sha256(canonical).hexdigest(), recorded['sha256_lf'])
            actual = json.loads(ET.parse(path).find('.//{*}metadata').text)
            for field in ('captured_utc', 'source_revision', 'commands', 'duration_ms'):
                self.assertEqual(recorded.get(field), actual.get(field), (name, field))
        clocks = evidence['clocks']
        self.assertEqual(clocks['cpu_hz'], clocks['board_reference_hz'] / clocks['soc_divisor'])
        self.assertAlmostEqual(clocks['refresh_hz'], clocks['pixel_hz'] /
                               (sum(clocks['horizontal']) * sum(clocks['vertical'])))
        fit = evidence['fpga_snapshot']
        self.assertNotEqual(fit['source_match_revision'], evidence['source_revision'])
        self.assertIn('not fully constrained', fit['limits'])
        self.assertEqual(len(fit['fit_report_sha256']), 64)
        self.assertEqual(len(fit['source_inputs']), 49)
        self.assertGreater(fit['resources']['allocated_block_bits'][0],
                           fit['resources']['logical_memory_bits'][0])

    def test_source_previews_are_exact_current_excerpts(self):
        class Excerpts(HTMLParser):
            def __init__(self):
                super().__init__()
                self.entries = []
                self.active = None

            def handle_starttag(self, tag, attrs):
                values = dict(attrs)
                if tag == 'code' and 'data-source-excerpt' in values:
                    self.active = [values, '']
                    self.entries.append(self.active)

            def handle_data(self, text):
                if self.active is not None:
                    self.active[1] += text

            def handle_endtag(self, tag):
                if tag == 'code':
                    self.active = None

        parser = Excerpts()
        parser.feed((self.root / 'wiki/presentations/frog-system-overview.html').read_text(encoding='utf-8'))
        self.assertEqual(len(parser.entries), 71)
        for attrs, actual in parser.entries:
            path = attrs['data-source-excerpt']
            lines = (self.root / path).read_text(encoding='utf-8').splitlines()
            first, last = int(attrs['data-source-start']), int(attrs['data-source-end'])
            self.assertGreaterEqual(first, 1)
            self.assertLessEqual(last, len(lines))
            self.assertEqual(actual, '\n'.join(lines[first - 1:last]), path)

    def test_overview_text_replay_matches_original_svg_frames(self):
        source = (self.root / 'wiki/presentations/frog-system-overview.html').read_text(encoding='utf-8')
        match = re.search(r'<script[^>]*id="overview-recorded-frames"[^>]*>(.*?)</script>', source, re.S)
        recordings = json.loads(match[1])
        opening = re.search(r'<pre data-recording-frame="replay-basic:50">(.*?)</pre>', source, re.S)[1]
        self.assertEqual(html.unescape(opening), recordings['replay-basic']['frames'][50]['text'])
        self.assertEqual(set(recordings), {'replay-load', 'replay-keyboard', 'replay-basic',
                                          'replay-validation', 'replay-connect'})
        self.assertLess(source.index('id="overview-recorded-frames"'),
                        source.index('src="assets/frog-system-overview.js"'))
        for recording in recordings.values():
            path = self.asset.parent / recording['source']
            self.assertEqual(hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest(),
                             recording['sha256_lf'])
            svg = ET.parse(path).getroot()
            metadata = json.loads(svg.find('.//{*}metadata').text)
            self.assertEqual(recording['duration_ms'], metadata['duration_ms'])
            self.assertEqual(len(recording['frames']), len(metadata['frames']))
            texts = {e.get('id'): ''.join(e.itertext()).rstrip() for e in svg.findall('.//{*}defs/{*}text')}
            for projected, original in zip(recording['frames'], metadata['frames']):
                self.assertEqual({k: projected[k] for k in original}, original)
                moment = (original['start_ms'] + original['hold_ms'] / 2) / metadata['duration_ms']
                rows = {}
                for use in svg.findall(".//{*}g[@class='motion']/{*}use"):
                    visible = use.get('visibility')
                    animation = use.find('{*}animate')
                    if animation is not None:
                        for time, value in zip(animation.get('keyTimes').split(';'), animation.get('values').split(';')):
                            if float(time) <= moment:
                                visible = value
                    if visible == 'visible':
                        rows[int(float(use.get('y')) / 16)] = texts[use.get('href')[1:]]
                expected = '\n'.join(rows[r] for r in projected['selected_rows'] if r in rows)
                self.assertEqual(projected['text'], expected)

    def test_curated_images_retain_bytes_and_evidence_limits(self):
        from tools.wiki_creator.html_source import CURATED_OVERVIEW_IMAGES
        evidence = json.loads(self.asset.read_text(encoding='utf-8'))
        images = evidence['curated_images']
        self.assertEqual(set(images), {Path(path).name for path in CURATED_OVERVIEW_IMAGES})
        for name, entry in images.items():
            self.assertEqual(hashlib.sha256((self.asset.parent / name).read_bytes()).hexdigest(), entry['sha256'])
            self.assertEqual(entry['changes'], 'None; original image bytes retained.')
            if 'gui' in name:
                self.assertIn('Disconnected / CPU unknown', entry['limits'])
                self.assertEqual(entry['capture_date'], '2026-09-18')
            else:
                self.assertIsNone(entry['capture_date'])
                self.assertIsNone(entry['source_revision'])
                self.assertIn('not proof', entry['limits'])


if __name__ == '__main__':
    unittest.main()
