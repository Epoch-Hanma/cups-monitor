
def sample(state="idle"):
    # Fixed synthetic timestamp for repeatable example screens.
    now = 1704103200
    p = dict(name="HP_LaserJet_P2035", state=3, accepting=True,
             reasons=[], count=0, message="")
    s = dict(connected=True, printers=[p], jobs=[], queue_error=None,
             error=None, timestamp=now, last_good=now)
    if state == "printing":
        p.update(state=4, count=3)
        s["jobs"] = [
            dict(id=21, printer=p["name"], name="Quarterly report.pdf", owner="operator",
                 state=5, pages=12, done=4, reasons=[]),
            dict(id=22, printer=p["name"], name="Shipping labels.pdf", owner="guest",
                 state=3, pages=None, done=None, reasons=[]),
            dict(id=23, printer=p["name"], name="Form.pdf", owner="operator",
                 state=4, pages=None, done=None, reasons=[])]
    elif state == "error":
        p.update(state=5, accepting=False, reasons=["media-jam-error"])
    elif state == "offline":
        s.update(connected=False, printers=[], jobs=[], timestamp=None, error="Connection failed")
    return s


SYSTEM = dict(host="print-pi", ip="192.0.2.10", temp="42 C", ram="128/512 MiB", uptime="2d 14h 32m")
