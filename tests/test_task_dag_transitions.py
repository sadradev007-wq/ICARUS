from icarus.tasks import advance_dag_node_state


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
