from icarus.tasks import advance_dag_node_state, refresh_dag_node_readiness


def test_advance_dag_node_state_returns_new_snapshot_and_marks_target_complete():
    original = [
        {"id": "N1", "status": "ready"},
        {"id": "N2", "status": "blocked"},
    ]

    updated, all_done = advance_dag_node_state(original, "N1")

    assert updated == [
        {"id": "N1", "status": "completed"},
        {"id": "N2", "status": "blocked"},
    ]
    assert all_done is False
    assert original[0]["status"] == "ready"


def test_advance_dag_node_state_reports_completed_dag():
    updated, all_done = advance_dag_node_state(
        [{"id": "N1", "status": "completed"}], "N1"
    )

    assert updated == [{"id": "N1", "status": "completed"}]
    assert all_done is True


def test_advance_dag_node_state_preserves_existing_behavior_for_unknown_node():
    nodes = [{"id": "N1", "status": "completed"}]

    updated, all_done = advance_dag_node_state(nodes, "missing")

    assert updated == nodes
    assert all_done is True


def test_refresh_dag_node_readiness_marks_only_dependency_satisfied_nodes_ready():
    original = [
        {"id": "N1", "status": "completed", "depends_on": []},
        {"id": "N2", "status": "blocked", "depends_on": ["N1"]},
        {"id": "N3", "status": "ready", "depends_on": ["N2"]},
    ]

    updated, ready_ids = refresh_dag_node_readiness(original)

    assert [node["status"] for node in updated] == ["completed", "ready", "blocked"]
    assert ready_ids == ["N2"]
    assert original[1]["status"] == "blocked"


def test_refresh_dag_node_readiness_marks_root_nodes_ready():
    updated, ready_ids = refresh_dag_node_readiness(
        [{"id": "root", "status": "blocked", "depends_on": []}]
    )

    assert updated[0]["status"] == "ready"
    assert ready_ids == ["root"]


def test_refresh_dag_node_readiness_preserves_completed_nodes():
    updated, ready_ids = refresh_dag_node_readiness(
        [{"id": "done", "status": "completed", "depends_on": ["missing"]}]
    )

    assert updated == [{"id": "done", "status": "completed", "depends_on": ["missing"]}]
    assert ready_ids == []



def test_refresh_dag_node_readiness_fails_closed_for_malformed_dependencies():
    malformed_nodes = [
        {"id": "none", "status": "ready", "depends_on": None},
        {"id": "string", "status": "ready", "depends_on": "N1"},
        {"id": "non_string", "status": "ready", "depends_on": [1]},
        {"id": "missing", "status": "ready", "depends_on": ["unknown"]},
    ]

    updated, ready_ids = refresh_dag_node_readiness(malformed_nodes)

    assert [node["status"] for node in updated] == ["blocked"] * 4
    assert ready_ids == []
    assert [node["status"] for node in malformed_nodes] == ["ready"] * 4
