"""Synthetic file fixtures and negative checks; no study data are generated."""
import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


builder = load('builder_under_test', 'code/plotting/build_github_english_release.py')
validator = load('validator_under_test', 'code/validation/verify_submission.py')


class DisplayTests(unittest.TestCase):
    def test_table_has_rectangular_sections(self):
        for rows in builder.read_tables(ROOT).values():
            self.assertTrue(all(len(row) == len(rows[0]) for row in rows))

    def test_readme_only_replaces_marked_section(self):
        original = f'Before\n{builder.START}\nold\n{builder.END}\nAfter\n'
        replacement = f'{builder.START}\nnew\n{builder.END}'
        self.assertEqual(builder.replace_section(original, replacement), f'Before\n{replacement}\nAfter\n')

    def test_markers_required(self):
        for text in ['no markers', builder.START*2 + builder.END, builder.END + builder.START]:
            with self.assertRaises(ValueError):
                builder.replace_section(text, 'replacement')

    def test_html_escapes_values(self):
        rendered = builder.table_html([['Metric', 'Value'], ['Synthetic', '<script> & P < 0.001']])
        self.assertNotIn('<script>', rendered)
        self.assertIn('&lt;script&gt;', rendered)

    def test_render_is_deterministic_and_includes_16_figures(self):
        tables = builder.read_tables(ROOT)
        first = builder.render_index(tables)
        self.assertEqual(first, builder.render_index(tables))
        self.assertEqual(first.count('<img '), 16)
        self.assertIn('ExtendedDataFigure2_D.png', first)
        self.assertNotRegex(first, r'ExtendedDataFigure2_[A-D]\.(pdf|svg)')

    def test_readme_panels_follow_current_manuscript_assembly(self):
        section = builder.generated_section(builder.read_tables(ROOT))
        expected = (
            ('Figure 2', (('a', 'Figure2_A'), ('b', 'Figure2_B'), ('c', 'Figure2_C'),
                          ('d', 'Figure2_D'), ('e', 'Figure2_E'), ('f', 'Figure2_F'))),
            ('Figure 3', (('a', 'Figure3_A'), ('b', 'Figure3_B'), ('c', 'Figure3_C'),
                          ('d', 'Figure3_D'), ('e', 'Figure3_E'), ('f', 'Figure3_F'))),
            ('Extended Data Figure 2', (('a', 'ExtendedDataFigure2_A'),
                                        ('b', 'ExtendedDataFigure2_B'),
                                        ('c', 'ExtendedDataFigure2_C'),
                                        ('d', 'ExtendedDataFigure2_D'))),
        )
        self.assertEqual(builder.MANUSCRIPT_PANEL_GROUPS, expected)
        self.assertEqual(section.count('[PNG]('), 16)
        self.assertEqual(section.count('[PDF]('), 12)
        self.assertEqual(section.count('[SVG]('), 12)
        self.assertNotRegex(section, r'ExtendedDataFigure2_[A-D]\.(pdf|svg)')
        self.assertEqual(len({source for _, rows in expected for _, source in rows}), 16)
        for title, rows in expected:
            self.assertIn(f'#### {title}', section)
            for label, source in rows:
                self.assertIn(f'| {label} | [PNG](paper_plots/{source}.png)', section)
        for legacy_prefix in ['Fig2_', 'Fig3_', 'Fig4_', 'Fig5_']:
            self.assertNotIn(f'paper_plots/{legacy_prefix}', section)
        self.assertNotIn('Receiver operating characteristic', section)
        self.assertNotIn('Predicted probability distributions', section)

    def test_modified_value_changes_both_displays(self):
        tables = builder.read_tables(ROOT)
        before_html, before_md = builder.render_index(tables), builder.generated_section(tables)
        tables['primary.csv'][1][3] = '0.0000 (0.000–0.000)'
        self.assertNotEqual(before_html, builder.render_index(tables))
        self.assertNotEqual(before_md, builder.generated_section(tables))

    def test_rejects_ragged_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            table_dir = root / 'paper_plots' / 'tables'
            table_dir.mkdir(parents=True)
            for name in builder.TABLES:
                shutil.copyfile(ROOT/'paper_plots'/'tables'/name, table_dir/name)
            path = table_dir / 'primary.csv'
            path.write_text('cohort,n,positive,metric,value,lower_95,upper_95\ninternal,10,2,auc\n')
            with self.assertRaises(ValueError):
                builder.read_tables(root)

    def test_manifest_path_cannot_escape(self):
        for path in ['../private.csv', '/tmp/private.csv']:
            with self.assertRaises(ValueError):
                validator.safe_path(ROOT, path)

    def test_manifest_path_cannot_use_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'linked.csv').symlink_to(ROOT/'README.md')
            with self.assertRaises(ValueError):
                validator.safe_path(root, 'linked.csv')

    def test_final_bundle_passes(self):
        report = validator.check_bundle(ROOT)
        self.assertEqual(report['status'], 'PASS', report['failures'])


class FrozenBundleNegativeTests(unittest.TestCase):
    """Copy public assets only; never mutate the working publication bundle."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for directory in ['paper_plots']:
            shutil.copytree(ROOT / directory, self.root / directory)
        code = self.root / 'code/plotting'
        code.mkdir(parents=True)
        shutil.copyfile(ROOT / 'code/plotting/build_github_english_release.py', code / 'build_github_english_release.py')
        for filename in ['README.md', 'index.html']:
            shutil.copyfile(ROOT / filename, self.root / filename)

    def test_archive_without_git_passes(self):
        report = validator.check_bundle(self.root)
        self.assertEqual(report['status'], 'PASS', report['failures'])

    def test_changed_frozen_figure_fails_checksum(self):
        path = self.root / 'paper_plots/ExtendedDataFigure2_D.png'
        path.write_bytes(path.read_bytes() + b'synthetic-corruption-test')
        report = validator.check_bundle(self.root)
        self.assertEqual(report['status'], 'FAIL')
        self.assertIn('Checksum: paper_plots/ExtendedDataFigure2_D.png', report['failures'])

    def test_missing_figure_fails(self):
        (self.root / 'paper_plots/ExtendedDataFigure2_D.png').unlink()
        report = validator.check_bundle(self.root)
        self.assertEqual(report['status'], 'FAIL')
        self.assertIn('Exists: paper_plots/ExtendedDataFigure2_D.png', report['failures'])

    def test_unreviewed_result_file_fails(self):
        (self.root / 'paper_plots/unreviewed_synthetic.csv').write_text('Synthetic ID,Value\na,0\n')
        report = validator.check_bundle(self.root)
        self.assertEqual(report['status'], 'FAIL')
        self.assertIn('No unreviewed result file: paper_plots/unreviewed_synthetic.csv', report['failures'])


if __name__ == '__main__':
    unittest.main()
