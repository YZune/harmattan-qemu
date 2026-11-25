"""Stable, nonempty Home observations before the unchanged startup gates."""
import time


def settle(observe, compare, validate, drain, timeout=20, quiet_seconds=5, *,
           prerequisite=None, startup_deadline=None):
    """Observe Home while waiting for an optional startup completion marker."""
    started = time.monotonic()
    previous, matches, samples, stable_since = None, 0, 0, started
    complete = prerequisite is None
    if not complete and startup_deadline is None:
        raise ValueError('a startup deadline is required while waiting for a prerequisite')
    deadline = started + timeout if complete else startup_deadline
    while time.monotonic() < deadline:
        if not complete and prerequisite():
            complete = True
            deadline = min(startup_deadline, time.monotonic() + timeout)
        current = observe()
        samples += 1
        try:
            validate(current)
        except ValueError:
            previous, matches = None, 0
        else:
            matches = matches + 1 if previous is not None and compare(previous, current) else 0
            if not matches:
                stable_since = time.monotonic()
            previous = current
            if complete and matches >= 2 and time.monotonic() - stable_since >= quiet_seconds:
                return {'samples': samples, 'seconds': round(time.monotonic() - started, 3),
                        'quiet_seconds': quiet_seconds,
                        'scope': 'stable nonempty Home including original scrollbar fade; not display FPS'}
        drain(.25)
    if not complete:
        raise TimeoutError('startup prerequisite did not finish while observing original Home')
    raise TimeoutError('original Home did not stay nonempty and unchanged for the required quiet period')
