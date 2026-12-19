"""只用本地临时目录和子进程替身验证构建入口，不运行 Blender。"""

from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

# pytest.exe 独立启动时不一定带仓库根目录，明确导入 V15，避免同名旧脚本。
with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path]):
    from v15 import build


@pytest.fixture()
def sample(tmp_path, monkeypatch):
    base = tmp_path / "个人工程 有空格"
    base.mkdir()
    monkeypatch.chdir(tmp_path)
    exe = base / "工具 Blender.exe"
    exe.write_bytes(b"stub")
    m4 = base / "第十三版 M4"
    compact = base / "紧凑 02"
    out = base / "重建" / "第十五版 01"
    for folder, names in ((m4, build.M4_FILES), (compact, build.PLAN_FILES)):
        folder.mkdir()
        for name in names:
            path = folder / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(b"{}")
    (m4 / "v13/assets/materials").mkdir()
    (m4 / "textures").mkdir()
    args = [
        "--blender",
        str(exe),
        "--m4",
        str(m4.relative_to(tmp_path)),
        "--compact",
        str(compact),
        "--output",
        str(out.relative_to(tmp_path)),
    ]
    run = Mock()
    monkeypatch.setattr(build.subprocess, "run", run)
    return SimpleNamespace(out=out, exe=exe, m4=m4, compact=compact, args=args, run=run)


def _call_sequence(sample, monkeypatch, flags):
    executed = []
    original = build._run

    def run(step, out):
        assert out == sample.out
        if not executed:
            assert out.is_dir() and not list(out.iterdir())
        for name in step.outputs:
            target = out / name
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_bytes(b"stub")
        original(step, out)
        executed.append(step.title)

    monkeypatch.setattr(build, "_run", run)
    assert build.main(sample.args + flags) == 0
    assert sample.run.call_count == len(executed)
    commands = []
    for call in sample.run.call_args_list:
        argv = call.args[0]
        assert call.kwargs["check"] and call.kwargs["timeout"] > 0
        assert call.kwargs["cwd"] == build.ROOT
        assert call.kwargs["env"]["PYTHONUTF8"] == "1"
        assert not call.kwargs.get("shell")
        if argv[0] == sys.executable:
            assert argv[1] == "-B"
            script, args = argv[2], argv[3:]
            scene = []
        else:
            assert argv[:4] == [
                str(sample.exe),
                "-b",
                "--factory-startup",
                "--disable-autoexec",
            ]
            index = argv.index("-P")
            assert argv[index - 2 : index] == ["--python-exit-code", "3"]
            assert argv[index + 2] == "--"
            scene = argv[4 : index - 2]
            script, args = argv[index + 1], argv[index + 3 :]
        assert Path(script).is_file()
        commands.append((Path(script).relative_to(build.HERE).as_posix(), scene, args))
    return commands


def test_pipeline(sample, monkeypatch):
    out, m4 = str(sample.out), str(sample.m4)
    commands = _call_sequence(sample, monkeypatch, [])
    expected = [
        ("prepare.py", [], [m4, str(sample.compact), out]),
        ("catalog.py", [], [m4, out]),
    ]
    for script in ("base.py", "land.py"):
        for mode in ("walk", "city"):
            expected.append((script, [], [m4, out, mode]))
    for mode in ("walk", "city"):
        base = str(sample.out / f"shiganshina-base-{mode}.blend")
        expected.append(("compose.py", [base], [out, mode]))
    for mode in ("walk", "city"):
        scene = str(sample.out / f"shiganshina-{mode}.blend")
        expected.append(
            (
                "checks/inspect_scene.py",
                [scene],
                [out, str(sample.out / f"check-{mode}.json")],
            )
        )
    exchange = [str(sample.out / "scenery.blend"), str(sample.out / "exchange")]
    expected.extend(
        [
            ("probe_route.py", [], [out]),
            ("exchange/export.py", [], exchange),
            ("exchange/export.py", [], [*exchange, "--verify-only"]),
            ("atlas/chart.py", [], [out]),
            ("exchange/oak.py", [], [out]),
            (
                "exchange/oak.py",
                [str(sample.out / "hill-oak-v15.blend")],
                [out, "--verify-only", str(sample.out / "oak.json")],
            ),
        ]
    )
    assert commands == expected


@pytest.mark.parametrize(
    "flags", [["--render"], ["--benchmark"], ["--render", "--benchmark"]]
)
def test_opt_in(sample, monkeypatch, flags):
    tail = _call_sequence(sample, monkeypatch, flags)[16:]
    expected = []
    if "--render" in flags:
        scene = [str(sample.out / "shiganshina-city.blend")]
        params = [str(sample.m4), str(sample.out)]
        expected.append(
            ("expose.py", scene, [*params, "final", "Tree", "Oaks", "Mill", "Bird"])
        )
        expected.append(
            (
                "expose.py",
                scene,
                [
                    *params,
                    "review",
                    "Highland",
                    "Harvest",
                    "Crest",
                    "Farm",
                    "Vale",
                    "MillClose",
                    "LongRoad",
                    "Dawn",
                    "G1",
                    "G2",
                    "Evening",
                    "City",
                    "Rose",
                ],
            )
        )
        expected.append(("gallery/album.py", [], [str(sample.out)]))
    if "--benchmark" in flags:
        expected.append(("performance/run.py", [], [str(sample.exe), str(sample.out)]))
        expected.append(
            ("performance/measure.py", [], [str(sample.exe), str(sample.out)])
        )
    assert tail == expected


@pytest.mark.parametrize(
    "bad",
    [
        "empty",
        "used",
        "inside",
        "blender",
        "compact",
        "m4",
        "textures",
        "typo",
        "missing",
    ],
)
def test_refuse_invalid_input(sample, bad):
    args = sample.args.copy()
    if bad in {"empty", "used"}:
        sample.out.mkdir(parents=True)
        if bad == "used":
            (sample.out / "plan.json").write_bytes(b"keep")
    elif bad == "inside":
        args[-1] = str(sample.m4 / "out")
    elif bad == "blender":
        args[1] = str(sample.exe.parent)
    elif bad == "m4":
        (sample.m4 / "navigation.json").unlink()
    elif bad == "compact":
        (sample.compact / "plan.json").unlink()
    elif bad == "textures":
        (sample.m4 / "textures").rmdir()
    elif bad == "typo":
        args.append("--rend")
    elif bad == "missing":
        args = args[:-2]
    with pytest.raises(SystemExit) as error:
        build.main(args)
    assert error.value.code == 2
    sample.run.assert_not_called()
    if bad == "used":
        assert (sample.out / "plan.json").read_bytes() == b"keep"
    elif bad != "empty":
        assert not sample.out.exists() and not (sample.m4 / "out").exists()


@pytest.mark.parametrize(
    "failure",
    [
        None,
        subprocess.TimeoutExpired("stub", 2),
        subprocess.CalledProcessError(3, "stub"),
    ],
)
def test_failure_stops_and_retry_needs_new_path(sample, failure, capsys):
    sample.run.side_effect = failure
    assert build.main(sample.args) == 1
    output = capsys.readouterr()
    assert "V15_BUILD_OK" not in output.out and "准备地块" in output.err
    assert sample.out.is_dir()
    with pytest.raises(SystemExit):
        build.main(sample.args)
    sample.run.assert_called_once()
