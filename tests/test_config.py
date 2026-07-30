from chembl.config import Settings


def test_from_env_uses_defaults(monkeypatch):
    for key in (
        "CHEMBL_S3_BUCKET",
        "CHEMBL_S3_PREFIX",
        "CHEMBL_FP_RADIUS",
        "CHEMBL_FP_NBITS",
        "CHEMBL_TOP_N",
        "CHEMBL_SIMILARITY_SCOPE",
    ):
        monkeypatch.delenv(key, raising=False)

    settings = Settings.from_env()

    assert settings.s3_bucket == "de-school-educational-data"
    assert settings.s3_prefix == "final_task/kezevadze_giorgi"
    assert settings.fingerprint_radius == 2
    assert settings.fingerprint_nbits == 2048
    assert settings.top_n == 10
    assert settings.similarity_scope == "sources_x_targets"


def test_from_env_reads_overrides(monkeypatch):
    monkeypatch.setenv("CHEMBL_S3_BUCKET", "my-bucket")
    monkeypatch.setenv("CHEMBL_FP_NBITS", "1024")

    settings = Settings.from_env()

    assert settings.s3_bucket == "my-bucket"
    assert settings.fingerprint_nbits == 1024
