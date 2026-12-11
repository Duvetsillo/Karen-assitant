"""Creation contract with temporary in-memory CalDAV objects; no real events."""
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import MagicMock, patch
import icloud_calendar


class CalendarCreationTests(unittest.TestCase):
    def setUp(self):
        self.start=datetime(2030,1,1,10,tzinfo=timezone.utc)
        self.end=self.start+timedelta(minutes=30)
        self.calendar=MagicMock()
        self.calendar.get_display_name.return_value='Fixture calendar'
        self.calendar.search.return_value=[]
        self.calendar.url='https://fixture.icloud.com/calendars/test/'
        self.client=MagicMock()
        self.client.principal.return_value.calendars.return_value=[self.calendar]
        self.client.put.return_value.status=201
        self.connection=MagicMock()
        self.connection.__enter__.return_value=self.client
        self.payload_patch=patch.object(icloud_calendar,'event_ical',return_value='fixture-ical')
        self.payload_patch.start()
        self.addCleanup(self.payload_patch.stop)

    def test_server_credentials_are_injected_without_windows_storage(self):
        credentials={'account':'fixture','password':'not-a-real-secret'}
        with patch.object(icloud_calendar,'connect',return_value=self.connection) as connect:
            result=icloud_calendar.create_event('Fixture calendar','Synthetic event',self.start,self.end,credentials=credentials)
        connect.assert_called_once_with(credentials)
        self.assertTrue(result['created'])
        self.assertEqual(result['end'],self.end.isoformat())
        self.assertEqual(self.client.put.call_args.kwargs['headers']['If-None-Match'],'*')

    def test_repeated_exact_uid_does_not_create_another_event(self):
        with patch.object(icloud_calendar,'connect',return_value=self.connection):
            first=icloud_calendar.create_event('Fixture calendar','Synthetic event',self.start,self.end)
            event=MagicMock()
            event.get_icalendar_component.return_value={'UID':first['uid']}
            self.calendar.search.return_value=[event]
            second=icloud_calendar.create_event('Fixture calendar','Synthetic event',self.start,self.end)
        self.assertTrue(second['already_exists'])
        self.client.put.assert_called_once()

    def test_invalid_arguments_never_open_credentials_or_network(self):
        with patch.object(icloud_calendar,'connect') as connect:
            for name,title,start,end in [('', 'x',self.start,self.end),('Fixture calendar',None,self.start,self.end),
                ('Fixture calendar','x','tomorrow',self.end),('Fixture calendar','x',self.start.replace(tzinfo=None),self.end),
                ('Fixture calendar','x',self.start,self.start)]:
                with self.assertRaises(ValueError):icloud_calendar.create_event(name,title,start,end)
            connect.assert_not_called()

    def test_ambiguous_calendar_does_not_write(self):
        self.client.principal.return_value.calendars.return_value=[self.calendar,self.calendar]
        with patch.object(icloud_calendar,'connect',return_value=self.connection), self.assertRaises(ValueError):
            icloud_calendar.create_event('Fixture calendar','Synthetic',self.start,self.end)
        self.calendar.add_event.assert_not_called()

    def test_no_redirected_calendar_destination(self):
        self.calendar.url='https://untrusted.invalid/steal/'
        with patch.object(icloud_calendar,'connect',return_value=self.connection),self.assertRaises(ValueError):
            icloud_calendar.create_event('Fixture calendar','Synthetic',self.start,self.end)
        self.client.put.assert_not_called()

    def test_update_response_is_not_reported_as_creation(self):
        self.client.put.return_value.status=204
        with patch.object(icloud_calendar,'connect',return_value=self.connection),self.assertRaises(RuntimeError):
            icloud_calendar.create_event('Fixture calendar','Synthetic',self.start,self.end)
