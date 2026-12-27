import pytest
from pydantic import ValidationError

from mini_react.models import Message, ToolCall, ToolDef, ToolResult, parse_tool_calls


# 1. 正常构造：合法数据应该能顺利创建并读取属性
def test_models_valid():
    msg = Message(role="user", content="你好")
    tool = ToolDef(name=" get_weather ", description="查询天气")
    res = ToolResult(tool_call_id="call_123", content="晴天")

    assert msg.role == "user"
    assert tool.name == "get_weather"  # 验证 strip() 确实把首尾空格清掉了
    assert tool.parameters == {}       # 验证默认空字典生效
    assert res.tool_call_id == "call_123"


# 2. 缺必填字段：ToolResult 不传 tool_call_id 必须报错
def test_missing_required_field_raises():
    with pytest.raises(ValidationError):
        ToolResult(content="缺少 id")


# 3. 类型错误：parameters 必须是个 dict，传数字 123 必须报错
def test_wrong_type_raises():
    with pytest.raises(ValidationError):
        ToolDef(name="calc", description="计算器", parameters=123)


# 4. 非法 role：role 只能是 system/user/assistant/tool，传 admin 必须报错
def test_invalid_role_raises():
    with pytest.raises(ValidationError):
        Message(role="admin", content="hello")


# 5. validator 触发：空名字或含特殊字符的工具名必须被自定义校验器拦下
def test_invalid_tool_name_raises():
    with pytest.raises(ValidationError):
        ToolDef(name="bad name!", description="名字里有空格和感叹号")

    with pytest.raises(ValidationError):
        ToolDef(name="   ", description="全是空格")

# 6. 正常解析大模型返回的 tool_calls（含 JSON 字符串 arguments）
def test_parse_tool_calls_valid():
    raw = [
        {
            "id": "call_001",
            "type": "function",
            "function": {
                "name": "calculator",
                "arguments": '{"expression": "37 * 49"}',
            },
        }
    ]
    calls = parse_tool_calls(raw)
    assert len(calls) == 1
    assert isinstance(calls[0], ToolCall)
    assert calls[0].id == "call_001"
    assert calls[0].name == "calculator"
    assert calls[0].arguments == {"expression": "37 * 49"}


# 7. 缺必填字段（id 为空或缺失）必须被 Pydantic 拦下
def test_parse_tool_calls_missing_field_raises():
    raw = [{"type": "function", "function": {"name": "calculator", "arguments": "{}"}}]
    with pytest.raises(ValidationError):
        parse_tool_calls(raw)


# 8. 模型吐出残缺的坏 JSON 字符串必须抛 ValueError
def test_parse_tool_calls_invalid_json_raises():
    raw = [
        {
            "id": "call_002",
            "type": "function",
            "function": {"name": "calculator", "arguments": "{bad json"},
        }
    ]
    with pytest.raises(ValueError):
        parse_tool_calls(raw)