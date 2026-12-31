from pathlib import Path

from mini_react.tools import create_default_registry


def test_registry_definitions_has_four_tools(tmp_path: Path):
    registry = create_default_registry(
        sandbox_dir=tmp_path,
        profile_path=tmp_path / "profile.json",
    )
    names = [tool.name for tool in registry.definitions()]
    assert names == ["calculator", "read_file", "get_weather", "remember_preference"]


def test_remember_preference_tool(tmp_path: Path):
    profile_path = tmp_path / "profile.json"
    registry = create_default_registry(sandbox_dir=tmp_path, profile_path=profile_path)
    out = registry.execute(
        "remember_preference",
        {"key": "输出格式", "value": "偏好表格输出"},
    )
    assert "偏好表格输出" in out
    assert "偏好表格输出" in profile_path.read_text(encoding="utf-8")


def test_registry_calculator_and_error_handling(tmp_path: Path):
    registry = create_default_registry(sandbox_dir=tmp_path)
    assert registry.execute("calculator", {"expression": "(12 + 8) * 3"}) == "60"
    err = registry.execute("calculator", {"expression": "1 / 0"})
    assert err.startswith("Error:")
    missing = registry.execute("calculator", {"wrong_key": "1+1"})
    assert missing.startswith("Error:")


def test_read_file_inside_sandbox_and_blocks_traversal(tmp_path: Path):
    secret = tmp_path / ".env"
    secret.write_text("SECRET=123", encoding="utf-8")

    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    (sandbox / "bill.txt").write_text("37 * 49", encoding="utf-8")

    registry = create_default_registry(sandbox_dir=sandbox)
    assert registry.execute("read_file", {"path": "bill.txt"}) == "37 * 49"

    escaped = registry.execute("read_file", {"path": "../.env"})
    assert "outside sandbox" in escaped

    abs_escaped = registry.execute("read_file", {"path": str(secret)})
    assert "outside sandbox" in abs_escaped

    not_found = registry.execute("read_file", {"path": "missing.txt"})
    assert "file not found" in not_found


def test_get_weather_and_unknown_tool(tmp_path: Path):
    registry = create_default_registry(sandbox_dir=tmp_path)
    assert "北京天气" in registry.execute("get_weather", {"city": "北京"})
    assert "模拟参考数据" in registry.execute("get_weather", {"city": "哈尔滨"})
    assert registry.execute("get_weather", {"city": "  "}).startswith("Error:")
    assert registry.execute("fly_to_moon", {}) == "Error: unknown tool 'fly_to_moon'"
