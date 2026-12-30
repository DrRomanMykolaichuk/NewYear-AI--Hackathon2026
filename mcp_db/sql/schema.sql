-- S2: catalog and immutable initial run snapshots.
CREATE TABLE IF NOT EXISTS scenarios (
    id text PRIMARY KEY,
    title text NOT NULL,
    event text NOT NULL,
    budget integer NOT NULL CHECK (budget >= 0)
);
CREATE TABLE IF NOT EXISTS windows (
    scenario_id text REFERENCES scenarios(id),
    number integer CHECK (number > 0),
    PRIMARY KEY (scenario_id, number)
);
CREATE TABLE IF NOT EXISTS staff (
    scenario_id text REFERENCES scenarios(id),
    id text,
    name text NOT NULL,
    position integer NOT NULL CHECK (position >= 0),
    PRIMARY KEY (scenario_id, id),
    UNIQUE (scenario_id, position)
);
CREATE TABLE IF NOT EXISTS capacity (
    scenario_id text,
    staff_id text,
    "window" integer,
    hours integer NOT NULL CHECK (hours >= 0),
    PRIMARY KEY (scenario_id, staff_id, "window"),
    FOREIGN KEY (scenario_id, staff_id) REFERENCES staff(scenario_id, id),
    FOREIGN KEY (scenario_id, "window") REFERENCES windows(scenario_id, number)
);
CREATE TABLE IF NOT EXISTS tasks (
    scenario_id text REFERENCES scenarios(id),
    id text,
    title text NOT NULL,
    area text NOT NULL CHECK (area IN ('teaching','research','mentoring')),
    hours integer NOT NULL CHECK (hours > 0),
    cost integer NOT NULL CHECK (cost >= 0),
    due integer NOT NULL,
    priority boolean NOT NULL,
    position integer NOT NULL CHECK (position >= 0),
    PRIMARY KEY (scenario_id, id),
    UNIQUE (scenario_id, position),
    FOREIGN KEY (scenario_id, due) REFERENCES windows(scenario_id, number)
);
CREATE TABLE IF NOT EXISTS eligibility (
    scenario_id text,
    task_id text,
    staff_id text,
    candidate_order integer NOT NULL CHECK (candidate_order >= 0),
    PRIMARY KEY (scenario_id, task_id, staff_id),
    UNIQUE (scenario_id, task_id, candidate_order),
    FOREIGN KEY (scenario_id, task_id) REFERENCES tasks(scenario_id, id),
    FOREIGN KEY (scenario_id, staff_id) REFERENCES staff(scenario_id, id)
);
CREATE TABLE IF NOT EXISTS runs (
    run_id uuid PRIMARY KEY,
    scenario_snapshot jsonb NOT NULL CHECK (jsonb_typeof(scenario_snapshot) = 'object'),
    rules_version text NOT NULL CHECK (length(rules_version) > 0),
    revision integer NOT NULL DEFAULT 0 CHECK (revision >= 0),
    status text NOT NULL DEFAULT 'open' CHECK (status IN ('open','approved')),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS plans (
    run_id uuid REFERENCES runs(run_id),
    plan_id text CHECK (plan_id IN ('A','B','C')),
    payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object' AND payload ? 'plan_id' AND payload->>'plan_id' IS NOT NULL AND payload->>'plan_id' = plan_id),
    PRIMARY KEY (run_id, plan_id)
);
CREATE TABLE IF NOT EXISTS dialogue (
    run_id uuid PRIMARY KEY REFERENCES runs(run_id),
    negotiation jsonb NOT NULL CHECK (jsonb_typeof(negotiation) = 'object'),
    working_plan jsonb,
    pending jsonb
);
-- Future sprint tables for turns, recommendations and decisions are deferred.
-- S2 only inserts runs and initial plans; later write operations must enforce
-- snapshot immutability and revision checks in transactions.

-- S3.2: additive migration for existing S2/S3.1 databases.
ALTER TABLE runs ADD COLUMN IF NOT EXISTS mode text NOT NULL DEFAULT 'standard'
    CHECK (mode IN ('standard','human_first'));
ALTER TABLE plans DROP CONSTRAINT IF EXISTS plans_plan_id_check;
ALTER TABLE plans ADD CONSTRAINT plans_plan_id_check CHECK (plan_id IN ('A','B','C','D'));

CREATE TABLE IF NOT EXISTS manual_drafts (
    run_id uuid PRIMARY KEY REFERENCES runs(run_id),
    draft_revision integer NOT NULL DEFAULT 0 CHECK (draft_revision >= 0),
    source text NOT NULL DEFAULT 'blank' CHECK (source IN ('blank','A','B')),
    assignments jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(assignments) = 'array'),
    fixed boolean NOT NULL DEFAULT false
);

