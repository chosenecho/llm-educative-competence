import unittest
from pathlib import Path

from testkit import matrix


class AcceptanceLoadingTests(unittest.TestCase):
    def test_four_plugin_cards_are_loaded_in_their_own_lane(self):
        cards = matrix.load_acceptance()
        self.assertEqual(
            {card.id: card.plugin for card in cards},
            {'WR-01': 'writing', 'RD-01': 'reading', 'DR-01': 'drawing', 'EX-01': 'explore-together'},
        )
        self.assertTrue(all(card.lane == 'acceptance' for card in cards))

    def test_unknown_card_lists_available_ids(self):
        with self.assertRaises(matrix.MatrixLookupError) as caught:
            matrix.load_acceptance('NO-SUCH-CARD')
        message = str(caught.exception)
        self.assertIn('无此用例：NO-SUCH-CARD', message)
        for case_id in ('WR-01', 'RD-01', 'DR-01', 'EX-01'):
            self.assertIn(case_id, message)

    def test_blank_sections_are_reported_without_defining_criteria(self):
        blank = matrix.Entry(
            id='XX-01', lane='acceptance', path=Path('XX-01.md'), text='## 能力目标\n\n## 验收结果\n\n',
        )
        self.assertEqual(matrix.pending_acceptance_sections(blank), ('能力目标', '验收结果'))
        filled = matrix.Entry(
            id='XX-01', lane='acceptance', path=Path('XX-01.md'),
            text='## 能力目标\n\n目标文字。\n\n## 验收结果\n\n结果文字。\n',
        )
        self.assertEqual(matrix.pending_acceptance_sections(filled), ())


class EvaluationLoadingTests(unittest.TestCase):
    def test_template_is_not_an_evaluation_and_unknown_lists_available(self):
        entries = matrix.load_evaluations()
        self.assertTrue(all(entry.lane == 'evaluation' for entry in entries))
        self.assertNotIn('_TEMPLATE', [entry.id for entry in entries])
        with self.assertRaises(matrix.MatrixLookupError) as caught:
            matrix.load_evaluations('EV-XX')
        self.assertIn('无此用例：EV-XX', str(caught.exception))
        for entry in entries:
            self.assertIn(entry.id, str(caught.exception))


class RegressionLoadingTests(unittest.TestCase):
    def test_aliases_select_cases_and_unknown_lists_ids(self):
        entries = matrix.load_regression(matrix.ROOT / 'tests' / 'scenarios')
        self.assertIn('series-P07-multiple-views', [entry.id for entry in entries])
        self.assertEqual([entry.id for entry in matrix.select_regression(entries, 'P07')], ['series-P07-multiple-views'])
        with self.assertRaises(matrix.MatrixLookupError) as caught:
            matrix.select_regression(entries, 'P99')
        self.assertIn('无此用例：P99', str(caught.exception))
        self.assertIn('series-P07-multiple-views', str(caught.exception))


if __name__ == '__main__':
    unittest.main()
