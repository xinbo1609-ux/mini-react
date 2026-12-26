import pytest
from pydantic import ValidationError

from mini_react.models import Message, ToolDef, ToolResult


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