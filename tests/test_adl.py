"""The ADL: the changes of the passenger list since the last message (IATA RP 1708). Run: python -m unittest discover tests"""
import unittest

from sythonlab_airport_docs.adl import ADL
from sythonlab_airport_docs.pnl import PNL

from test_pnl import CONTACT, FLIGHT, pax


def one(locator='AAA111', **kwargs):
    return pax('ANA', '', 'ONE', 'F', '1990-01-01', 'P', 'X1', '2030-01-01', locator, **kwargs)


def two(**kwargs):
    return pax('BETO', '', 'TWO', 'M', '1985-05-05', 'P', 'X2', '2030-01-01', 'BBB222', **kwargs)


def three(**kwargs):
    return pax('CARLA', '', 'THREE', 'F', '1980-03-03', 'P', 'X3', '2030-01-01', 'CCC333', **kwargs)


def records(*pax_list):
    return PNL(CONTACT, list(pax_list), FLIGHT).get_records()


def adl(previous, *pax_list):
    return ADL(CONTACT, list(pax_list), FLIGHT, previous)


class ADLTest(unittest.TestCase):

    def test_records_are_the_lines_of_each_passenger(self):
        self.assertEqual(records(one())[0], {
            'destination': 'HAV', 'cabin': 'Y',
            'lines': ['1ONE/ANA', '.L/AAA111', '.R/DOCS HK1/P/CUB/X1/CUB/01JAN90/F/01JAN30/ONE/ANA'],
        })

    def test_without_changes(self):
        message = adl(records(one(), two()), one(), two())
        self.assertFalse(message.has_changes)
        self.assertEqual(message.get_content().split('\n'), ['ADL', 'CP123/10NOV KIN PART1', 'NIL', 'ENDADL'])

    def test_added_deleted_and_changed_in_this_order(self):
        previous = records(one(), two())
        # ONE leaves, THREE comes and TWO has a new passport
        message = adl(previous, three(), pax('BETO', '', 'TWO', 'M', '1985-05-05', 'P', 'Z9', '2030-01-01', 'BBB222'))
        self.assertTrue(message.has_changes)
        self.assertEqual(message.get_content().split('\n'), [
            'ADL',
            'CP123/10NOV KIN PART1',
            '-HAV002Y',
            'DEL',
            '1ONE/ANA',
            '.L/AAA111',
            'ADD',
            '1THREE/CARLA',
            '.L/CCC333',
            '.R/DOCS HK1/P/CUB/X3/CUB/03MAR80/F/01JAN30/THREE/CARLA',
            'CHG',
            '1TWO/BETO',
            '.L/BBB222',
            '.R/DOCS HK1/P/CUB/Z9/CUB/05MAY85/M/01JAN30/TWO/BETO',
            'ENDADL',
        ])

    def test_a_new_name_is_a_deletion_and_an_addition(self):
        renamed = pax('ANNA', '', 'ONE', 'F', '1990-01-01', 'P', 'X1', '2030-01-01', 'AAA111')
        changes = adl(records(one()), renamed).get_changes()
        self.assertEqual([record['lines'][0] for record in changes['DEL']], ['1ONE/ANA'])
        self.assertEqual([record['lines'][0] for record in changes['ADD']], ['1ONE/ANNA'])
        self.assertEqual(changes['CHG'], [])

    def test_only_the_classes_with_changes_with_their_new_totals(self):
        previous = records(one(), two(), three(cls='C'))
        # ONE moves to business: added to business, deleted from economy (the classes of the list first); TWO is left out
        content = adl(previous, one(cls='C'), two(), three(cls='C')).get_content().split('\n')
        self.assertEqual([line for line in content if line.startswith('-') or line in ('DEL', 'ADD', 'CHG')],
                         ['-HAV002C', 'ADD', '-HAV001Y', 'DEL'])
        self.assertNotIn('1TWO/BETO', content)

    def test_everybody_deleted_leaves_the_class_at_zero(self):
        content = adl(records(one()), ).get_content().split('\n')
        self.assertEqual(content[2:5], ['-HAV000Y', 'DEL', '1ONE/ANA'])

    def test_namesakes_of_one_booking_are_paired_in_order(self):
        previous = records(one(), one())
        changes = adl(previous, one()).get_changes()
        self.assertEqual(len(changes['DEL']), 1)
        self.assertEqual(changes['ADD'] + changes['CHG'], [])


if __name__ == '__main__':
    unittest.main()