-- Old runs retain standard mode and an empty private draft.
INSERT INTO manual_drafts (run_id)
SELECT run_id FROM runs
ON CONFLICT (run_id) DO NOTHING;

-- S4: private, ordered dialogue journal. Existing runs start with no turns.
CREATE TABLE IF NOT EXISTS turns (
    run_id uuid NOT NULL REFERENCES runs(run_id),
    turn_id text NOT NULL CHECK (length(btrim(turn_id)) > 0),
    revision integer NOT NULL CHECK (revision > 0),
    input jsonb NOT NULL CHECK (jsonb_typeof(input) = 'object'),
    dialogue_state jsonb NOT NULL CHECK (jsonb_typeof(dialogue_state) = 'object'),
    candidate jsonb CHECK (candidate IS NULL OR jsonb_typeof(candidate) = 'object'),
    PRIMARY KEY (run_id, turn_id),
    UNIQUE (run_id, revision)
);
CREATE TABLE IF NOT EXISTS messages (
    run_id uuid NOT NULL,
    seq integer NOT NULL CHECK (seq > 0),
    turn_id text NOT NULL,
    author text NOT NULL CHECK (author IN ('head','P1','P2','P3','P4','P5','coordinator')),
    recipient text NOT NULL CHECK (recipient IN ('all','head','P1','P2','P3','P4','P5')),
    text text NOT NULL CHECK (length(btrim(text)) > 0),
    created_at timestamptz NOT NULL,
    kind text NOT NULL CHECK (kind IN ('question','answer','proposal','counter','accept','reject','agreement','clarify','close')),
    offer_id text,
    PRIMARY KEY (run_id, seq),
    FOREIGN KEY (run_id, turn_id) REFERENCES turns(run_id, turn_id)
);
-- The application exposes this journal only through authorized dialogue tools.

-- S5: persistence for role-scoped recommendations and final decisions.
CREATE TABLE IF NOT EXISTS recommendations (
    run_id uuid NOT NULL REFERENCES runs(run_id),
    role text NOT NULL CHECK (role IN ('education','research')),
    plan_id text NOT NULL,
    reason text NOT NULL CHECK (reason = btrim(reason) AND char_length(reason) BETWEEN 1 AND 300),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, role),
    FOREIGN KEY (run_id, plan_id) REFERENCES plans(run_id, plan_id)
);
CREATE TABLE IF NOT EXISTS recommendation_history (
    run_id uuid NOT NULL REFERENCES runs(run_id),
    revision integer NOT NULL CHECK (revision > 0),
    role text NOT NULL CHECK (role IN ('education','research')),
    plan_id text NOT NULL,
    reason text NOT NULL CHECK (reason = btrim(reason) AND char_length(reason) BETWEEN 1 AND 300),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, revision),
    FOREIGN KEY (run_id, plan_id) REFERENCES plans(run_id, plan_id)
);
CREATE TABLE IF NOT EXISTS decisions (
    run_id uuid PRIMARY KEY REFERENCES runs(run_id),
    revision integer NOT NULL CHECK (revision > 0),
    plan_id text NOT NULL,
    reason text NOT NULL CHECK (reason = btrim(reason) AND char_length(reason) BETWEEN 1 AND 300),
    approved_by text NOT NULL CHECK (approved_by = 'head'),
    approved_at timestamptz NOT NULL DEFAULT now(),
    metrics jsonb NOT NULL CHECK (jsonb_typeof(metrics) = 'object'),
    FOREIGN KEY (run_id, plan_id) REFERENCES plans(run_id, plan_id)
);
-- Application transactions must enforce authenticated coordinator role,
-- visibility, open status and expected revision before any write.

-- S6.1: durable creation keys scoped to the authenticated actor.
CREATE TABLE IF NOT EXISTS run_creations (
    actor_ref text NOT NULL CHECK (length(btrim(actor_ref)) > 0),
    creation_id uuid NOT NULL,
    parameters jsonb NOT NULL CHECK (jsonb_typeof(parameters) = 'object'),
    run_id uuid NOT NULL UNIQUE REFERENCES runs(run_id),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (actor_ref, creation_id)
);

-- Legacy messages retain NULL (source not recorded).
ALTER TABLE messages ADD COLUMN IF NOT EXISTS source text
    CHECK (source IN ('rules','local_model','fallback'));

