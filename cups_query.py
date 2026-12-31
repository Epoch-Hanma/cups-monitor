"""Read-only CUPS query process. Its parent enforces a wall-clock timeout."""
import json
import sys
import time
from urllib.parse import unquote, urlsplit

PRINTER_ATTRS = ["printer-state", "printer-state-reasons",
                 "printer-state-message", "printer-is-accepting-jobs",
                 "queued-job-count"]
JOB_ATTRS = ["job-id", "job-name", "job-state", "job-printer-uri",
             "job-originating-user-name", "job-impressions",
             "job-impressions-completed", "job-state-reasons"]


def number(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def reasons(value):
    if isinstance(value, str):
        value = [value]
    return [str(v) for v in (value or []) if v and v != "none"]


def read_snapshot(cups, host, port, selected="", show_details=True, connection="tls"):
    if connection == "local":
        # A filesystem Unix socket cannot be redirected to a remote TCP host.
        from settings import SOCKET
        cups.setServer(SOCKET)
        cups.setEncryption(cups.HTTP_ENCRYPT_NEVER)
    elif connection == "tls":
        cups.setServer(host)
        cups.setPort(port)
        cups.setEncryption(cups.HTTP_ENCRYPT_ALWAYS)
    else:
        raise ValueError("Invalid CUPS connection mode")
    # Do not block waiting for interactive authentication.
    if hasattr(cups, "setPasswordCB"):
        cups.setPasswordCB(lambda prompt: None)
    conn = cups.Connection()
    printers = []
    discovered = conn.getPrinters()
    for name, basic in sorted(discovered.items()):
        if selected and name != selected:
            continue
        info = dict(basic)
        try:
            info.update(conn.getPrinterAttributes(name=name,
                        requested_attributes=PRINTER_ATTRS))
        except Exception:
            # Enumeration is still useful if detailed attributes are restricted.
            pass
        accepting = info.get("printer-is-accepting-jobs")
        printers.append({
            "name": name, "state": number(info.get("printer-state")),
            "reasons": reasons(info.get("printer-state-reasons")),
            "message": str(info.get("printer-state-message") or ""),
            "accepting": accepting if isinstance(accepting, bool) else None,
            "count": number(info.get("queued-job-count")),
        })
    jobs, queue_error = [], None
    try:
        raw = conn.getJobs(which_jobs="not-completed", my_jobs=False,
                           requested_attributes=JOB_ATTRS)
        for jid, info in raw.items():
            uri = str(info.get("job-printer-uri") or "")
            queue = unquote(urlsplit(uri).path.rstrip("/").split("/")[-1])
            if selected and not queue:
                raise ValueError("Cannot identify job printer; remove printer filter or check permissions")
            if selected and queue != selected:
                continue
            jobs.append({
                "id": int(jid), "printer": queue,
                "name": str(info.get("job-name") or "") if show_details else "",
                "owner": str(info.get("job-originating-user-name") or "") if show_details else "",
                "state": number(info.get("job-state")),
                "pages": number(info.get("job-impressions")),
                "done": number(info.get("job-impressions-completed")),
                "reasons": reasons(info.get("job-state-reasons")),
            })
        jobs.sort(key=lambda x: (x["state"] != 5, x["id"]))
    except Exception as exc:
        jobs = []
        queue_error = str(exc)[:180] or type(exc).__name__
    return {"connected": True, "printers": printers, "available_printers": sorted(discovered), "jobs": jobs,
            "queue_error": queue_error, "error": None, "timestamp": time.time()}


def main():
    try:
        import cups
        host, port, printer, show_details = sys.argv[1:5]
        connection = sys.argv[5] if len(sys.argv) > 5 else "tls"
        data = read_snapshot(cups, host, int(port), printer, show_details == "1", connection)
    except Exception as exc:
        data = {"connected": False, "printers": [], "jobs": [],
                "queue_error": None, "error": str(exc)[:180] or type(exc).__name__,
                "timestamp": None}
    print(json.dumps(data, ensure_ascii=True))


if __name__ == "__main__":
    main()
