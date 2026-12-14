"""Synthetic HomeKit service inventory and read-only measurement acceptance."""
import pathlib
import sys
import types
import unittest

package = types.ModuleType('advanced_tado')
package.__path__ = [str(pathlib.Path(__file__).parents[1] / 'custom_components' / 'advanced_tado')]
sys.modules.setdefault('advanced_tado', package)
from advanced_tado.tado.characteristics import discover_accessories, measured_values, short_type


class DirectCharacteristicsTests(unittest.TestCase):
    def test_discovery_preserves_service_identity_and_read_permission(self):
        def char(iid, kind, perms=('pr',)):
            return {'iid': iid, 'type': kind, 'perms': perms}
        accessories = [
            {'aid': 1, 'services': []},
            {'aid': 2, 'services': [
                {'iid': 1, 'type': '3e', 'characteristics': [
                    {'type': '23', 'value': 'Room'}, {'type': '30', 'value': 'Synthetic'},
                    {'type': '21', 'value': 'Model'}]},
                {'iid': 10, 'type': '0000004a-0000-1000-8000-0026bb765291',
                 'characteristics': [char(11, '11'), char(12, '35', ('pr', 'pw')),
                                     char(13, '10'), char(14, '0f'), char(15, '33'),
                                     char(16, '99'), char(17, '35', ('pw',))]},
                {'iid': 20, 'type': '96', 'characteristics': [char(21, '68')]},
                {'iid': 30, 'type': '82', 'characteristics': [char(31, '10')]},
                {'iid': 40, 'type': '8A', 'characteristics': [char(41, '11')]},
                {'iid': 50, 'type': '99', 'characteristics': []},
                {'iid': 60, 'type': '4A', 'characteristics': []}]},
            {'aid': 3, 'services': [{'iid': 10, 'type': '4A',
                                     'characteristics': [char(11, '11')]}]},
        ]
        rows = discover_accessories(accessories)
        self.assertEqual([(r['aid'], r['iid']) for r in rows], [(2, 10), (2, 20), (2, 30), (2, 40), (3, 10)])
        self.assertEqual(rows[0]['fields'], {'temperature': (2, 11), 'target': (2, 12),
                         'humidity': (2, 13), 'heating_state': (2, 14), 'target_state': (2, 15)})
        self.assertEqual(rows[0]['serial'], 'Synthetic')
        self.assertEqual(rows[1]['fields'], {'battery': (2, 21)})
        self.assertEqual(rows[4]['name'], None)

    def test_heating_state_identifier_normalization(self):
        for identifier in ('F', '0F', '0000000f-0000-1000-8000-0026bb765291'):
            self.assertEqual(short_type(identifier), 'F')
            rows = discover_accessories([{'aid': 2, 'services': [{'iid': 10, 'type': '4A',
                'characteristics': [{'iid': 14, 'type': identifier, 'perms': ['pr']}]}]}])
            self.assertEqual(rows[0]['fields'], {'heating_state': (2, 14)})

    def test_measured_values_unknowns_and_zero(self):
        service = {'fields': {'temperature': (2, 1), 'target': (2, 2), 'humidity': (2, 3),
                              'battery': (2, 4), 'heating_state': (2, 5), 'target_state': (2, 6)}}
        values = [19.5, 21, 45, 0, 0, 1]
        response = {(2, i): {'value': v} for i, v in enumerate(values, 1)}
        self.assertEqual(list(measured_values(service, response).values()), values)
        for bad in (None, True, '20', float('nan'), 101):
            response[(2, 1)] = {'value': bad}
            self.assertIsNone(measured_values(service, response)['temperature'])
        response[(2, 2)] = {'value': 21, 'status': -70402}
        response[(2, 5)] = {'value': 1.5}
        response.pop((2, 3))
        result = measured_values(service, response)
        self.assertIsNone(result['target'])
        self.assertIsNone(result['heating_state'])
        self.assertIsNone(result['humidity'])
        self.assertEqual(result['battery'], 0)
