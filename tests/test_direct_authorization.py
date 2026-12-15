"""Authorization validation with fictional pairing data only."""
import pathlib
import sys
import types
import unittest

package = types.ModuleType("advanced_tado")
package.__path__ = [str(pathlib.Path(__file__).parents[1] / "custom_components" / "advanced_tado")]
sys.modules.setdefault("advanced_tado", package)
from advanced_tado.tado.authorization import authorized_pairing


class AuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.identity = "aa:bb:cc:dd:ee:01"
        self.data = dict(Connection="IP", AccessoryPairingID=self.identity.upper(),
                         AccessoryLTPK="ab"*32, iOSDeviceLTSK="cd"*32,
                         iOSDeviceLTPK="ef"*32, iOSPairingId="synthetic",
                         AccessoryIP="192.168.1.20", AccessoryPort=12345)

    def test_explicit_authorization_and_allowlist(self):
        result = authorized_pairing(self.identity, dict(self.data, ignored="secret",
                                    AccessoryIPs=["8.8.8.8"]), confirmed=True)
        self.assertEqual(result, self.data)
        self.assertIsNot(result, self.data)
        for confirmation in (False, None, 1):
            with self.assertRaisesRegex(ValueError, "Explicit authorization"):
                authorized_pairing(self.identity, self.data, confirmed=confirmation)

    def test_invalid_inputs(self):
        for identity in (None, "invalid"):
            with self.assertRaises(ValueError):
                authorized_pairing(identity, self.data, confirmed=True)
        for data in (None, [], {}):
            with self.assertRaises(ValueError):
                authorized_pairing(self.identity, data, confirmed=True)
        for field, values in {
            "Connection": ["BLE"],
            "AccessoryPairingID": [None, "aa:bb:cc:dd:ee:02"],
            "AccessoryLTPK": [None, "not-a-key"],
            "iOSDeviceLTSK": ["ab"],
            "iOSDeviceLTPK": ["zz"*32],
            "iOSPairingId": [None, ""],
            "AccessoryPort": [True, 0, 65536],
            "AccessoryIP": [None, "invalid", "0.0.0.0", "224.0.0.1",
                            "127.0.0.1", "8.8.8.8"],
        }.items():
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    authorized_pairing(self.identity, dict(self.data, **{field:value}),
                                       confirmed=True)
