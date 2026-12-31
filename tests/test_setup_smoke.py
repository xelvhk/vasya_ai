import pytest

from scripts.smoke_smart_setup import check_host, interrupted_pull


@pytest.mark.parametrize("env", [{}, {"GITHUB_ACTIONS":"true", "SETUP_HOST":"self-hosted"}])
def test_local_machine_not_allowed(env):
    with pytest.raises(RuntimeError):
        check_host(env)


def test_cut_only_inside_real_transfer():
    assert not interrupted_pull(0, 0)
    assert not interrupted_pull(1000, 1000)
    assert not interrupted_pull(1024, 4096)
    assert interrupted_pull(64 * 1024**2, 1024**3)
