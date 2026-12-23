"""USB sticks for backup and recipe, mounted through UDisks without being root (R-AMB-7).

Internal disks are never listed; UDisks would refuse them anyway to a normal user.
"""

from dataclasses import dataclass

from gi.repository import Gio, GLib

_NAME = "org.freedesktop.UDisks2"
_BLOCK, _FILESYSTEM, _DRIVE = f"{_NAME}.Block", f"{_NAME}.Filesystem", f"{_NAME}.Drive"
_TIMEOUT_MS = 30_000
_mounted_here: set[str] = set()  # D-Bus objects mounted by this program


@dataclass(frozen=True)
class Stick:
    path: str  # D-Bus object
    label: str
    size: int
    mount_point: str | None


def _call(path: str, interface: str, method: str, options: dict | None = None):
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    arguments = GLib.Variant("(a{sv})", (options,)) if options is not None else None
    reply = bus.call_sync(
        _NAME, path, interface, method, arguments, None, Gio.DBusCallFlags.NONE, _TIMEOUT_MS, None
    )
    return reply.unpack()


def _decode(value: list[int]) -> str:
    return bytes(value).rstrip(b"\0").decode("utf-8", "surrogateescape")


def available() -> bool:
    """Whether UDisks answers: on some systems it is not installed."""
    try:
        _call("/org/freedesktop/UDisks2", "org.freedesktop.DBus.Peer", "Ping")
    except GLib.Error:
        return False
    return True


def sticks() -> list[Stick]:
    objects = _call(
        "/org/freedesktop/UDisks2", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects"
    )[0]
    found = []
    for path, interfaces in sorted(objects.items()):
        block, filesystem = interfaces.get(_BLOCK), interfaces.get(_FILESYSTEM)
        if not block or filesystem is None or block["HintIgnore"] or block["ReadOnly"] or not block["Size"]:
            continue  # an empty reader has size 0
        drive = objects.get(block["Drive"], {}).get(_DRIVE, {})
        if drive.get("ConnectionBus") != "usb" and not drive.get("MediaRemovable"):
            continue
        mounts = [_decode(point) for point in filesystem["MountPoints"]]
        label = block["IdLabel"] or f"{drive.get('Vendor', '')} {drive.get('Model', '')}".strip()
        found.append(Stick(path, label or _decode(block["Device"]), block["Size"], next(iter(mounts), None)))
    return found


def mount(stick: Stick) -> str:
    """Return the folder where the stick is reachable. Raises OSError on failure."""
    if stick.mount_point:
        return stick.mount_point
    try:
        quiet = {"auth.no_user_interaction": GLib.Variant("b", True)}
        folder = _call(stick.path, _FILESYSTEM, "Mount", quiet)[0]
        _mounted_here.add(stick.path)
        return folder
    except GLib.Error as error:
        raise OSError(error.message) from None


def unmount(stick: Stick) -> None:
    try:
        _call(stick.path, _FILESYSTEM, "Unmount", {})
        _mounted_here.discard(stick.path)
    except GLib.Error as error:
        raise OSError(error.message) from None


def unmount_own() -> None:
    """At the end of a session, release the sticks mounted by the program and no others."""
    for path in list(_mounted_here):
        try:
            unmount(Stick(path, "", 0, None))
        except OSError:
            pass  # removed already, or still used by another program
