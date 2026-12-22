from __future__ import annotations

import ast
import os
import re
from pathlib import Path
from typing import List, Optional
from code_explainer.explainer.base import BaseExplainer
from code_explainer.models import ExplainerScript, CodeSegment


LANGUAGE_EXTENSIONS = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".cpp": "cpp",
    ".c": "c",
    ".cs": "csharp",
    ".rb": "ruby",
    ".php": "php",
    ".html": "html",
    ".css": "css",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".sh": "bash",
}


def detect_language(file_path: Optional[Path]) -> str:
    """Detect programming language from file extension."""
    if not file_path:
        return "python"
    ext = file_path.suffix.lower()
    return LANGUAGE_EXTENSIONS.get(ext, "python")


class LocalExplainer(BaseExplainer):
    """
    Offline code analyzer and explanation generator.
    Uses AST parsing for Python and intelligent block chunking for other languages.
    Requires no external API keys.
    """

    def generate_script(
        self,
        source_code: str,
        file_path: Optional[Path] = None,
        target_duration: Optional[float] = None
    ) -> ExplainerScript:
        language = detect_language(file_path)
        file_name = file_path.name if file_path else "main"
        clean_code = source_code.strip()

        title = f"Understanding {file_name}"
        description = f"A beginner-friendly step-by-step walkthrough of {file_name} in {language.capitalize()}."

        if language == "python":
            try:
                tree = ast.parse(clean_code)
                docstring = ast.get_docstring(tree) or ""
                if docstring:
                    first = re.sub(r"^[#\s\d.]+", "", docstring.splitlines()[0]).strip()
                    if first and len(first) > 2:
                        title = first
                        description = f"An execution and comparative walkthrough of {first}."
                segments = self._explain_python_ast(clean_code, file_name, tree=tree)
            except Exception:
                segments = self._explain_generic_blocks(clean_code, file_name)
        else:
            segments = self._explain_generic_blocks(clean_code, file_name)

        if segments and segments[0].slide_type == "title" and segments[0].title:
            title = segments[0].title
        if segments and segments[0].slide_type == "title" and segments[0].narration:
            narration = segments[0].narration.strip()
            # Extract complete sentence(s) without truncating mid-word
            sentences = [s.strip() for s in narration.replace("\n", " ").split(".") if s.strip()]
            if sentences:
                description = sentences[0] + "."
                if len(description) < 90 and len(sentences) > 1:
                    description += " " + sentences[1] + "."
            else:
                description = narration[:180]

        return ExplainerScript(
            title=title,
            description=description,
            language=language,
            full_code=clean_code,
            segments=segments,
            target_duration=target_duration
        )

    def _is_main_guard(self, node: ast.AST) -> bool:
        """Check if an AST node is 'if __name__ == \"__main__\":'"""
        if isinstance(node, ast.If):
            test = node.test
            if isinstance(test, ast.Compare):
                left = getattr(test.left, "id", None)
                if left == "__name__":
                    for comp in test.comparators:
                        if isinstance(comp, ast.Constant) and comp.value == "__main__":
                            return True
        return False

    def _find_function_calls(self, node: ast.AST, known_func_names: set[str]) -> List[tuple[str, int]]:
        """Find calls to known functions inside a node, returning (func_name, lineno)."""
        calls: List[tuple[str, int]] = []
        for sub in ast.walk(node):
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name):
                if sub.func.id in known_func_names:
                    calls.append((sub.func.id, getattr(sub, "lineno", getattr(node, "lineno", 1))))
        return calls

    def _parse_code_sections(self, code: str) -> List[dict]:
        """Detect comment section headers, separator lines, and print banners."""
        lines = code.splitlines()
        total_lines = len(lines)
        sections: List[dict] = []
        i = 0
        while i < total_lines:
            line = lines[i].strip()
            is_sep = bool(re.match(r"^#\s*[-=]{4,}\s*$", line))
            m_sec = re.match(
                r"^#\s*(?:(part\s*\d+[^:\n]*|step\s*\d+[^:\n]*|takeaways?[^:\n]*|truth[^:\n]*|benchmark[^:\n]*|comparison[^:\n]*|components?\s*\d+[^:\n]*)|[-=]{3,}\s*(.+?)\s*[-=]{3,})",
                line,
                re.I
            )
            m_print = re.match(r'^print\s*\(\s*["\'](?:\\[nr]|[\r\n\s])*[-=]{3,}\s*(.*?)\s*[-=]{3,}', line, re.I)

            header_text = None
            notes = []
            start_line = i + 1

            if is_sep and i + 1 < total_lines:
                nxt = lines[i + 1].strip()
                if nxt.startswith("#") and not re.match(r"^#\s*[-=]{4,}\s*$", nxt):
                    header_text = nxt.lstrip("#").strip()
                    i += 1
                    while i + 1 < total_lines and lines[i + 1].strip().startswith("#"):
                        nxt2 = lines[i + 1].strip()
                        if re.match(r"^#\s*[-=]{4,}\s*$", nxt2):
                            i += 1
                            break
                        notes.append(nxt2.lstrip("#").strip())
                        i += 1
            elif m_sec:
                raw_hdr = m_sec.group(2) if m_sec.group(2) else m_sec.group(1)
                header_text = raw_hdr if raw_hdr else line.lstrip("#").strip()
                while i + 1 < total_lines and lines[i + 1].strip().startswith("#"):
                    nxt2 = lines[i + 1].strip()
                    if re.match(r"^#\s*[-=]{4,}\s*$", nxt2):
                        break
                    notes.append(nxt2.lstrip("#").strip())
                    i += 1
            elif m_print:
                header_text = m_print.group(1).strip()

            if header_text:
                cleaned = re.sub(r"^[-=\s]+|[-=\s]+$", "", header_text).strip()
                if len(cleaned) > 2 and cleaned not in ["-", "=", ""]:
                    sections.append({
                        "start_line": start_line,
                        "header": cleaned,
                        "notes": notes
                    })
            i += 1

        # Deduplicate headers that describe the exact same section
        filtered: List[dict] = []
        for s in sections:
            if filtered:
                prev = filtered[-1]
                prev_hdr = prev["header"].lower()
                curr_hdr = s["header"].lower()
                # Check if curr is just a print banner for the preceding comment section
                is_same_part = False
                for p_num in ["1", "2", "3"]:
                    if (f"part {p_num}" in prev_hdr or f"{p_num}." in prev_hdr) and (f"part {p_num}" in curr_hdr or f"{p_num}." in curr_hdr):
                        is_same_part = True
                        break
                if ("plain llm" in prev_hdr and "plain llm" in curr_hdr) or \
                   ("truth" in prev_hdr and "truth" in curr_hdr) or \
                   ("timeline" in prev_hdr and "timeline" in curr_hdr):
                    is_same_part = True
                
                if is_same_part or (abs(s["start_line"] - prev["start_line"]) <= 2 and prev_hdr == curr_hdr):
                    prev["notes"].extend(s["notes"])
                    continue
            filtered.append(s)

        return filtered

    def _parse_docstring_learning_goals(self, docstring: str) -> tuple[str, str, List[str]]:
        """Extract title/topic, objective summary, and key points from docstring."""
        if not docstring:
            return "", "", []
        lines = [l.strip() for l in docstring.splitlines()]

        title = ""
        for line in lines:
            if line and not line.startswith("Module") and not line.startswith("Read") and not line.startswith("Run"):
                clean = re.sub(r"^[#\s\d.]+", "", line).strip()
                if len(clean) > 2:
                    title = clean
                    break

        objective_lines = []
        key_points = []
        in_learn = False
        for line in lines:
            if re.search(r"what you'?ll learn|learning goals|objective|overview", line, re.I):
                in_learn = True
                continue
            if in_learn:
                if re.match(r"^(run|usage|note|prerequisites):", line, re.I):
                    break
                if line.startswith("-") or line.startswith("*") or line.startswith("•"):
                    key_points.append(line.lstrip("-*• ").strip())
                elif line:
                    objective_lines.append(line)

        objective_summary = " ".join(objective_lines).strip()
        return title, objective_summary, key_points

    def _extract_tools_info(self, tree: Optional[ast.AST], code: str) -> List[dict]:
        """Extract @tool functions with their names, labels, docs, arg names, start_line, end_line."""
        if tree is None:
            return []
        tools = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                is_tool = any(
                    (isinstance(dec, ast.Name) and dec.id == "tool") or
                    (isinstance(dec, ast.Call) and getattr(dec.func, "id", None) == "tool") or
                    (isinstance(dec, ast.Attribute) and dec.attr == "tool") or
                    (isinstance(dec, ast.Call) and getattr(dec.func, "attr", None) == "tool")
                    for dec in node.decorator_list
                )
                if is_tool:
                    doc = ast.get_docstring(node) or ""
                    args = [a.arg for a in node.args.args if a.arg != "self"]
                    tool_label = node.name
                    for dec in node.decorator_list:
                        if isinstance(dec, ast.Call) and dec.args and isinstance(dec.args[0], ast.Constant):
                            tool_label = str(dec.args[0].value)
                    tools.append({
                        "name": node.name,
                        "label": tool_label,
                        "doc": doc,
                        "args": args,
                        "start_line": node.lineno,
                        "end_line": getattr(node, "end_lineno", node.lineno)
                    })
        return tools

    def _extract_agents_info(self, tree: Optional[ast.AST], code: str) -> List[dict]:
        """Extract Agent(...) instantiations."""
        if tree is None:
            return []
        agents = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                call = node.value
                func_name = getattr(call.func, "id", "")
                if func_name == "Agent":
                    var_name = node.targets[0].id if isinstance(node.targets[0], ast.Name) else "agent"
                    kwargs = {kw.arg: kw.value for kw in call.keywords}
                    role = kwargs["role"].value if "role" in kwargs and isinstance(kwargs["role"], ast.Constant) else ""
                    goal = kwargs["goal"].value if "goal" in kwargs and isinstance(kwargs["goal"], ast.Constant) else ""
                    backstory = kwargs["backstory"].value if "backstory" in kwargs and isinstance(kwargs["backstory"], ast.Constant) else ""
                    agent_tools = []
                    if "tools" in kwargs and isinstance(kwargs["tools"], ast.List):
                        agent_tools = [elt.id for elt in kwargs["tools"].elts if isinstance(elt, ast.Name)]
                    settings = {}
                    for k, v in kwargs.items():
                        if k not in ["role", "goal", "backstory", "tools", "llm"]:
                            val = getattr(v, "value", str(v))
                            settings[k] = val
                    agents.append({
                        "var_name": var_name,
                        "role": role,
                        "goal": goal,
                        "backstory": backstory,
                        "tools": agent_tools,
                        "settings": settings,
                        "start_line": node.lineno,
                        "end_line": getattr(node, "end_lineno", node.lineno)
                    })
        return agents

    def _extract_events_info(self, tree: Optional[ast.AST], code: str) -> List[dict]:
        """Extract event listener functions e.g. @crewai_event_bus.on(Event)."""
        if tree is None:
            return []
        events = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in node.decorator_list:
                    if isinstance(dec, ast.Call):
                        dec_call = getattr(dec.func, "attr", "")
                        if dec_call == "on" and dec.args:
                            evt_arg = getattr(dec.args[0], "id", str(dec.args[0]))
                            events.append({
                                "handler": node.name,
                                "event": evt_arg,
                                "start_line": node.lineno,
                                "end_line": getattr(node, "end_lineno", node.lineno)
                            })
        return events

    def _extract_tasks_info(self, tree: Optional[ast.AST], code: str) -> List[dict]:
        """Extract Task(...) instantiations with name, description, expected_output, agent, context."""
        if tree is None:
            return []
        tasks = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                call = node.value
                func_name = getattr(call.func, "id", "")
                if func_name == "Task":
                    var_name = node.targets[0].id if isinstance(node.targets[0], ast.Name) else "task"
                    kwargs = {kw.arg: kw.value for kw in call.keywords}
                    name_val = kwargs.get("name")
                    name_str = name_val.value if isinstance(name_val, ast.Constant) else var_name
                    desc_val = kwargs.get("description")
                    desc_str = desc_val.value if isinstance(desc_val, ast.Constant) else ""
                    out_val = kwargs.get("expected_output")
                    out_str = out_val.value if isinstance(out_val, ast.Constant) else ""
                    agent_val = kwargs.get("agent")
                    agent_str = agent_val.id if isinstance(agent_val, ast.Name) else ""
                    ctx_val = kwargs.get("context")
                    ctx_list = []
                    if isinstance(ctx_val, ast.List):
                        ctx_list = [elt.id for elt in ctx_val.elts if isinstance(elt, ast.Name)]
                    tasks.append({
                        "var_name": var_name,
                        "name": name_str,
                        "description": desc_str,
                        "expected_output": out_str,
                        "agent": agent_str,
                        "context": ctx_list,
                        "start_line": node.lineno,
                        "end_line": getattr(node, "end_lineno", node.lineno)
                    })
        return tasks

    def _extract_crews_info(self, tree: Optional[ast.AST], code: str) -> List[dict]:
        """Extract Crew(...) instantiations."""
        if tree is None:
            return []
        crews = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                call = node.value
                func_name = getattr(call.func, "id", "")
                if func_name == "Crew":
                    var_name = node.targets[0].id if isinstance(node.targets[0], ast.Name) else "crew"
                    kwargs = {kw.arg: kw.value for kw in call.keywords}
                    process_str = ""
                    if "process" in kwargs:
                        proc = kwargs["process"]
                        if isinstance(proc, ast.Attribute):
                            process_str = f"{getattr(proc.value, 'id', '')}.{proc.attr}"
                    agents_list = []
                    if "agents" in kwargs and isinstance(kwargs["agents"], ast.List):
                        agents_list = [elt.id for elt in kwargs["agents"].elts if isinstance(elt, ast.Name)]
                    tasks_list = []
                    if "tasks" in kwargs and isinstance(kwargs["tasks"], ast.List):
                        tasks_list = [elt.id for elt in kwargs["tasks"].elts if isinstance(elt, ast.Name)]
                    crews.append({
                        "var_name": var_name,
                        "agents": agents_list,
                        "tasks": tasks_list,
                        "process": process_str,
                        "start_line": node.lineno,
                        "end_line": getattr(node, "end_lineno", node.lineno)
                    })
        return crews

    def _build_objective_segment(
        self,
        topic: str,
        docstring: str,
        is_comparison: bool,
        sections: Optional[List[dict]] = None,
        function_names: Optional[List[str]] = None,
        code: Optional[str] = None,
        tree: Optional[ast.AST] = None
    ) -> CodeSegment:
        """Create a dedicated Objective slide defining problem scope and goals dynamically."""
        doc_title, doc_obj, doc_points = self._parse_docstring_learning_goals(docstring)
        clean_topic = doc_title if doc_title else topic

        takeaway_notes = []
        if sections:
            for s in sections:
                if "takeaway" in s["header"].lower() or "comparison" in s["header"].lower():
                    takeaway_notes.extend(s.get("notes", []))

        code_str = code or ""
        lower_code = code_str.lower()
        tasks = self._extract_tasks_info(tree, code_str)
        is_sequential_crew = (
            len(tasks) >= 2 or
            "process.sequential" in lower_code or
            any(len(t.get("context", [])) > 0 for t in tasks) or
            ("sequential" in lower_code and ("crew" in lower_code or "agent" in lower_code))
        )
        has_event_bus = "event_bus" in lower_code or "llmcallstartedevent" in lower_code
        has_agent = "agent(" in lower_code or "crew(" in lower_code

        if doc_obj and len(doc_obj) > 20:
            title = f"Mission & Problem Scope: {clean_topic}"
            narration = doc_obj
            key_points = doc_points if doc_points else []
            if not key_points and takeaway_notes:
                key_points = [n.strip("-*• ") for n in takeaway_notes if len(n.strip("-*• ")) > 10][:4]
            if not key_points and is_sequential_crew:
                key_points = [
                    "Construct specialized agents with distinct roles, goals, and backstories.",
                    "Chain sequential tasks by passing previous task outputs forward via context=[...].",
                    "Execute the pipeline with Crew(process=Process.sequential).",
                    "Record TaskStartedEvent and TaskCompletedEvent to verify non-overlapping execution."
                ]
            elif not key_points and sections:
                key_points = [s["header"] for s in sections if "takeaway" not in s["header"].lower()][:4]
        elif is_sequential_crew:
            title = f"Mission & Architecture Scope: {clean_topic}"
            narration = (
                f"The objective of this script is to explore {clean_topic}. We construct a multi-agent assembly line "
                "where multiple specialized agents execute in strict sequential order. Each task waits for the previous task to complete, "
                "forwarding its output via the context parameter, while event bus listeners record timestamps to build an exact execution timeline."
            )
            key_points = [
                "Design specialized agents with focused roles (Researcher, Writer, Editor).",
                "Chain tasks sequentially by passing previous task outputs via the context parameter.",
                "Orchestrate execution with Crew(process=Process.sequential).",
                "Listen to TaskStartedEvent and TaskCompletedEvent to log timestamps and verify non-overlapping execution."
            ]
        elif is_comparison:
            title = f"Mission & Comparison Scope: {clean_topic}"
            narration = (
                f"The objective of this lesson is to examine {clean_topic}, contrasting how different paradigms "
                "behave when executed on identical challenge inputs."
            )
            if takeaway_notes:
                key_points = [n.strip("-*• ") for n in takeaway_notes if len(n.strip("-*• ")) > 10][:4]
            else:
                key_points = [
                    "Compare static parametric recall against dynamic reasoning and tool execution.",
                    "Trace caller invocation, parameter passing, and tool dispatch.",
                    "Verify execution output directly against deterministic ground truth in Python.",
                    "Understand operational advantages and trade-offs between approaches."
                ]
        elif (has_event_bus and has_agent and ("llmcallstartedevent" in lower_code or "where each component went" in lower_code or "hidden prompt" in lower_code or "component" in lower_code)):
            title = f"Mission & Problem Scope: {clean_topic}"
            narration = (
                f"The objective of this script is to explore {clean_topic}. We assemble an autonomous agent from "
                "its fundamental building blocks—LLM brain, tool hands, identity, and settings—and intercept the "
                "exact raw prompt compiled under the hood to see where each component ends up."
            )
            key_points = [
                "Understand the 4 core components: LLM (brain), identity, tools (hands), and settings (limits).",
                "Equip the agent with specialized tools and configure strict execution limits.",
                "Hook into the event bus using LLMCallStartedEvent to intercept the hidden prompt.",
                "Verify how role, goal, backstory, and tool schemas map to system instructions."
            ]
        elif function_names:
            func = function_names[0]
            title = f"Core Objective: Tracing {func}()"
            narration = (
                f"The objective of this script is to trace runtime execution for the '{func}()' function. "
                "We will examine caller invocation, parameter binding, state transitions during execution, "
                "and the final return value hand-off."
            )
            key_points = [
                f"Understand caller convention and parameter binding for '{func}()'.",
                "Observe loop conditions, branching decisions, and internal variable state.",
                "Trace how execution jumps between caller and callee scopes.",
                "Inspect the return value hand-off back to the top-level program."
            ]
        else:
            title = f"Program Objective: {clean_topic}"
            narration = (
                f"In this walkthrough of {clean_topic}, we trace the program's execution flow step by step, "
                "analyzing state changes, function interconnections, and runtime outputs."
            )
            key_points = [
                "Initialize environment and load required dependencies.",
                "Execute core logic statements in sequential runtime order.",
                "Evaluate intermediate state and conditional branching.",
                "Produce and verify the final execution results."
            ]

        if len(key_points) < 3:
            key_points.append("Understand how components orchestrate during execution.")

        return CodeSegment(
            id="seg_objective",
            title=title,
            narration=narration,
            slide_type="objective",
            execution_flow="Objective & Problem Scope",
            active_scope="Objective",
            flow_step="Objective",
            key_points=key_points
        )

    def _build_mermaid_diagram_segment(
        self,
        topic: str,
        is_comparison: bool,
        code: str,
        tree: Optional[ast.AST] = None,
        sections: Optional[List[dict]] = None,
        function_names: Optional[List[str]] = None
    ) -> CodeSegment:
        """Create a dedicated architecture and execution flow diagram slide using Mermaid.js."""
        lower_code = code.lower()
        tools = self._extract_tools_info(tree, code)
        agents = self._extract_agents_info(tree, code)
        events = self._extract_events_info(tree, code)
        tasks = self._extract_tasks_info(tree, code)

        is_sequential_crew = (
            len(tasks) >= 2 or
            "process.sequential" in lower_code or
            any(len(t.get("context", [])) > 0 for t in tasks) or
            ("sequential" in lower_code and len(agents) > 1)
        )
        has_event_bus = len(events) > 0 or "event_bus" in lower_code or "llmcallstartedevent" in lower_code
        has_agent = len(agents) > 0 or "agent(" in lower_code
        has_truth = any(w in lower_code for w in ["truth", "benchmark", "plain python", "real answer"])

        if is_sequential_crew:
            title = f"Architecture & Execution Flow: {topic}"
            narration = (
                f"This Mermaid diagram illustrates the sequential assembly line architecture for {topic}. "
                "Inputs enter the pipeline and pass through each specialized agent in sequence. "
                "Each task waits for the previous task to complete, forwarding its findings via the context parameter. "
                "Concurrently, event bus hooks record task start and completion timestamps, enabling an exact timeline verification."
            )
            agent_role_map = {a["var_name"]: a["role"] for a in agents}
            task_nodes = []
            connections = []
            for idx, t in enumerate(tasks, 1):
                role = agent_role_map.get(t["agent"], t["agent"].capitalize() if t["agent"] else f"Agent {idx}")
                task_name_clean = t["name"].replace('"', "'")
                out_clean = t["expected_output"].replace('"', "'") if t["expected_output"] else "Task Output"
                task_nodes.append(f'        T{idx}["Task {idx}: {task_name_clean}\\nAgent: {role}\\nOutput: {out_clean}"]')
                if t["context"]:
                    for ctx in t["context"]:
                        for p_idx, pt in enumerate(tasks, 1):
                            if pt["var_name"] == ctx or pt["name"] == ctx:
                                connections.append(f'        T{p_idx} -- "context=[{ctx}]" --> T{idx}')
                                break
                elif idx > 1:
                    connections.append(f'        T{idx-1} --> T{idx}')

            all_ts = " & ".join(f"T{i}" for i in range(1, len(tasks) + 1)) if tasks else "T1"
            input_val = "Input: 'the deep sea'" if "the deep sea" in lower_code else "User Inputs"
            t_last = f"T{len(tasks)}" if tasks else "T1"
            diagram_code = (
                "flowchart TD\n"
                "    subgraph Input [\"Inputs\"]\n"
                f"        Q[\"{input_val}\"]\n"
                "    end\n"
                "    subgraph Pipeline [\"Sequential Execution Assembly Line\"]\n"
                "        Q --> T1\n"
                + "\n".join(task_nodes) + "\n"
                + "\n".join(connections) + "\n"
                "    end\n"
                "    subgraph Telemetry [\"Telemetry & Event Bus\"]\n"
                f"        {all_ts} -. \"TaskStarted / TaskCompleted\" .-> EB[\"Event Bus Timeline Logger\"]\n"
                "        EB --> TL[\"ASCII Timeline: Sequential Proof\"]\n"
                "    end\n"
                "    subgraph Result [\"Pipeline Output\"]\n"
                f"        {t_last} --> Out[\"Final Output (.raw)\"]\n"
                "    end"
            )
        elif is_comparison and (has_agent or "agent" in lower_code):
            # Comparison between LLM, Agent, and Truth (e.g. llm_vs_agent.py)
            agent_role = agents[0]["role"] if agents and agents[0]["role"] else "Autonomous Agent"
            tool_labels = [t["label"] for t in tools] if tools else ["calculator", "todays_date", "days_between"]
            tools_str = ", ".join(tool_labels)
            title = f"Runtime Architecture & Call Graph: {topic}"
            narration = (
                f"Here is our complete runtime execution architecture for {topic}. "
                "Both approaches receive the identical challenge query. "
                "The standalone LLM relies solely on static weights and risks hallucinating dynamic data. "
                f"In contrast, the {agent_role} orchestrates an execution loop—dispatching tasks to its equipped tools "
                f"({tools_str}) before responding. "
                + ("Finally, deterministic Python logic computes the ground truth baseline for comparison." if has_truth else "Finally, the results are evaluated and verified.")
            )

            tool_nodes = []
            for idx, tl in enumerate(tool_labels, 1):
                tool_nodes.append(f"        T{idx}[\"Tool: {tl}\"]")
            tool_conns = " & ".join([f"T{i}" for i in range(1, len(tool_labels) + 1)]) + " --> Agent"

            truth_subgraph = ""
            if has_truth:
                truth_subgraph = (
                    "    subgraph Benchmark [\"3. Ground Truth Verification\"]\n"
                    "        Out1 & Out2 --> CMP[\"Empirical Comparison\"]\n"
                    "        Truth[\"Deterministic Python Baseline\"]\n"
                    "        Truth --> CMP\n"
                    "    end\n"
                )
            else:
                truth_subgraph = (
                    "    subgraph Benchmark [\"Evaluation\"]\n"
                    "        Out1 & Out2 --> CMP[\"Empirical Comparison\"]\n"
                    "    end\n"
                )

            diagram_code = (
                "flowchart TD\n"
                "    subgraph Input [\"User Task\"]\n"
                "        Q[\"Challenge Query\"]\n"
                "    end\n"
                "    subgraph PlainLLM [\"Approach 1: Standalone LLM\"]\n"
                "        Q --> LLM[\"LLM Parametric Memory\"]\n"
                "        LLM --> Out1[\"Static Output\"]\n"
                "    end\n"
                f"    subgraph AgentSystem [\"Approach 2: {agent_role}\"]\n"
                "        Q --> Agent[\"Agent Loop: think - act - observe\"]\n"
                "        Agent --> Tools{\"Tool Dispatcher\"}\n"
                + "\n".join(f"        Tools --> T{i}" for i in range(1, len(tool_labels) + 1)) + "\n"
                + "\n".join(tool_nodes) + "\n"
                + f"        {tool_conns}\n"
                "        Agent --> Out2[\"Tool-Verified Output\"]\n"
                "    end\n"
                + truth_subgraph
            )
        elif has_agent and (has_event_bus or "where each component went" in lower_code or "hidden prompt" in lower_code):
            # Agent Component & Prompt Inspection Workflow (e.g. components-of-agents.py)
            agent_role = agents[0]["role"] if agents and agents[0]["role"] else "Configured Agent"
            tool_name = tools[0]["label"] if tools else "find_recipe"
            title = f"Architecture & Component Flow: {topic}"
            narration = (
                f"Here is our runtime architecture and event interception flow for {topic}. "
                f"We assemble our {agent_role} agent from its 4 fundamental building blocks: the LLM brain, "
                f"tool hands ({tool_name}), identity specifications (role, goal, backstory), and operational settings. "
                "When the crew kicks off, an event listener on the event bus captures the raw prompt compiled under the hood, "
                "allowing us to verify exactly where role, goal, backstory, and tool schemas map into system instructions."
            )
            diagram_code = (
                "flowchart TD\n"
                "    subgraph Components [\"1. Agent Building Blocks\"]\n"
                "        C1[\"LLM: Brain (Model Client)\"]\n"
                f"        C2[\"Tools: Hands ({tool_name})\"]\n"
                f"        C3[\"Identity: {agent_role} (Role, Goal, Backstory)\"]\n"
                "        C4[\"Settings: Limits (max_iter, delegation)\"]\n"
                "    end\n"
                "    subgraph Runtime [\"2. Runtime & Event Bus Interception\"]\n"
                f"        C1 & C2 & C3 & C4 --> AgentNode[\"Agent: {agent_role}\"]\n"
                "        TaskNode[\"Task: User Request\"] --> CrewKick[\"Crew.kickoff()\"]\n"
                "        AgentNode --> CrewKick\n"
                "        CrewKick -. LLMCallStartedEvent .-> EventBus[\"Event Bus: capture_prompt()\"]\n"
                "        EventBus --> Intercept[\"Peek Hidden Raw Prompt\"]\n"
                "    end\n"
                "    subgraph Verification [\"3. Output & Verification\"]\n"
                "        CrewKick --> Result[\"Agent Final Answer\"]\n"
                "        Intercept --> Check[\"Verify Role, Goal, Backstory in System Prompt\"]\n"
                "    end"
            )
        elif is_comparison and sections:
            title = f"Architecture & Section Flow: {topic}"
            narration = (
                "This Mermaid diagram shows how the program stages are structured. "
                "Execution flows sequentially through setup, approach execution, verification, and comparison."
            )
            nodes = []
            for i, s in enumerate(sections[:5]):
                header_clean = s['header'].replace('"', "'")
                nodes.append(f"        S{i+1}[\"{i+1}. {header_clean}\"]")
            chain = " --> ".join([f"S{i+1}" for i in range(len(nodes))])
            diagram_code = (
                "flowchart TD\n"
                "    subgraph Pipeline [\"Execution Architecture\"]\n"
                + "\n".join(nodes) + "\n"
                + f"        {chain}\n"
                "    end"
            )
        elif function_names:
            func = function_names[0]
            title = f"Call Graph & Control Flow: {func}()"
            narration = (
                f"This Mermaid diagram outlines the call graph and execution logic for {func}. "
                "Execution starts in the main scope, invokes the function with input parameters, "
                "evaluates conditional branches, and hands the return value back to the caller."
            )
            diagram_code = (
                "flowchart TD\n"
                "    subgraph Caller [\"__main__ Execution\"]\n"
                f"        A[\"Caller Setup: Input Arguments\"] --> B[\"Invoke {func}()\"]\n"
                "    end\n"
                f"    subgraph Logic [\"{func} Function Logic\"]\n"
                "        B --> C[\"Bind Parameters & Initialize State\"]\n"
                "        C --> D{\"Evaluate Condition / Loop\"}\n"
                "        D -- Match / Base Case --> E[\"Compute Return Value\"]\n"
                "        D -- Continue --> F[\"Update State / Next Iteration\"]\n"
                "        F --> D\n"
                "    end\n"
                "    E --> G[\"Return Value Hand-off to Caller\"]\n"
            )
        else:
            title = f"Program Control Flow: {topic}"
            narration = (
                "Here is the high-level control flow diagram for this program, "
                "tracing execution from top-level entry down through statement evaluation."
            )
            diagram_code = (
                "flowchart TD\n"
                "    subgraph Program [\"Execution Pipeline\"]\n"
                "        A[\"Entry Point: Load & Initialize\"] --> B[\"Execute Statements & Logic\"]\n"
                "        B --> C[\"Evaluate Results & Output\"]\n"
                "    end"
            )

        return CodeSegment(
            id="seg_diagram",
            title=title,
            narration=narration,
            slide_type="diagram",
            diagram_code=diagram_code,
            execution_flow="Architecture ➔ Data Flow & Call Graph",
            active_scope="Architecture",
            flow_step="Architecture"
        )

    def _explain_script_semantic_sections(self, code: str, file_name: str, tree: ast.AST, sections: List[dict]) -> List[CodeSegment]:
        """Explain a multi-part educational script by following its semantic sections and comparative analysis."""
        lines = code.splitlines()
        total_lines = len(lines)

        docstring = ast.get_docstring(tree) or ""
        doc_lines = [l.strip() for l in docstring.splitlines() if l.strip()]

        main_topic = file_name.replace(".py", "").replace("_", " ").title()
        if doc_lines:
            first = re.sub(r"^[#\s\d.]+", "", doc_lines[0]).strip()
            if first and len(first) > 2:
                main_topic = first

        lower_code = code.lower()
        is_comparison = any(w in lower_code for w in [" vs ", " vs. ", "versus", "compare", "comparison", "difference", "benchmark", "truth", "part 1"])

        tools = self._extract_tools_info(tree, code)
        agents = self._extract_agents_info(tree, code)
        events = self._extract_events_info(tree, code)
        tasks = self._extract_tasks_info(tree, code)
        crews = self._extract_crews_info(tree, code)

        is_sequential_crew = (
            len(tasks) >= 2 or
            "process.sequential" in lower_code or
            any(len(t.get("context", [])) > 0 for t in tasks) or
            ("sequential" in lower_code and len(agents) > 1)
        )
        has_event_bus = len(events) > 0 or "event_bus" in lower_code or "llmcallstartedevent" in lower_code
        has_agent = len(agents) > 0 or "agent(" in lower_code

        segments: List[CodeSegment] = []

        # 1. Title Slide
        title_text = f"{main_topic}: Execution & Comparison Walkthrough" if is_comparison else f"Execution Walkthrough: {main_topic}"
        if is_comparison and ("llm" in lower_code and "agent" in lower_code):
            intro_narration = (
                "Welcome! In this lesson on LLMs versus Autonomous Agents, we explore the fundamental difference: "
                "a plain LLM can only answer from what it already knows, while an AI agent can decide to use tools, "
                "observe the results, and answer accurately. We will test both with the same challenge and compare them against ground truth."
            )
        elif is_sequential_crew:
            intro_narration = (
                f"Welcome! In this walkthrough of {main_topic}, we trace how multiple autonomous agents execute "
                "in a sequential assembly line. Each agent performs a specialized task, passing context forward to the next, "
                "while event listeners record exact timestamps to verify that tasks run in strict sequence without overlap."
            )
        elif has_event_bus and has_agent and ("llmcallstartedevent" in lower_code or "hidden prompt" in lower_code or "component" in lower_code):
            intro_narration = (
                f"Welcome! In this tutorial on {main_topic}, we assemble an autonomous agent from its fundamental building blocks: "
                "the LLM brain, tool hands, identity, and settings. We will trace the execution flow step by step and peek at the hidden "
                "prompt compiled under the hood."
            )
        else:
            intro_narration = (
                f"Welcome! In this walkthrough of {main_topic}, we trace runtime execution step by step, "
                "analyzing state changes, function interconnections, and code behavior."
            )

        segments.append(
            CodeSegment(
                id="seg_title",
                title=title_text,
                narration=intro_narration,
                highlight_lines=None,
                slide_type="title",
                execution_flow="Program Concept & Comparison Overview" if is_comparison else "Program Architecture & Flow",
                active_scope="Overview",
                flow_step="Overview"
            )
        )

        # 2. Objective Slide: Define the problem scope and pedagogical goals
        segments.append(
            self._build_objective_segment(
                topic=main_topic,
                docstring=docstring,
                is_comparison=is_comparison,
                sections=sections,
                code=code,
                tree=tree
            )
        )

        # 3. Mermaid Architecture Flow Diagram Slide: Visualize function interconnection and data flow
        segments.append(
            self._build_mermaid_diagram_segment(
                topic=main_topic,
                is_comparison=is_comparison,
                code=code,
                tree=tree,
                sections=sections
            )
        )

        # Imports slide if imports occur before first section
        imports = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
        first_sec_line = sections[0]["start_line"] if sections else total_lines
        if imports and imports[0].lineno < first_sec_line:
            imp_start = imports[0].lineno
            imp_end = max(getattr(n, "end_lineno", n.lineno) for n in imports)
            segments.append(
                CodeSegment(
                    id=f"seg_{len(segments)}",
                    title="Imports & Environment Setup",
                    narration="We begin by importing required libraries and configuring our execution environment.",
                    highlight_lines=f"{imp_start}-{imp_end}",
                    slide_type="code",
                    execution_flow="Setup -> Loading Dependencies",
                    active_scope="global",
                    flow_step="Dependencies"
                )
            )

        # Process each section
        for idx, s in enumerate(sections):
            start_line = s["start_line"]
            end_line = sections[idx + 1]["start_line"] - 1 if idx + 1 < len(sections) else total_lines

            while end_line > start_line and not lines[end_line - 1].strip():
                end_line -= 1

            header = s["header"]
            notes = s["notes"]

            sec_code = "\n".join(lines[start_line - 1:end_line])
            sec_lower = (header + " " + " ".join(notes) + " " + sec_code).lower()

            sec_tools = [t for t in tools if start_line <= t["start_line"] <= end_line]
            sec_agents = [a for a in agents if start_line <= a["start_line"] <= end_line]
            sec_events = [e for e in events if start_line <= e["start_line"] <= end_line]
            sec_has_kickoff = "kickoff" in sec_code
            sec_has_llm = "LLM(" in sec_code
            sec_has_truth = "truth" in header.lower() or "TRUTH" in sec_code or "plain python" in header.lower()
            sec_has_prompt_peek = "hidden prompt" in sec_code.lower() or "where each component went" in sec_code.lower() or ("system_text" in sec_code and "print(" in sec_code)
            sec_has_takeaways = "takeaway" in header.lower() or "takeaways" in sec_lower
            sec_has_plain_llm = "plain llm" in header.lower() or ("part 1" in header.lower() and "llm.call" in sec_code)

            # Scenario 0A: Event Telemetry / Timeline Recording
            is_timeline_telemetry = (
                "taskstartedevent" in sec_code.lower() or 
                "taskcompletedevent" in sec_code.lower() or 
                ("timeline" in sec_code.lower() and "perf_counter" in sec_code.lower()) or
                "record when each task starts and ends" in header.lower()
            )
            if is_timeline_telemetry:
                segments.append(
                    CodeSegment(
                        id=f"seg_{len(segments)}",
                        title="Event Telemetry: Recording Task Timelines",
                        narration=(
                            "To track when each agent executes, we initialize a timeline dictionary and attach listeners to the CrewAI event bus. "
                            "The task_started handler logs the start timestamp on TaskStartedEvent, and task_done logs the completion timestamp on TaskCompletedEvent."
                        ),
                        highlight_lines=f"{start_line}-{end_line}" if start_line != end_line else str(start_line),
                        slide_type="code",
                        execution_flow="Telemetry -> Hooking TaskStartedEvent & TaskCompletedEvent",
                        active_scope="crewai_event_bus",
                        flow_step="Event Telemetry"
                    )
                )
                continue

            # Scenario 0B: Multi-Agent Sequential Pipeline (Agents + Chained Tasks + Kickoff)
            sec_tasks = [t for t in tasks if start_line <= t["start_line"] <= end_line]
            if len(sec_agents) > 1 and (sec_tasks or sec_has_kickoff or "crew(" in sec_code.lower()):
                # 1. Specialized Agents
                a_start = min(a["start_line"] for a in sec_agents)
                a_end = max(a["end_line"] for a in sec_agents)
                roles = [a["role"] for a in sec_agents if a["role"]]
                roles_str = ", ".join(roles) if roles else "Specialized Agents"
                segments.append(
                    CodeSegment(
                        id=f"seg_{len(segments)}",
                        title=f"Defining Specialized Agents ({roles_str})",
                        narration=(
                            f"We define {len(sec_agents)} specialized agents: {roles_str}. "
                            "Giving each agent a focused role, clear goal, and distinct backstory ensures high quality and precision across the pipeline."
                        ),
                        highlight_lines=f"{max(start_line, a_start - 1)}-{a_end}",
                        slide_type="code",
                        execution_flow=f"Pipeline Setup -> Specialized Agents ({roles_str})",
                        active_scope="Agent",
                        flow_step="Agent Definition"
                    )
                )

                # 2. Sequential Tasks Chaining with context
                if sec_tasks:
                    t_start = min(t["start_line"] for t in sec_tasks)
                    t_end = max(t["end_line"] for t in sec_tasks)
                    task_names = [t["name"] for t in sec_tasks]
                    task_names_str = ", ".join(task_names)
                    segments.append(
                        CodeSegment(
                            id=f"seg_{len(segments)}",
                            title="Chaining Sequential Tasks with context=[...]",
                            narration=(
                                f"Next, we create the sequential tasks ({task_names_str}) and connect them like an assembly line. "
                                "Notice how later tasks use context=[earlier_task] to receive the preceding agent's output as their starting input."
                            ),
                            highlight_lines=f"{t_start}-{t_end}",
                            slide_type="code",
                            execution_flow="Pipeline Setup -> Chaining Tasks (context=[...])",
                            active_scope="Task",
                            flow_step="Task Chaining"
                        )
                    )

                # 3. Crew Orchestration & Kickoff
                kickoff_lines = [l_idx for l_idx in range(start_line, end_line + 1) if "Crew(" in lines[l_idx - 1] or "kickoff(" in lines[l_idx - 1] or "flush(" in lines[l_idx - 1] or ("time.perf_counter()" in lines[l_idx - 1] and l_idx > a_end)]
                if kickoff_lines:
                    k_start = min(kickoff_lines)
                    k_end = max(kickoff_lines)
                    segments.append(
                        CodeSegment(
                            id=f"seg_{len(segments)}",
                            title="Crew Orchestration: Sequential Kickoff",
                            narration=(
                                "We assemble the crew with our agents and tasks, setting Process.sequential to guarantee non-overlapping execution. "
                                "We reset the timer T0 and call crew.kickoff() with our input topic, then flush the event bus so all telemetry events are captured."
                            ),
                            highlight_lines=f"{k_start}-{k_end}",
                            slide_type="code",
                            execution_flow="Execution -> crew.kickoff(Process.sequential)",
                            active_scope="Crew",
                            flow_step="Crew Kickoff"
                        )
                    )
                continue

            # Scenario 0C: Execution Result (Final Article)
            if "final article" in header.lower() or ("result.raw" in sec_code and "timeline" not in header.lower() and "where" not in header.lower()):
                segments.append(
                    CodeSegment(
                        id=f"seg_{len(segments)}",
                        title="Execution Result: Final Article",
                        narration=(
                            "Once all three agents finish their tasks in sequence, the crew returns the final output. "
                            "Printing result.raw reveals the polished article produced by the editor based on the writer's draft and researcher's facts."
                        ),
                        highlight_lines=f"{start_line}-{end_line}" if start_line != end_line else str(start_line),
                        slide_type="code",
                        execution_flow="Result -> Display Final Article (result.raw)",
                        active_scope="result",
                        flow_step="Final Output"
                    )
                )
                continue

            # Scenario 0D: ASCII Gantt Timeline Verification
            if "timeline" in header.lower() or "draw the timeline" in header.lower() or "timeline.items()" in sec_code:
                segments.append(
                    CodeSegment(
                        id=f"seg_{len(segments)}",
                        title="Verifying Execution: ASCII Gantt Timeline",
                        narration=(
                            "We draw an ASCII Gantt chart to visualize the execution timeline. By mapping each task's start and end times "
                            "onto horizontal bars, we empirically prove that no bars overlap—each task strictly waited for the previous one to complete."
                        ),
                        highlight_lines=f"{start_line}-{end_line}" if start_line != end_line else str(start_line),
                        slide_type="code",
                        execution_flow="Verification -> ASCII Gantt Timeline Proof",
                        active_scope="timeline",
                        flow_step="Timeline Verification"
                    )
                )
                continue

            # Scenario A: Section combines Tools definition AND Agent Reasoning Loop (e.g. llm_vs_agent.py Part 2)
            if sec_tools and (sec_agents or sec_has_kickoff):
                tool_lines = []
                agent_lines = []
                found_agent = False
                for l_idx in range(start_line, end_line + 1):
                    cur_l = lines[l_idx - 1]
                    if re.match(r"^\w+\s*=\s*(?:Agent|Crew|Task)\b", cur_l) or ("print(" in cur_l and "agent" in cur_l.lower()):
                        found_agent = True
                    if found_agent:
                        agent_lines.append(l_idx)
                    else:
                        tool_lines.append(l_idx)

                tool_names_str = ", ".join(t["name"] for t in sec_tools)
                agent_name = sec_agents[0]["role"] if sec_agents and sec_agents[0]["role"] else "Autonomous Agent"

                if tool_lines:
                    t_start, t_end = min(tool_lines), max(tool_lines)
                    segments.append(
                        CodeSegment(
                            id=f"seg_{len(segments)}",
                            title=f"Part 2: Equipping Tools ({tool_names_str})",
                            narration=(
                                f"In Part 2, we build an autonomous agent. First, we equip it with specialized tools: {tool_names_str}. "
                                "These allow the agent to execute calculations and queries with exact precision rather than guessing."
                            ),
                            highlight_lines=f"{t_start}-{t_end}",
                            slide_type="code",
                            execution_flow=f"Agent Setup -> Equipping Specialized Tools ({tool_names_str})",
                            active_scope="tools",
                            flow_step="Tool Registration"
                        )
                    )
                if agent_lines:
                    a_start, a_end = min(agent_lines), max(agent_lines)
                    segments.append(
                        CodeSegment(
                            id=f"seg_{len(segments)}",
                            title=f"Part 2: Running the {agent_name} Reasoning Loop",
                            narration=(
                                f"We instantiate the {agent_name} agent with these tools and launch execution. "
                                "The agent enters an iterative loop: it thinks, decides which tool to invoke, observes the results, "
                                "and produces its verified answer."
                            ),
                            highlight_lines=f"{a_start}-{a_end}",
                            slide_type="code",
                            execution_flow="Agent Loop -> Think -> Act -> Observe -> Answer",
                            active_scope="CrewAI",
                            flow_step="Agent Execution"
                        )
                    )
                continue

            # Scenario B: Section defines Tools only (e.g. Component 2 in components-of-agents.py)
            if sec_tools and not sec_agents and not sec_has_kickoff:
                tool_names_str = ", ".join(t["name"] for t in sec_tools)
                tool_desc = sec_tools[0].get("doc", "").strip()
                segments.append(
                    CodeSegment(
                        id=f"seg_{len(segments)}",
                        title=header if "tool" in header.lower() else f"Tool Integration ({tool_names_str})",
                        narration=(
                            f"Here we equip our agent with a specialized tool: {tool_names_str}. "
                            + (f"Its purpose is to {tool_desc.lower()} " if tool_desc else "")
                            + "Decorated with @tool, this gives the agent hands to interact with external logic rather than relying on frozen weights."
                        ),
                        highlight_lines=f"{start_line}-{end_line}" if start_line != end_line else str(start_line),
                        slide_type="code",
                        execution_flow=f"Tool Setup -> {sec_tools[0]['name']}()",
                        active_scope=sec_tools[0]["name"],
                        flow_step="Tool Registration"
                    )
                )
                continue

            # Scenario C: Section defines LLM Brain only
            if sec_has_llm and not sec_agents and not sec_tools:
                segments.append(
                    CodeSegment(
                        id=f"seg_{len(segments)}",
                        title=header if "llm" in header.lower() else "The LLM Brain",
                        narration=(
                            "We configure our Large Language Model client. The LLM serves as the central brain, "
                            "handling natural language reasoning, instruction parsing, and synthesis."
                        ),
                        highlight_lines=f"{start_line}-{end_line}" if start_line != end_line else str(start_line),
                        slide_type="code",
                        execution_flow="Environment -> LLM Client Setup",
                        active_scope="llm",
                        flow_step="Model Client"
                    )
                )
                continue

            # Scenario D: Section defines Agent Identity & Settings
            if sec_agents and not sec_tools and not sec_has_kickoff:
                agent = sec_agents[0]
                role = agent["role"] or "Autonomous Agent"
                segments.append(
                    CodeSegment(
                        id=f"seg_{len(segments)}",
                        title=header if "identity" in header.lower() or "agent" in header.lower() else f"Agent Configuration: {role}",
                        narration=(
                            f"We instantiate the '{role}' agent. An agent's identity is defined by its role, its goal, and its backstory. "
                            "We also configure operational constraints such as maximum iterations and delegation rules to ensure controlled execution."
                        ),
                        highlight_lines=f"{start_line}-{end_line}" if start_line != end_line else str(start_line),
                        slide_type="code",
                        execution_flow=f"Agent Configuration -> {role} Identity & Settings",
                        active_scope=agent["var_name"],
                        flow_step="Agent Definition"
                    )
                )
                continue

            # Scenario E: Section contains Event Interception & Kickoff
            if sec_events or (sec_has_kickoff and "captured" in sec_code):
                segments.append(
                    CodeSegment(
                        id=f"seg_{len(segments)}",
                        title="Event Interception & Crew Execution",
                        narration=(
                            "To inspect what happens behind the scenes, we register an event listener on the event bus for LLMCallStartedEvent. "
                            "When Crew.kickoff() runs, this hook intercepts the exact raw prompt messages compiled by the framework before they are sent to the model."
                        ),
                        highlight_lines=f"{start_line}-{end_line}" if start_line != end_line else str(start_line),
                        slide_type="code",
                        execution_flow="Task Execution -> Event Hook (LLMCallStartedEvent)",
                        active_scope="event_bus",
                        flow_step="Event Hook"
                    )
                )
                continue

            # Scenario F: Plain LLM Direct Call
            if sec_has_plain_llm:
                segments.append(
                    CodeSegment(
                        id=f"seg_{len(segments)}",
                        title="Part 1: Standalone LLM (Direct Call)",
                        narration=(
                            "In Part 1, we query the standalone LLM directly: one call, no tools, no loop. "
                            "Because it cannot check external tools and must compute internally, we observe how it performs on the challenge without verification."
                        ),
                        highlight_lines=f"{start_line}-{end_line}" if start_line != end_line else str(start_line),
                        slide_type="code",
                        execution_flow="Approach 1 -> Plain LLM (Direct Call)",
                        active_scope="llm",
                        flow_step="Direct LLM"
                    )
                )
                continue

            # Scenario G: Ground Truth Benchmark
            if sec_has_truth:
                segments.append(
                    CodeSegment(
                        id=f"seg_{len(segments)}",
                        title="Part 3: Ground Truth Benchmark (Plain Python)",
                        narration=(
                            "In Part 3, we compute the true values directly in plain Python. "
                            "This establishes the absolute ground truth baseline needed to verify and compare model performance."
                        ),
                        highlight_lines=f"{start_line}-{end_line}" if start_line != end_line else str(start_line),
                        slide_type="code",
                        execution_flow="Benchmark -> Plain Python Ground Truth",
                        active_scope="benchmark",
                        flow_step="Ground Truth"
                    )
                )
                continue

            # Scenario H: Prompt Inspection & Component Verification
            if sec_has_prompt_peek or "result" in header.lower():
                if "result" in header.lower() and "where" not in header.lower():
                    title = "Execution Result: Final Output"
                    narration = "The agent completes its execution loop and outputs its raw final response to the user's task."
                    flow = "Execution -> Agent Final Output"
                    scope = "result"
                    step = "Final Output"
                elif "hidden prompt" in header.lower() or "hidden prompt" in sec_code.lower():
                    title = "Peeking at the Hidden Raw Prompt"
                    narration = (
                        "We inspect the first raw message that CrewAI constructed and sent to the LLM, "
                        "revealing the underlying instructions and role definitions compiled behind the scenes."
                    )
                    flow = "Event Interception -> Inspect Hidden Prompt"
                    scope = "captured"
                    step = "Hidden Prompt"
                else:
                    title = "Where Each Component Went: Verification"
                    narration = (
                        "We inspect the intercepted prompt to verify where each component went: "
                        "confirming that role, goal, and backstory are formatted directly into the system instructions, "
                        "and the tool schema is provided as an available function."
                    )
                    flow = "Verification -> System Prompt & Tool Schema"
                    scope = "verification"
                    step = "Component Verification"

                segments.append(
                    CodeSegment(
                        id=f"seg_{len(segments)}",
                        title=title,
                        narration=narration,
                        highlight_lines=f"{start_line}-{end_line}" if start_line != end_line else str(start_line),
                        slide_type="code",
                        execution_flow=flow,
                        active_scope=scope,
                        flow_step=step
                    )
                )
                continue

            # Scenario I: Takeaways & Summary
            if sec_has_takeaways:
                clean_notes = [n.strip("- *•").strip() for n in notes if n.strip("- *•").strip()]
                if clean_notes:
                    notes_narr = " ".join(clean_notes)
                    if is_sequential_crew:
                        narr = f"Core Takeaways: {notes_narr}"
                        takeaway_title = "Key Takeaways: Sequential Multi-Agent Pipelines"
                    elif is_comparison:
                        narr = f"Core Takeaways: {notes_narr}. Comparing Section 1 against Section 3 shows why agents with tools are essential for dynamic workflows."
                        takeaway_title = "Key Takeaways & Conceptual Summary"
                    else:
                        narr = f"Core Takeaways: {notes_narr}"
                        takeaway_title = "Key Takeaways & Conceptual Summary"
                else:
                    narr = "To summarize our findings: we observe how the program's components interconnect and execute to produce reliable, verified results."
                    takeaway_title = "Key Takeaways & Conceptual Summary"
                segments.append(
                    CodeSegment(
                        id=f"seg_{len(segments)}",
                        title=takeaway_title,
                        narration=narr,
                        highlight_lines=f"{start_line}-{end_line}" if start_line != end_line else str(start_line),
                        slide_type="code",
                        execution_flow="Takeaways -> Key Insights",
                        active_scope="takeaways",
                        flow_step="Takeaways"
                    )
                )
                continue

            # Scenario J: General Fallback
            clean_notes = [n.strip("- *•").strip() for n in notes if n.strip("- *•").strip()]
            if clean_notes:
                narration = f"{header}: " + " ".join(clean_notes)
            elif "print(" in sec_code:
                narration = f"In this section ({header}), the program prints output results to inspect execution state."
            else:
                narration = f"In this section ({header}), the program executes the designated logic, advancing the workflow."

            segments.append(
                CodeSegment(
                    id=f"seg_{len(segments)}",
                    title=header,
                    narration=narration,
                    highlight_lines=f"{start_line}-{end_line}" if start_line != end_line else str(start_line),
                    slide_type="code",
                    execution_flow=f"Execution -> {header}",
                    active_scope="main",
                    flow_step="Execution Step"
                )
            )

        # Summary Slide
        if is_comparison:
            summary_lead = (
                f"In summary, we completed our walkthrough of {main_topic}. "
                "We observed how plain models differ from tool-augmented agents, and how execution loops transform AI into reliable problem solvers."
            )
        elif is_sequential_crew:
            summary_lead = (
                f"That completes our execution walkthrough of {main_topic}! "
                "We examined how multiple specialized agents collaborate in a sequential assembly line, "
                "forwarding context across tasks and proving non-overlapping execution with an empirical timeline."
            )
        elif has_event_bus or "component" in main_topic.lower():
            summary_lead = (
                f"That completes our execution walkthrough of {main_topic}! "
                "We assembled an agent from its core building blocks—LLM brain, tool hands, identity, and settings—and proved how they are compiled into the system prompt."
            )
        else:
            summary_lead = (
                f"That completes our execution walkthrough of {main_topic}! "
                "We stepped through each phase of execution to understand how the components work together."
            )

        segments.append(
            CodeSegment(
                id="seg_summary",
                title="Summary & Core Takeaway",
                narration=summary_lead,
                highlight_lines=None,
                slide_type="summary",
                execution_flow="Execution Complete",
                active_scope="Complete",
                flow_step="Summary"
            )
        )

        return segments

    def _explain_python_ast(self, code: str, file_name: str, tree: Optional[ast.AST] = None) -> List[CodeSegment]:
        if tree is None:
            tree = ast.parse(code)

        # Check if the code has semantic sections / comparative tutorial structure
        sections = self._parse_code_sections(code)
        if len(sections) >= 2:
            return self._explain_script_semantic_sections(code, file_name, tree, sections)

        lines = code.splitlines()
        total_lines = len(lines)
        segments: List[CodeSegment] = []

        # 1. Title Slide
        segments.append(
            CodeSegment(
                id="seg_title",
                title=f"Understanding {file_name}",
                narration=(
                    f"Welcome! In this tutorial, we will trace the runtime execution flow of {file_name} "
                    "step by step, seeing how functions interconnect and execute in real time."
                ),
                highlight_lines=None,
                slide_type="title",
                execution_flow="Program Architecture & Flow",
                active_scope="Overview",
                flow_step="Overview"
            )
        )

        step_idx = 1
        i = 0
        body_len = len(tree.body)

        # Collect top-level structure
        functions: dict[str, ast.FunctionDef | ast.AsyncFunctionDef] = {}
        classes: dict[str, ast.ClassDef] = {}
        main_nodes: List[ast.AST] = []
        top_level_stmts: List[ast.AST] = []
        import_nodes: List[ast.AST] = []


        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                import_nodes.append(node)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions[node.name] = node
            elif isinstance(node, ast.ClassDef):
                classes[node.name] = node
            elif self._is_main_guard(node):
                main_nodes.append(node)
            else:
                top_level_stmts.append(node)

        func_list = list(functions.keys())
        # 2. Objective Slide: Define the problem scope and pedagogical goals
        segments.append(
            self._build_objective_segment(
                topic=file_name.replace(".py", "").replace("_", " ").title(),
                docstring=ast.get_docstring(tree) or "",
                is_comparison=False,
                function_names=func_list,
                code=code,
                tree=tree
            )
        )

        # 3. Mermaid Architecture Flow Diagram Slide: Visualize call graph & control flow
        segments.append(
            self._build_mermaid_diagram_segment(
                topic=file_name.replace(".py", "").replace("_", " ").title(),
                is_comparison=False,
                code=code,
                tree=tree,
                function_names=func_list
            )
        )

        # Group imports if present
        if import_nodes:
            import_names: List[str] = []
            start_line = getattr(import_nodes[0], "lineno", 1)
            end_line = getattr(import_nodes[-1], "end_lineno", start_line)
            for imp in import_nodes:
                end_line = max(end_line, getattr(imp, "end_lineno", end_line))
                for alias in getattr(imp, "names", []):
                    import_names.append(alias.name)

            line_spec = f"{start_line}-{end_line}" if start_line != end_line else str(start_line)
            names_display = ", ".join(import_names[:4])
            if len(import_names) > 4:
                names_display += f", and {len(import_names) - 4} other modules"

            segments.append(
                CodeSegment(
                    id=f"seg_{step_idx}",
                    title="Importing Dependencies",
                    narration=(
                        f"We begin by importing required dependencies, including {names_display}. "
                        "These libraries provide the foundation for our implementation."
                    ),
                    highlight_lines=line_spec,
                    slide_type="code",
                    execution_flow="Module Initialization -> Loading Libraries",
                    active_scope="global",
                    flow_step="Dependencies"
                )
            )
            step_idx += 1

        # Check if we have an entry point that calls functions
        entry_calls: List[tuple[str, int]] = []
        known_funcs = set(functions.keys())
        for m in main_nodes + top_level_stmts:
            entry_calls.extend(self._find_function_calls(m, known_funcs))

        if main_nodes and entry_calls:
            # INTERCONNECTED RUNTIME EXECUTION FLOW PATH
            # A. First show function declaration
            for func_name, func_node in functions.items():
                f_start = getattr(func_node, "lineno", 1)
                segments.append(
                    CodeSegment(
                        id=f"seg_{step_idx}",
                        title=f"Function Declaration: {func_name}()",
                        narration=(
                            f"Python first registers the '{func_name}' function in memory. "
                            "At definition time, its inner body does not run yet; it waits until invoked."
                        ),
                        highlight_lines=str(f_start),
                        slide_type="code",
                        execution_flow=f"Declaration Phase -> Registering {func_name}()",
                        active_scope="global",
                        flow_step="Function Declaration"
                    )
                )
                step_idx += 1

            # B. Main Entry Point Begins
            for main_node in main_nodes:
                m_start = getattr(main_node, "lineno", 1)
                first_stmt = main_node.body[0] if getattr(main_node, "body", None) else main_node
                f_line = getattr(first_stmt, "lineno", m_start)
                entry_spec = f"{m_start}-{f_line}" if m_start != f_line else str(m_start)

                segments.append(
                    CodeSegment(
                        id=f"seg_{step_idx}",
                        title="Execution Starts: Main Entry Point",
                        narration=(
                            "Program execution officially kicks off here at the main entry point. "
                            "We set up our initial inputs and prepare to call our routines."
                        ),
                        highlight_lines=entry_spec,
                        slide_type="code",
                        execution_flow="Main Entry Point (__main__) -> Program Execution Starts",
                        active_scope="__main__",
                        flow_step="Entry Point",
                        call_stack=["__main__"]
                    )
                )
                step_idx += 1

            # C. Step through calls to functions
            for func_name, call_lineno in entry_calls:
                func_node = functions.get(func_name)
                if not func_node:
                    continue

                args = [arg.arg for arg in func_node.args.args]
                args_str = ", ".join(args) if args else "no parameters"

                # Step: Function call & parameter handoff
                segments.append(
                    CodeSegment(
                        id=f"seg_{step_idx}",
                        title=f"Function Call: {func_name}()",
                        narration=(
                            f"At line {call_lineno}, the program calls '{func_name}'. "
                            f"Execution jumps into the function, binding arguments into parameters: {args_str}."
                        ),
                        highlight_lines=str(call_lineno),
                        slide_type="code",
                        execution_flow=f"Call Flow: __main__ -> {func_name}({args_str})",
                        active_scope=func_name,
                        flow_step="Function Call",
                        call_stack=["__main__", func_name]
                    )
                )
                step_idx += 1

                # Step through function body
                for child in func_node.body:
                    c_start = getattr(child, "lineno", getattr(func_node, "lineno", 1))
                    c_end = getattr(child, "end_lineno", c_start)
                    c_spec = f"{c_start}-{c_end}" if c_start != c_end else str(c_start)

                    if isinstance(child, ast.Assign):
                        targets = [t.id for t in child.targets if isinstance(t, ast.Name)]
                        target_str = ", ".join(targets) if targets else "variables"
                        segments.append(
                            CodeSegment(
                                id=f"seg_{step_idx}",
                                title=f"State Setup: {target_str}",
                                narration=(
                                    f"Inside '{func_name}', we initialize {target_str}. "
                                    "Tracking this state guides the progress of our algorithm."
                                ),
                                highlight_lines=c_spec,
                                slide_type="code",
                                execution_flow=f"Inside {func_name}() -> State Setup ({target_str})",
                                active_scope=func_name,
                                flow_step="State Setup",
                                call_stack=["__main__", func_name]
                            )
                        )
                        step_idx += 1

                    elif isinstance(child, (ast.For, ast.While)):
                        loop_type = "for-loop" if isinstance(child, ast.For) else "while-loop"
                        segments.append(
                            CodeSegment(
                                id=f"seg_{step_idx}",
                                title=f"Loop Iteration ({loop_type})",
                                narration=(
                                    f"Inside '{func_name}', the {loop_type} evaluates its condition. "
                                    "Execution cycles through this loop to process data iteratively."
                                ),
                                highlight_lines=c_spec,
                                slide_type="code",
                                execution_flow=f"Inside {func_name}() -> {loop_type} Evaluation",
                                active_scope=func_name,
                                flow_step="Loop Evaluation",
                                call_stack=["__main__", func_name]
                            )
                        )
                        step_idx += 1

                    elif isinstance(child, ast.If):
                        segments.append(
                            CodeSegment(
                                id=f"seg_{step_idx}",
                                title="Conditional Branching (if/else)",
                                narration=(
                                    f"Inside '{func_name}', we evaluate this condition. "
                                    "Execution branches dynamically based on the current values."
                                ),
                                highlight_lines=c_spec,
                                slide_type="code",
                                execution_flow=f"Inside {func_name}() -> Decision Branch",
                                active_scope=func_name,
                                flow_step="Branching",
                                call_stack=["__main__", func_name]
                            )
                        )
                        step_idx += 1

                    elif isinstance(child, ast.Return):
                        segments.append(
                            CodeSegment(
                                id=f"seg_{step_idx}",
                                title=f"Returning from {func_name}()",
                                narration=(
                                    f"The '{func_name}' function reaches its return statement, "
                                    "sending the calculated result back to the caller."
                                ),
                                highlight_lines=c_spec,
                                slide_type="code",
                                execution_flow=f"{func_name}() -> Returning Result to Caller",
                                active_scope=func_name,
                                flow_step="Return Value",
                                call_stack=["__main__", func_name]
                            )
                        )
                        step_idx += 1

                # Step: Return hand-off back to caller in main
                segments.append(
                    CodeSegment(
                        id=f"seg_{step_idx}",
                        title="Caller Receives Output",
                        narration=(
                            f"Control transfers back to the main block. The caller receives the returned value "
                            f"from '{func_name}' and displays or stores the final result."
                        ),
                        highlight_lines=str(call_lineno),
                        slide_type="code",
                        execution_flow=f"Return Flow: {func_name}() -> __main__ (Caller Receives Output)",
                        active_scope="__main__",
                        flow_step="Return Hand-off",
                        call_stack=["__main__"]
                    )
                )
                step_idx += 1

        else:
            # Standard sequential AST breakdown when no main entry calling functions is present
            while i < body_len:
                node = tree.body[i]
                start_line = getattr(node, "lineno", 1)
                end_line = getattr(node, "end_lineno", start_line)
                line_spec = f"{start_line}-{end_line}" if start_line != end_line else str(start_line)

                # Skip imports as they are handled earlier
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    i += 1
                    continue

                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    func_name = node.name
                    args = [arg.arg for arg in node.args.args]
                    args_str = ", ".join(args) if args else "no parameters"

                    # Function signature highlight
                    segments.append(
                        CodeSegment(
                            id=f"seg_{step_idx}",
                            title=f"Function: {func_name}",
                            narration=(
                                f"We define the '{func_name}' function accepting {args_str}. "
                                "When called, execution enters here and binds input arguments to parameters."
                            ),
                            highlight_lines=str(start_line),
                            slide_type="code",
                            execution_flow=f"Caller -> {func_name}({args_str}) Entry",
                            active_scope=func_name,
                            flow_step="Function Entry"
                        )
                    )
                    step_idx += 1

                    # Explain function body items
                    for child in node.body:
                        c_start = getattr(child, "lineno", start_line)
                        c_end = getattr(child, "end_lineno", c_start)
                        c_spec = f"{c_start}-{c_end}" if c_start != c_end else str(c_start)

                        if isinstance(child, (ast.For, ast.While)):
                            loop_type = "for-loop" if isinstance(child, ast.For) else "while-loop"
                            segments.append(
                                CodeSegment(
                                    id=f"seg_{step_idx}",
                                    title=f"Loop Iteration ({loop_type})",
                                    narration=(
                                        f"Inside '{func_name}', we use a {loop_type} to repeatedly process elements. "
                                        "This loop drives the core algorithm."
                                    ),
                                    highlight_lines=c_spec,
                                    slide_type="code",
                                    execution_flow=f"Inside {func_name}() -> Loop Iteration",
                                    active_scope=func_name,
                                    flow_step="Loop Evaluation"
                                )
                            )
                            step_idx += 1

                        elif isinstance(child, ast.If):
                            segments.append(
                                CodeSegment(
                                    id=f"seg_{step_idx}",
                                    title="Conditional Branching (if/else)",
                                    narration=(
                                        "Next, we evaluate a condition using an if statement. "
                                        "This controls our program's decision-making flow based on the current data."
                                    ),
                                    highlight_lines=c_spec,
                                    slide_type="code",
                                    execution_flow=f"Inside {func_name}() -> Decision Branch",
                                    active_scope=func_name,
                                    flow_step="Branching"
                                )
                            )
                            step_idx += 1

                        elif isinstance(child, ast.Return):
                            segments.append(
                                CodeSegment(
                                    id=f"seg_{step_idx}",
                                    title="Returning Result",
                                    narration=(
                                        "At the end of our function, we return the calculated result back to the caller. "
                                        "This completes the execution of this routine."
                                    ),
                                    highlight_lines=c_spec,
                                    slide_type="code",
                                    execution_flow=f"{func_name}() -> Return to Caller",
                                    active_scope=func_name,
                                    flow_step="Return Value"
                                )
                            )
                            step_idx += 1

                        elif isinstance(child, ast.Assign):
                            targets = [t.id for t in child.targets if isinstance(t, ast.Name)]
                            target_str = ", ".join(targets) if targets else "variables"
                            segments.append(
                                CodeSegment(
                                    id=f"seg_{step_idx}",
                                    title="Variable Assignment",
                                    narration=(
                                        f"Here we assign values to {target_str}. "
                                        "Storing this intermediate state helps us track the progress of our algorithm."
                                    ),
                                    highlight_lines=c_spec,
                                    slide_type="code",
                                    execution_flow=f"Inside {func_name}() -> State Setup ({target_str})",
                                    active_scope=func_name,
                                    flow_step="State Setup"
                                )
                            )
                            step_idx += 1

                elif isinstance(node, ast.ClassDef):
                    segments.append(
                        CodeSegment(
                            id=f"seg_{step_idx}",
                            title=f"Class Definition: {node.name}",
                            narration=(
                                f"We define the class '{node.name}'. Classes serve as blueprints for objects, "
                                "bundling together state and behaviors."
                            ),
                            highlight_lines=line_spec,
                            slide_type="code",
                            execution_flow=f"Class Declaration -> {node.name}",
                            active_scope=node.name,
                            flow_step="Class Declaration"
                        )
                    )
                    step_idx += 1

                i += 1

        # Fallback if too few segments
        if len(segments) <= 1:
            segments = self._explain_generic_blocks(code, file_name)

        # Final Summary Slide
        segments.append(
            CodeSegment(
                id="seg_summary",
                title="Summary & Key Takeaways",
                narration=(
                    f"That completes our execution breakdown of {file_name}! By stepping through the runtime flow, "
                    "you can see how functions interconnect, pass parameters, and return outcomes to solve problems."
                ),
                highlight_lines=None,
                slide_type="summary",
                execution_flow="Execution Lifecycle Complete",
                active_scope="Complete",
                flow_step="Summary"
            )
        )

        return segments

    def _explain_generic_blocks(self, code: str, file_name: str) -> List[CodeSegment]:
        lines = code.splitlines()
        total_lines = len(lines)
        chunk_size = max(4, min(12, total_lines // 4 if total_lines >= 8 else total_lines))

        segments: List[CodeSegment] = [
            CodeSegment(
                id="seg_title",
                title=f"Code Walkthrough: {file_name}",
                narration=(
                    f"Welcome! Let's explore {file_name}. "
                    "We will examine the implementation in clear, beginner-friendly stages."
                ),
                highlight_lines=None,
                slide_type="title",
                execution_flow="Execution Overview",
                active_scope="Overview",
                flow_step="Title"
            )
        ]

        # 2. Objective Slide
        segments.append(
            self._build_objective_segment(
                topic=file_name.replace(".", " ").title(),
                docstring="",
                is_comparison=False,
                code=code
            )
        )

        # 3. Mermaid Flow Diagram Slide
        segments.append(
            self._build_mermaid_diagram_segment(
                topic=file_name.replace(".", " ").title(),
                is_comparison=False,
                code=code
            )
        )

        step_idx = 1
        current_line = 1
        while current_line <= total_lines:
            end_line = min(current_line + chunk_size - 1, total_lines)
            line_spec = f"{current_line}-{end_line}" if current_line != end_line else str(current_line)
            
            chunk_text = "\n".join(lines[current_line - 1:end_line])
            narration = self._infer_chunk_narration(chunk_text, current_line, end_line, total_lines)

            segments.append(
                CodeSegment(
                    id=f"seg_{step_idx}",
                    title=f"Lines {line_spec}",
                    narration=narration,
                    highlight_lines=line_spec,
                    slide_type="code",
                    execution_flow=f"Execution Flow -> Lines {line_spec}",
                    active_scope="main",
                    flow_step="Sequential Execution"
                )
            )
            step_idx += 1
            current_line = end_line + 1

        segments.append(
            CodeSegment(
                id="seg_summary",
                title="Summary",
                narration=(
                    f"And that brings us to the end of our walkthrough. "
                    "Now you have a clear picture of how all the pieces connect together."
                ),
                highlight_lines=None,
                slide_type="summary",
                execution_flow="Execution Complete",
                active_scope="Complete",
                flow_step="Summary"
            )
        )

        return segments

    def _infer_chunk_narration(self, chunk: str, start: int, end: int, total: int) -> str:
        lower = chunk.lower()
        if "import" in lower or "require(" in lower or "#include" in lower:
            return (
                f"In lines {start} to {end}, the code loads external libraries and dependencies "
                "required for the program to run smoothly."
            )
        if "function" in lower or "def " in lower or "fn " in lower or "func " in lower:
            return (
                f"Lines {start} to {end} establish the function signature and initialize key parameters. "
                "This defines how callers interface with this block of logic."
            )
        if "return" in lower:
            return (
                f"Towards the end of this block (lines {start} to {end}), the code returns the computed outcome, "
                "yielding the final result."
            )
        if "for" in lower or "while" in lower or "forEach" in lower:
            return (
                f"In lines {start} to {end}, a loop executes to process data iteratively, "
                "performing the calculation on each element."
            )
        return (
            f"Examining lines {start} to {end}: this section manages the state transitions and calculations "
            "needed for this step of the algorithm."
        )

