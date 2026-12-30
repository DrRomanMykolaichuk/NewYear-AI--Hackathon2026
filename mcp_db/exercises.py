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
