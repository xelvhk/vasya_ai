from __future__ import annotations

import unittest
from unittest.mock import patch
from types import SimpleNamespace

from interfaces.project_connectors import (
    ConnectorAvailability,
    ConnectorHealth,
    ConnectorPermission,
    ConnectorSetup,
)
from services.eva_eventkit_connector import (
    EvaEventKitConnector,
    EvaEventKitReadUnavailableError,
    PythonEventKitFrameworkProbe,
    PythonEventKitAuthorizationBridge,
)


class _FakeFrameworkProbe:
    def __init__(self, available: bool) -> None:
        self.available = available
        self.calls = 0

    def is_available(self) -> bool:
        self.calls += 1
        return self.available


class _FakeAuthorizationBridge:
    def __init__(self, events=ConnectorPermission.NOT_REQUESTED, reminders=ConnectorPermission.NOT_REQUESTED):
        self.statuses = {"events": events, "reminders": reminders}
        self.requests = []

    def status(self, entity):
        return self.statuses[entity]

    def request(self, entity, completion):
        self.requests.append(entity)
        completion(True, None)


class EvaEventKitConnectorTests(unittest.TestCase):
    def test_descriptor_exposes_read_only_task_and_event_capabilities(self) -> None:
        connector = EvaEventKitConnector(
            platform_name="macos",
            framework_probe=_FakeFrameworkProbe(True),
            authorization_bridge=_FakeAuthorizationBridge(),
        )

        self.assertEqual(connector.descriptor.id, "eva")
        self.assertEqual(connector.descriptor.display_name, "Eva via Apple")
        self.assertEqual(
            connector.descriptor.read_capability_ids,
            ("tasks.read", "events.read"),
        )
        self.assertEqual(connector.descriptor.mutating_capability_ids, ())

    def test_non_macos_is_unavailable_without_probing_eventkit(self) -> None:
        for platform_name in ("windows", "linux", "unknown"):
            with self.subTest(platform_name=platform_name):
                probe = _FakeFrameworkProbe(True)
                connector = EvaEventKitConnector(
                    platform_name=platform_name,
                    framework_probe=probe,
                )

                readiness = connector.inspect_readiness()

                self.assertEqual(probe.calls, 0)
                self.assertEqual(
                    readiness.availability,
                    ConnectorAvailability.UNAVAILABLE,
                )
                self.assertEqual(readiness.setup, ConnectorSetup.NOT_REQUIRED)
                self.assertEqual(
                    readiness.permission,
                    ConnectorPermission.NOT_SUPPORTED,
                )
                self.assertEqual(readiness.health, ConnectorHealth.UNAVAILABLE)
                self.assertEqual(
                    readiness.detail,
                    "EventKit is available only on macOS.",
                )

    def test_macos_without_eventkit_bridge_is_unavailable(self) -> None:
        connector = EvaEventKitConnector(
            platform_name="macos",
            framework_probe=_FakeFrameworkProbe(False),
        )

        readiness = connector.inspect_readiness()

        self.assertEqual(readiness.availability, ConnectorAvailability.UNAVAILABLE)
        self.assertEqual(readiness.setup, ConnectorSetup.NOT_CONFIGURED)
        self.assertEqual(readiness.permission, ConnectorPermission.NOT_SUPPORTED)
        self.assertEqual(readiness.health, ConnectorHealth.UNAVAILABLE)
        self.assertEqual(
            readiness.detail,
            "The PyObjC EventKit bridge is not installed.",
        )

    def test_macos_with_eventkit_reports_opt_in_permission_required(self) -> None:
        connector = EvaEventKitConnector(
            platform_name="macos",
            framework_probe=_FakeFrameworkProbe(True),
            authorization_bridge=_FakeAuthorizationBridge(),
        )

        readiness = connector.inspect_readiness()

        self.assertEqual(readiness.availability, ConnectorAvailability.AVAILABLE)
        self.assertEqual(readiness.setup, ConnectorSetup.NOT_CONFIGURED)
        self.assertEqual(readiness.permission, ConnectorPermission.NOT_REQUESTED)
        self.assertEqual(readiness.health, ConnectorHealth.PERMISSION_REQUIRED)
        self.assertEqual(
            readiness.detail,
            "Choose Eva-synced lists and calendars, then grant EventKit access.",
        )

    def test_read_fails_closed_until_permission_and_reader_slice_exists(self) -> None:
        connector = EvaEventKitConnector(
            platform_name="macos",
            framework_probe=_FakeFrameworkProbe(True),
        )

        with self.assertRaisesRegex(
            EvaEventKitReadUnavailableError,
            "not enabled",
        ):
            connector.read()

    def test_python_probe_checks_module_without_importing_eventkit(self) -> None:
        probe = PythonEventKitFrameworkProbe()

        with patch(
            "services.eva_eventkit_connector.importlib.util.find_spec",
            return_value=object(),
        ) as find_spec:
            self.assertTrue(probe.is_available())

        find_spec.assert_called_once_with("EventKit")

    def test_inspection_reads_both_statuses_without_requesting_permission(self) -> None:
        bridge = _FakeAuthorizationBridge(events=ConnectorPermission.GRANTED)
        connector = EvaEventKitConnector(platform_name="macos", framework_probe=_FakeFrameworkProbe(True), authorization_bridge=bridge)

        readiness = connector.inspect_readiness()

        self.assertEqual(readiness.permission, ConnectorPermission.NOT_REQUESTED)
        self.assertEqual(readiness.health, ConnectorHealth.PERMISSION_REQUIRED)
        self.assertEqual(bridge.requests, [])

    def test_inspection_distinguishes_denied_restricted_and_granted(self) -> None:
        for status in (ConnectorPermission.DENIED, ConnectorPermission.RESTRICTED, ConnectorPermission.UNKNOWN):
            with self.subTest(status=status):
                bridge = _FakeAuthorizationBridge(events=status, reminders=ConnectorPermission.GRANTED)
                readiness = EvaEventKitConnector(platform_name="macos", framework_probe=_FakeFrameworkProbe(True), authorization_bridge=bridge).inspect_readiness()
                self.assertEqual(readiness.permission, status)
                self.assertEqual(readiness.health, ConnectorHealth.PERMISSION_REQUIRED)
        bridge = _FakeAuthorizationBridge(events=ConnectorPermission.GRANTED, reminders=ConnectorPermission.GRANTED)
        readiness = EvaEventKitConnector(platform_name="macos", framework_probe=_FakeFrameworkProbe(True), authorization_bridge=bridge).inspect_readiness()
        self.assertEqual(readiness.permission, ConnectorPermission.GRANTED)
        self.assertEqual(readiness.health, ConnectorHealth.SETUP_REQUIRED)

    def test_permission_request_requires_explicit_call_and_not_determined_status(self) -> None:
        bridge = _FakeAuthorizationBridge()
        connector = EvaEventKitConnector(platform_name="macos", framework_probe=_FakeFrameworkProbe(True), authorization_bridge=bridge)
        outcomes = []
        self.assertTrue(connector.request_permission("events", lambda granted, error: outcomes.append((granted, error))))
        self.assertEqual(bridge.requests, ["events"])
        self.assertEqual(outcomes, [(True, None)])
        bridge.statuses["events"] = ConnectorPermission.GRANTED
        self.assertFalse(connector.request_permission("events", lambda *_: None))
        self.assertEqual(bridge.requests, ["events"])
        with self.assertRaises(ValueError):
            connector.request_permission("unknown", lambda *_: None)

    def test_permission_request_is_unavailable_off_macos_or_without_bridge(self) -> None:
        bridge = _FakeAuthorizationBridge()
        for platform_name, available in (("linux", True), ("macos", False)):
            connector = EvaEventKitConnector(platform_name=platform_name, framework_probe=_FakeFrameworkProbe(available), authorization_bridge=bridge)
            self.assertFalse(connector.request_permission("events", lambda *_: None))
        self.assertEqual(bridge.requests, [])

    def test_python_bridge_maps_eventkit_status_and_uses_full_access_method(self) -> None:
        statuses = [0, 1, 2, 3, 4, 5]
        calls = []
        class Store:
            @staticmethod
            def authorizationStatusForEntityType_(entity):
                calls.append(("status", entity))
                return statuses.pop(0)

            @staticmethod
            def alloc():
                return Store()

            def init(self):
                return self

            def requestFullAccessToEventsWithCompletion_(self, completion):
                calls.append(("request", "events"))
                completion(True, None)

        eventkit = SimpleNamespace(EKEntityTypeEvent=7, EKEntityTypeReminder=8, EKAuthorizationStatusNotDetermined=0, EKAuthorizationStatusRestricted=1, EKAuthorizationStatusDenied=2, EKAuthorizationStatusAuthorized=3, EKAuthorizationStatusFullAccess=3, EKAuthorizationStatusWriteOnly=4, EKEventStore=Store)
        with patch("services.eva_eventkit_connector.importlib.import_module", return_value=eventkit):
            bridge = PythonEventKitAuthorizationBridge(macos_major=14)
            self.assertEqual([bridge.status("events") for _ in range(6)], [ConnectorPermission.NOT_REQUESTED, ConnectorPermission.RESTRICTED, ConnectorPermission.DENIED, ConnectorPermission.GRANTED, ConnectorPermission.UNKNOWN, ConnectorPermission.UNKNOWN])
            outcomes = []
            bridge.request("events", lambda granted, error: outcomes.append((granted, error)))
        self.assertEqual(outcomes, [(True, None)])
        self.assertIn(("request", "events"), calls)


if __name__ == "__main__":
    unittest.main()
