"""Slice 125 tests: MCP-shaped tool schema export (cloud-8 Item 2).

Shape only, honestly labelled. No MCP server/transport claim.
Base: feat HEAD b9b367f. main untouched.
"""
import copy
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"))

from jumi_runtime.tool_registry import (
    Param, ToolRegistryImpl, TypedTool, build_typed_registry,
    mcp_export_status, mcp_tools_export, validate_mcp_export,
)
from jumi_runtime.security import ToolSpec


def test_export_shape_and_honesty():
    reg = build_typed_registry()
    exp = mcp_tools_export(reg)
    assert set(exp.keys()) == {"tools"}
    names = [t["name"] for t in exp["tools"]]
    assert names == sorted(names)
    assert "word_count" in names
    wc = [t for t in exp["tools"] if t["name"] == "word_count"][0]
    assert wc["inputSchema"] == {
        "type": "object",
        "properties": {"text": {"type": "string", "description": "The text to count."}},
        "required": ["text"],
    }
    st = mcp_export_status()
    assert st["mcp_server"] is False
    assert st["transport"] == "none"
    assert st["shape_only"] is True


def test_validate_clean_export_passes():
    reg = build_typed_registry()
    assert validate_mcp_export(mcp_tools_export(reg), reg) == []
    assert reg.validate_mcp_export(reg.mcp_export()) == []


def test_validate_tampered_export_fails_closed():
    reg = build_typed_registry()
    exp = copy.deepcopy(mcp_tools_export(reg))
    exp["tools"][0]["description"] = "tampered"
    assert validate_mcp_export(exp, reg) != []
    exp2 = copy.deepcopy(mcp_tools_export(reg))
    exp2["tools"][0]["inputSchema"]["required"] = ["bogus"]
    assert validate_mcp_export(exp2, reg) != []
    exp3 = copy.deepcopy(mcp_tools_export(reg))
    exp3["tools"].pop()
    assert validate_mcp_export(exp3, reg) != []
    assert validate_mcp_export({"bogus": []}, reg) != []
    assert validate_mcp_export([], reg) != []


def test_unknown_param_type_fails_closed():
    reg = ToolRegistryImpl()
    reg.add(TypedTool(spec=ToolSpec("odd_tool", False, "odd"), params=(Param("x", "mystery_type", "x"),), handler=lambda x: x))
    try:
        mcp_tools_export(reg)
        raise AssertionError("should have raised")
    except ValueError as exc:
        assert "unknown_param_type" in str(exc)


def test_optional_params_not_required():
    reg = build_typed_registry()
    exp = mcp_tools_export(reg)
    fa = [t for t in exp["tools"] if t["name"] == "forbidden_action"][0]
    assert fa["inputSchema"]["required"] == []
    assert fa["inputSchema"]["properties"]["text"]["type"] == "string"
