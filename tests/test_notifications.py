from chembl.notifications import _format_failure


class _TI:
    dag_id = "chembl_bootstrap"
    task_id = "ingest_chembl_dump"


def test_format_failure_includes_dag_and_task():
    message = _format_failure({"task_instance": _TI(), "logical_date": "2026-07-30"})

    assert "chembl_bootstrap.ingest_chembl_dump" in message
    assert "2026-07-30" in message


def test_format_failure_tolerates_missing_context():
    message = _format_failure({})

    assert "unknown_dag.unknown_task" in message
