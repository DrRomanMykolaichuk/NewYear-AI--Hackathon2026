"""Private exercise journal helpers; caller must enforce trusted actor binding."""

def record_exposure(cur, exercise_id, actor_ref, stage):
    """Record first exposure only, within the caller's transaction."""
    if stage not in ("conditions", "plans_visible", "manual_fixed"):
        raise ValueError("invalid stage")
    row = cur.execute(
        "SELECT exercise_id FROM exercise_assignments WHERE exercise_id=%s AND actor_ref=%s FOR UPDATE",
        (exercise_id, actor_ref),
    ).fetchone()
    if row is None:
        return False
    cur.execute(
        "INSERT INTO exercise_exposures (exercise_id,stage) VALUES (%s,%s) ON CONFLICT (exercise_id,stage) DO NOTHING",
        (exercise_id, stage),
    )
    return True


def lock_assignment(cur, exercise_id, actor_ref, variant_id, variant_version, mode):
    """Validate a private assignment before creating a run.

    Call in the creation transaction, after checking for an existing
    idempotency key. The row lock serializes distinct keys for one exercise.
    """
    row = cur.execute(
        """SELECT exercise_id, actor_ref, variant_id, variant_version, mode,
                  run_id, prior_exposure
           FROM exercise_assignments WHERE exercise_id=%s AND actor_ref=%s
           FOR UPDATE""",
        (exercise_id, actor_ref),
    ).fetchone()
    if row is None:
        return None, "not_found"
    if (row["variant_id"], row["variant_version"]) != (variant_id, variant_version):
        return None, "not_found"
    if row["mode"] != mode or row["run_id"] is not None:
        return None, "exercise_locked"
    return row, None


def bind_assignment(cur, exercise_id, actor_ref, run_id):
    """Bind exactly one run; caller must hold the assignment lock."""
    row = cur.execute(
        """UPDATE exercise_assignments SET run_id=%s
           WHERE exercise_id=%s AND actor_ref=%s AND run_id IS NULL
           RETURNING exercise_id""",
        (run_id, exercise_id, actor_ref),
    ).fetchone()
    if row is None:
        raise ValueError("exercise_locked")


def exercise_access(cur, run_id, actor_ref):
    """Ordinary runs retain shared access; assigned runs require owner binding."""
    row = cur.execute(
        """SELECT actor_ref FROM exercise_assignments WHERE run_id=%s
        UNION ALL SELECT a.actor_ref FROM exercise_assignments a
        JOIN run_events e ON e.parent_run_id=a.run_id WHERE e.child_run_id=%s""",
        (run_id,run_id),
    ).fetchone()
    return row is None or row["actor_ref"] == actor_ref
