# SPDX-FileCopyrightText: 2015 Sebastian Wagner
#
# SPDX-License-Identifier: AGPL-3.0-or-later

# -*- coding: utf-8 -*-
"""
Testing asn_lookup with a faked local database
"""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pkg_resources

import intelmq.lib.test as test
import intelmq.bots.experts.asn_lookup.expert as asn_lookup_expert
from intelmq.bots.experts.asn_lookup.expert import ASNLookupExpertBot

ASN_DB = pkg_resources.resource_filename('intelmq', 'tests/bots/experts/asn_lookup/ipasn.dat')
EXAMPLE_INPUT = {"__type": "Event",
                 "source.ip": "93.184.216.34",  # example.com
                 "destination.ip": "192.0.43.8",  # iana.org
                 "time.observation": "2015-01-01T00:00:00+00:00",
                 }
EXAMPLE_OUTPUT = {"__type": "Event",
                  "source.ip": "93.184.216.34",
                  "source.asn": 15133,
                  "source.network": "93.184.216.0/24",
                  "destination.ip": "192.0.43.8",
                  "time.observation": "2015-01-01T00:00:00+00:00",
                  "destination.asn": 40528,
                  "destination.network": "192.0.43.0/24",
                  }
EXAMPLE_INPUT6 = {"__type": "Event",
                  "source.ip": "2001:500:88:200::7",  # iana.org
                  "time.observation": "2015-01-01T00:00:00+00:00",
                  }
EXAMPLE_OUTPUT6 = {"__type": "Event",
                   "source.ip": "2001:500:88:200::7",
                   "time.observation": "2015-01-01T00:00:00+00:00",
                   "source.asn": 16876,
                   "source.network": "2001:500:88::/48",
                   }

@test.skip_exotic()
class TestASNLookupExpertBot(test.BotTestCase, unittest.TestCase):
    """
    A TestCase for AbusixExpertBot.
    """

    @classmethod
    def set_bot(cls):
        cls.bot_reference = ASNLookupExpertBot
        cls.sysconfig = {'database': ASN_DB}

    def test_ipv4_lookup(self):
        self.input_message = EXAMPLE_INPUT
        self.run_bot()
        self.assertMessageEqual(0, EXAMPLE_OUTPUT)

    def test_ipv6_lookup(self):
        self.input_message = EXAMPLE_INPUT6
        self.run_bot()
        self.assertMessageEqual(0, EXAMPLE_OUTPUT6)


class TestASNLookupExpertBotAutoUpdate(unittest.TestCase):

    def test_init_downloads_missing_database(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            database = str(Path(tmpdir) / 'sub' / 'ipasn.dat')
            bot = ASNLookupExpertBot.__new__(ASNLookupExpertBot)
            bot.database = database
            bot.logger = mock.Mock()
            prefixes = object()
            fake_pyasn = mock.Mock()
            with mock.patch.object(asn_lookup_expert, 'pyasn', fake_pyasn), \
                    mock.patch.object(ASNLookupExpertBot, '_download_database', return_value=prefixes) as download, \
                    mock.patch.object(ASNLookupExpertBot, '_write_database') as write:
                bot.init()
            download.assert_called_once_with()
            write.assert_called_once_with((database,), prefixes)
            fake_pyasn.pyasn.assert_called_once_with(database)
            self.assertIs(bot._database, fake_pyasn.pyasn.return_value)

    def test_init_missing_database_without_auto_update(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            database = str(Path(tmpdir) / 'ipasn.dat')
            bot = ASNLookupExpertBot.__new__(ASNLookupExpertBot)
            bot.database = database
            bot.auto_update = False
            with mock.patch.object(asn_lookup_expert, 'pyasn', mock.Mock()), \
                    mock.patch.object(ASNLookupExpertBot, '_download_database') as download:
                with self.assertRaises(ValueError):
                    bot.init()
            download.assert_not_called()

    def test_update_database_creates_missing_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            database = Path(tmpdir) / 'sub' / 'ipasn.dat'
            settings = {'bot': {'module': asn_lookup_expert.__name__,
                                'parameters': {'database': str(database)}}}
            fake_pyasn = mock.Mock()
            fake_pyasn.mrtx.dump_prefixes_to_file.side_effect = \
                lambda prefixes, path: Path(path).write_text('database')
            with mock.patch.object(asn_lookup_expert, 'get_bots_settings', return_value=settings), \
                    mock.patch.object(asn_lookup_expert, 'pyasn', fake_pyasn), \
                    mock.patch.object(ASNLookupExpertBot, '_download_database', return_value='prefixes') as download, \
                    mock.patch.object(asn_lookup_expert, 'IntelMQController') as ctl:
                ASNLookupExpertBot.update_database()
            download.assert_called_once_with(verbose=False)
            fake_pyasn.mrtx.dump_prefixes_to_file.assert_called_once_with('prefixes', str(database))
            self.assertEqual(database.read_text(), 'database')
            ctl.return_value.bot_reload.assert_called_once_with('bot')


if __name__ == '__main__':  # pragma: no cover
    unittest.main()