-- Private exercise assignments and exposure journal.
CREATE TABLE IF NOT EXISTS exercise_assignments (
    exercise_id uuid PRIMARY KEY,
    actor_ref text NOT NULL CHECK (length(btrim(actor_ref)) > 0),
    variant_id text NOT NULL,
    variant_version text NOT NULL,
    mode text NOT NULL CHECK (mode IN ('standard','human_first')),
    presentation_order integer NOT NULL CHECK (presentation_order > 0),
    prior_exposure text NOT NULL DEFAULT 'unknown'
        CHECK (prior_exposure IN ('none','known','unknown')),
    run_id uuid UNIQUE REFERENCES runs(run_id),
    UNIQUE (actor_ref, variant_id, variant_version)
);
CREATE TABLE IF NOT EXISTS exercise_exposures (
    exercise_id uuid NOT NULL REFERENCES exercise_assignments(exercise_id),
    stage text NOT NULL CHECK (stage IN ('conditions','plans_visible','manual_fixed')),
    recorded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (exercise_id, stage)
);

-- Private variant snapshots are provisioned by the instructor, never the public catalog.
CREATE TABLE IF NOT EXISTS exercise_variants (
    variant_id text NOT NULL,
    variant_version text NOT NULL,
    scenario_snapshot jsonb NOT NULL CHECK (jsonb_typeof(scenario_snapshot) = 'object'),
    PRIMARY KEY (variant_id, variant_version)
);

-- S6.2: immutable scoring profile; missing rows identify historical runs.
CREATE TABLE IF NOT EXISTS run_weights (
    run_id uuid PRIMARY KEY REFERENCES runs(run_id),
    formula_version text NOT NULL CHECK (formula_version = 'score-v1'),
    weights jsonb NOT NULL CHECK (
        jsonb_typeof(weights) = 'object'
        AND weights ?& ARRAY['ontime','coverage','reserve','balance']
        AND weights - ARRAY['ontime','coverage','reserve','balance'] = '{}'::jsonb
        AND jsonb_typeof(weights->'ontime') = 'number'
        AND jsonb_typeof(weights->'coverage') = 'number'
        AND jsonb_typeof(weights->'reserve') = 'number'
        AND jsonb_typeof(weights->'balance') = 'number'
        AND (weights->>'ontime')::numeric >= 0
        AND (weights->>'coverage')::numeric >= 0
        AND (weights->>'reserve')::numeric >= 0
        AND (weights->>'balance')::numeric >= 0
        AND (weights->>'ontime')::numeric + (weights->>'coverage')::numeric
          + (weights->>'reserve')::numeric + (weights->>'balance')::numeric > 0
    ),
    created_at timestamptz NOT NULL DEFAULT now()
);
-- Instructor-defined profiles are private and must not be overridden by clients.
ALTER TABLE exercise_assignments ADD COLUMN IF NOT EXISTS scoring_weights jsonb;
-- Applicability of criteria and assignment profile equality are checked by Store.

-- S6.3: one non-cumulative event per parent run.
CREATE TABLE IF NOT EXISTS run_events (
    parent_run_id uuid PRIMARY KEY REFERENCES runs(run_id),
    child_run_id uuid NOT NULL UNIQUE REFERENCES runs(run_id),
    event_code text NOT NULL CHECK (event_code IN
        ('alert','outage','absence','budget_cut','urgent_task')),
    event_version text NOT NULL CHECK (length(btrim(event_version)) > 0),
    changes jsonb NOT NULL CHECK (jsonb_typeof(changes) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (parent_run_id <> child_run_id)
);
-- Private instructor-selected event; never expose before application.
ALTER TABLE exercise_assignments ADD COLUMN IF NOT EXISTS planned_event text
    CHECK (planned_event IN ('alert','outage','absence','budget_cut','urgent_task'));
-- Store must lock the parent, reject chained events, enforce exercise ownership,
-- and persist the child, event link and run_creations key in one transaction.

-- Only public assignments at the time of the event. NULL means an older
-- installation without a verifiable baseline. Never invent a snapshot on read.
ALTER TABLE run_events ADD COLUMN IF NOT EXISTS baseline jsonb
    CHECK (jsonb_typeof(baseline) = 'object');

CREATE TABLE IF NOT EXISTS event_exposures (
    child_run_id uuid NOT NULL REFERENCES run_events(child_run_id),
    stage text NOT NULL CHECK (stage IN ('conditions','plans_visible','manual_fixed')),
    recorded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (child_run_id, stage)
);
