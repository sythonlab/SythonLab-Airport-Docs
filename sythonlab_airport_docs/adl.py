from collections import defaultdict
from typing import List

from .entities import ContactInfo, Flight, Pax
from .pnl import LINE_LIMIT, PNL

# The sections of each destination and class of an ADL, in the order the standard wants them
SECTIONS = ('DEL', 'ADD', 'CHG')


def record_key(record):
    """
    What makes a passenger the same one from a message to the next: its destination, booked class, name record and
    booking locator (`.L/`, its second line when it has one)
    """
    lines = record['lines']
    locator = lines[1] if len(lines) > 1 and lines[1].startswith('.L/') else ''
    return record['destination'], record['cabin'], lines[0], locator


class ADL(PNL):
    """
    ADL (Additions and Deletions List) of a flight: the changes of its passenger list since the last PNL or ADL that was
    sent, given as the `previous_records` of that message (its get_records(), which this ADL also has for the next one).

    Per destination and booked class with changes, its destination line with the new total of passengers (-HAV003Y)
    and, in this order and only when they have entries, `DEL` (the passengers no longer on the list: their name record
    and locator), `ADD` (the new ones, with all their lines) and `CHG` (the ones whose lines changed, with all their
    lines as they are now). A passenger stays the same one while its name record, locator, destination and class do: a
    change in any of them (a name corrected, a passenger moved to another class) is the DEL of the old record and the
    ADD of the new one, as IATA RP 1708 wants. Without changes the message says NIL (has_changes tells it before).
    """

    def __init__(self, contact_info: ContactInfo, pax_list: List[Pax], flight: Flight, previous_records: List[dict],
                 line_limit: int = LINE_LIMIT):
        super().__init__(contact_info, pax_list, flight, line_limit, is_adl=True)
        self.previous_records = previous_records

    def get_changes(self):
        """{'DEL': [records], 'ADD': [records], 'CHG': [records]}, each in the order of the lists"""
        previous = defaultdict(list)
        for record in self.previous_records:
            previous[record_key(record)].append(record)
        changes = {section: [] for section in SECTIONS}
        for record in self.get_records():
            # Two passengers with the same key (namesakes of one booking) are paired in their order
            matches = previous.get(record_key(record))
            if not matches:
                changes['ADD'].append(record)
            elif matches.pop(0)['lines'] != record['lines']:
                changes['CHG'].append(record)
        changes['DEL'] = [record for records in previous.values() for record in records]
        return changes

    @property
    def has_changes(self):
        return any(self.get_changes().values())

    def generate(self):
        changes = self.get_changes()
        groups = defaultdict(lambda: {section: [] for section in SECTIONS})
        # The groups of the current list first, in its order, then those only left with deletions
        for record in self.get_records() + changes['DEL']:
            groups[record['destination'], record['cabin']]
        for section, records in changes.items():
            for record in records:
                groups[record['destination'], record['cabin']][section].append(record)
        totals = defaultdict(int)
        for record in self.get_records():
            totals[record['destination'], record['cabin']] += 1

        self.lines = [self.prefix, self.get_flight_header(1)]
        for (destination, cabin), sections in groups.items():
            if not any(sections.values()):
                continue
            self.lines.append(f'-{destination}{str(totals[destination, cabin]).zfill(3)}{cabin}')
            for section in SECTIONS:
                if sections[section]:
                    self.lines.append(section)
                    for record in sections[section]:
                        self.lines += self.get_deleted_lines(record) if section == 'DEL' else record['lines']
        if len(self.lines) == 2:
            self.lines.append('NIL')
        self.lines.append(f'END{self.prefix}')

    @staticmethod
    def get_deleted_lines(record):
        """A passenger taken off the list: its name record and its locator, enough to find it"""
        lines = record['lines']
        return lines[:2] if len(lines) > 1 and lines[1].startswith('.L/') else lines[:1]
