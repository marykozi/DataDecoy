from datadecoy.cli import main


def test_cli_runs_and_prints_seed(mixed_csv, tmp_path, capsys):
    assert main(["synth", str(mixed_csv), "-o", str(tmp_path / "o.csv"), "--seed", "9"]) == 0
    out = capsys.readouterr().out
    assert "seed 9" in out
    assert "WARNING: copied unchanged" in out


def test_cli_config_file_and_flag_override(mixed_csv, tmp_path, capsys):
    cfg = tmp_path / "settings.toml"
    cfg.write_text('seed = 3\nroughness = "rough"\n')
    assert main(["synth", str(mixed_csv), "-o", str(tmp_path / "o.csv"), "--config", str(cfg), "--seed", "4"]) == 0
    out = capsys.readouterr().out
    assert "seed 4" in out
    assert "roughness rough" in out


def test_cli_errors_exit_nonzero(mixed_csv, tmp_path, capsys):
    assert main(["synth", str(mixed_csv), "-o", str(mixed_csv)]) == 1
    cfg = tmp_path / "bad.toml"
    cfg.write_text("colour = 1\n")
    assert main(["synth", str(mixed_csv), "-o", str(tmp_path / "o.csv"), "--config", str(cfg)]) == 1
    assert "Unknown settings" in capsys.readouterr().err
