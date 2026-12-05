from __future__ import annotations

import importlib
import importlib.util
import platform
from typing import Callable, Literal, Protocol

from interfaces.project_connectors import (
    ConnectorAccess,
    ConnectorAvailability,
    ConnectorCapability,
    ConnectorDescriptor,
    ConnectorExecution,
    ConnectorHealth,
    ConnectorPermission,
    ConnectorReadBatch,
    ConnectorReadiness,
    ConnectorSetup,
    ConnectorSyncCursor,
)
from utils.platform_runtime import PlatformName, get_platform_name


class EventKitFrameworkProbe(Protocol):
    def is_available(self) -> bool: ...


class PythonEventKitFrameworkProbe:
    """Checks for the PyObjC bridge without importing EventKit."""

    def is_available(self) -> bool:
        return importlib.util.find_spec("EventKit") is not None


EventKitEntity = Literal["events", "reminders"]
PermissionCompletion = Callable[[bool, str | None], None]


class EventKitAuthorizationBridge(Protocol):
    def status(self, entity: EventKitEntity) -> ConnectorPermission: ...

    def request(self, entity: EventKitEntity, completion: PermissionCompletion) -> None: ...


class PythonEventKitAuthorizationBridge:
    """Loads EventKit only when authorization is inspected or explicitly requested."""

    def __init__(self, *, macos_major: int | None = None) -> None:
        self._macos_major = macos_major

    def _framework(self):
        return importlib.import_module("EventKit")

    def _major_version(self) -> int:
        if self._macos_major is not None:
            return self._macos_major
        version = platform.mac_ver()[0]
        return int(version.split(".")[0]) if version else 0

    def status(self, entity: EventKitEntity) -> ConnectorPermission:
        if entity not in ("events", "reminders"):
            raise ValueError("entity must be events or reminders")
        eventkit = self._framework()
        entity_type = eventkit.EKEntityTypeEvent if entity == "events" else eventkit.EKEntityTypeReminder
        value = eventkit.EKEventStore.authorizationStatusForEntityType_(entity_type)
        if value == eventkit.EKAuthorizationStatusNotDetermined:
            return ConnectorPermission.NOT_REQUESTED
        if value == eventkit.EKAuthorizationStatusDenied:
            return ConnectorPermission.DENIED
        if value == eventkit.EKAuthorizationStatusRestricted:
            return ConnectorPermission.RESTRICTED
        if value == eventkit.EKAuthorizationStatusFullAccess:
            return ConnectorPermission.GRANTED
        return ConnectorPermission.UNKNOWN

    def request(self, entity: EventKitEntity, completion: PermissionCompletion) -> None:
        if entity not in ("events", "reminders"):
            raise ValueError("entity must be events or reminders")
        eventkit = self._framework()
        store = eventkit.EKEventStore.alloc().init()

        def on_complete(granted, error):
            _ = store  # Keep the store alive until EventKit invokes its callback.
            completion(bool(granted), str(error) if error is not None else None)

        if self._major_version() >= 14:
            method = (
                store.requestFullAccessToEventsWithCompletion_
                if entity == "events"
                else store.requestFullAccessToRemindersWithCompletion_
            )
            method(on_complete)
        else:
            entity_type = eventkit.EKEntityTypeEvent if entity == "events" else eventkit.EKEntityTypeReminder
            store.requestAccessToEntityType_completion_(entity_type, on_complete)


class EvaEventKitReadUnavailableError(RuntimeError):
    pass


class EvaEventKitConnector:
    descriptor = ConnectorDescriptor(
        id="eva",
        display_name="Eva via Apple",
        capabilities=(
            ConnectorCapability(
                id="tasks.read",
                access=ConnectorAccess.READ,
                execution=ConnectorExecution.DIRECT,
            ),
            ConnectorCapability(
                id="events.read",
                access=ConnectorAccess.READ,
                execution=ConnectorExecution.DIRECT,
            ),
        ),
    )

    def __init__(
        self,
        *,
        platform_name: PlatformName | None = None,
        framework_probe: EventKitFrameworkProbe | None = None,
        authorization_bridge: EventKitAuthorizationBridge | None = None,
    ) -> None:
        self._platform_name = platform_name or get_platform_name()
        self._framework_probe = framework_probe or PythonEventKitFrameworkProbe()
        self._authorization_bridge = authorization_bridge or PythonEventKitAuthorizationBridge()

    def inspect_readiness(self) -> ConnectorReadiness:
        if self._platform_name != "macos":
            return ConnectorReadiness(
                connector_id=self.descriptor.id,
                availability=ConnectorAvailability.UNAVAILABLE,
                setup=ConnectorSetup.NOT_REQUIRED,
                permission=ConnectorPermission.NOT_SUPPORTED,
                health=ConnectorHealth.UNAVAILABLE,
                detail="EventKit is available only on macOS.",
            )

        if not self._framework_probe.is_available():
            return ConnectorReadiness(
                connector_id=self.descriptor.id,
                availability=ConnectorAvailability.UNAVAILABLE,
                setup=ConnectorSetup.NOT_CONFIGURED,
                permission=ConnectorPermission.NOT_SUPPORTED,
                health=ConnectorHealth.UNAVAILABLE,
                detail="The PyObjC EventKit bridge is not installed.",
            )

        try:
            statuses = {
                entity: self._authorization_bridge.status(entity)
                for entity in ("events", "reminders")
            }
        except Exception:
            statuses = {"events": ConnectorPermission.UNKNOWN, "reminders": ConnectorPermission.UNKNOWN}

        if ConnectorPermission.RESTRICTED in statuses.values():
            permission = ConnectorPermission.RESTRICTED
        elif ConnectorPermission.DENIED in statuses.values():
            permission = ConnectorPermission.DENIED
        elif ConnectorPermission.UNKNOWN in statuses.values():
            permission = ConnectorPermission.UNKNOWN
        elif ConnectorPermission.NOT_REQUESTED in statuses.values():
            permission = ConnectorPermission.NOT_REQUESTED
        else:
            permission = ConnectorPermission.GRANTED

        return ConnectorReadiness(
            connector_id=self.descriptor.id,
            availability=ConnectorAvailability.AVAILABLE,
            setup=ConnectorSetup.NOT_CONFIGURED,
            permission=permission,
            health=(ConnectorHealth.SETUP_REQUIRED if permission is ConnectorPermission.GRANTED else ConnectorHealth.PERMISSION_REQUIRED),
            detail=(
                "Choose Eva-synced lists and calendars, then grant EventKit access."
                if permission is ConnectorPermission.NOT_REQUESTED
                else f"EventKit access: events={statuses['events'].value}, reminders={statuses['reminders'].value}."
            ),
        )

    def request_permission(self, entity: EventKitEntity, completion: PermissionCompletion) -> bool:
        """Prompt for one entity only after an explicit caller action."""
        if entity not in ("events", "reminders"):
            raise ValueError("entity must be events or reminders")
        if self._platform_name != "macos" or not self._framework_probe.is_available():
            return False
        if self._authorization_bridge.status(entity) is not ConnectorPermission.NOT_REQUESTED:
            return False
        self._authorization_bridge.request(entity, completion)
        return True

    def read(
        self,
        cursor: ConnectorSyncCursor | None = None,
    ) -> ConnectorReadBatch:
        _ = cursor
        raise EvaEventKitReadUnavailableError(
            "EventKit reads are not enabled until connector setup, "
            "permission handling, and record normalization are implemented."
        )
