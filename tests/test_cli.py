from stock_selection.cli import main


def test_cli_table_output(capsys):
    exit_code = main(
        ["run", "--date", "2026-06-18", "--provider", "fixture", "--output", "table"]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "综合分" in captured.out
    assert "观察计划" in captured.out
    assert "买入" not in captured.out
    assert "卖出" not in captured.out
    assert "目标价" not in captured.out


def test_cli_json_output(capsys):
    exit_code = main(
        ["run", "--date", "2026-06-18", "--provider", "fixture", "--output", "json"]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert '"watch_plan"' in captured.out
