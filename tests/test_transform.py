import pytest

from jobmarket.transform import dbt_env_from_url


def test_dbt_env_from_supabase_pooler_url():
    env = dbt_env_from_url(
        "postgresql://jobmarket_pipeline.abc:p%40ss@aws-0.pooler.supabase.com:5432/postgres"
        "?sslmode=require"
    )
    assert env == {
        "DBT_HOST": "aws-0.pooler.supabase.com",
        "DBT_PORT": "5432",
        "DBT_USER": "jobmarket_pipeline.abc",
        "DBT_PASSWORD": "p@ss",
        "DBT_DBNAME": "postgres",
        "DBT_SSLMODE": "require",
    }


def test_dbt_env_defaults_port_and_no_sslmode():
    env = dbt_env_from_url("postgresql://u:p@localhost/jobmarket")
    assert env["DBT_PORT"] == "5432"
    assert "DBT_SSLMODE" not in env


def test_dbt_env_rejects_other_schemes():
    with pytest.raises(ValueError):
        dbt_env_from_url("mysql://u:p@h/db")
