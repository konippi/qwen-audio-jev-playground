def test_the_installed_command_reports_usage_errors(cli):
    result = cli("--log-level", "loud")
    assert result.returncode == 2
    assert "loud" in result.stderr
