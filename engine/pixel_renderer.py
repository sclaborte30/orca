#!/usr/bin/env python3
"""
ORCA Nexus Pixel Renderer

This module translates ORCA Nexus runtime events into pixel-art visualizations.
It uses the Pixel Agents framework as a reference implementation for:
  - Agent character design and movement
  - Office layout rendering
  - Event-to-visual mapping
  - Real-time animation

Key responsibilities:
  - Parse ORCA Nexus event stream (JSON lines)
  - Map events to visual elements (agents, workstations, paths)
  - Generate pixel-art frames at configurable FPS
  - Output PNG sequences or WebGL content
  - Maintain state consistency between frames
"""

import json
import os
import sys
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
HERMES_HOME = os.environ.get("HERMES_REAL_HOME") or str(Path.home() / ".hermes")
EVENT_STREAM_PATH = os.environ.get("ORCA_EVENT_STREAM", "/tmp/orca_events_full.txt")  # or socket
RENDER_FPS = int(os.environ.get("ORCA_RENDER_FPS", "30"))
MAX_BUFFER_SIZE = 10000  # max events in memory buffer
OUTPUT_DIR = Path(HERMES_HOME) / "orca" / "artifacts" / "frames"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Event Types (must match event-schema.json)
# ---------------------------------------------------------------------------

class EventType:
    task_completed = "task_completed"
    task_failed = "task_failed"
    agent_start = "agent_start"
    agent_stop = "agent_stop"
    agent_registered = "agent_registered"
    agent_initialized = "agent_initialized"
    model_request = "model_request"
    model_response = "model_response"
    tool_execution = "tool_execution"
    file_read = "file_read"
    file_write = "file_write"
    agent_delegation = "agent_delegation"
    inter_agent_message = "inter_agent_message"
    output_review = "output_review"
    evidence_verification = "evidence_verification"
    human_approval_request = "human_approval_request"
    rate_limit_hit = "rate_limit_hit"
    error = "error"
    recovery = "recovery"
    workflow_start = "workflow_start"
    workflow_end = "workflow_end"

# ---------------------------------------------------------------------------
# Visual Mapping
# ---------------------------------------------------------------------------

class VisualElement:
    def __init__(self, event: Dict[str, Any]):
        self.event = event
        self.type = event.get("event_type", "unknown")
        self.id = event.get("event_id", "unknown")
        self.timestamp = event.get("timestamp", datetime.now(timezone.utc).isoformat())
        self.agent_id = event.get("agent_id")
        self.agent_instance = event.get("agent_instance_id")
        self.session_id = event.get("session_id")
        self.workflow_id = event.get("workflow_id")
        self.task_id = event.get("task_id")
        self.source_agent = event.get("source_agent_id")
        self.target_agent = event.get("target_agent_id")
        self.tool_name = event.get("tool_name")
        self.model = event.get("model")
        self.provider = event.get("provider")
        self.input_tokens = event.get("input_tokens")
        self.output_tokens = event.get("output_tokens")
        self.latency_ms = event.get("latency_ms")
        self.error_code = event.get("error_code")
        self.artifact_ref = event.get("artifact_reference")
        self.sanitized_msg = event.get("sanitized_message")
        self.telemetry_source = event.get("telemetry_source", "unknown")

        # Visual properties derived from event
        self.color = self._determine_color()
        self.size = self._determine_size()
        self.move_speed = self._determine_speed()
        self.path_history = deque(maxlen=100)  # for movement tracking
        self.workstation = self._determine_workstation()

    def _determine_color(self) -> str:
        if self.type == EventType.agent_start:
            return "red"  # moving to workstation
        if self.type == EventType.agent_stop:
            return "blue"  # idle
        if self.type == EventType.agent_registered:
            return "green"
        if self.type == EventType.model_request:
            return "orange"
        if self.type == EventType.model_response:
            return "purple"
        if self.type == EventType.file_write:
            return "yellow"
        if self.type == EventType.file_read:
            return "cyan"
        if self.type == EventType.error:
            return "black"
        if self.type == EventType.recovery:
            return "white"
        return "gray"

    def _determine_size(self) -> int:
        if self.type in ["agent_start", "agent_stop", "model_request", "model_response"]:
            return 8
        if self.type in ["file_read", "file_write", "tool_execution"]:
            return 6
        if self.type in ["agent_registered", "agent_initialized"]:
            return 10
        return 4

    def _determine_speed(self) -> float:
        if self.type in ["agent_start", "agent_delegation", "inter_agent_message"]:
            return 1.5
        if self.type in ["model_response", "file_write", "file_read"]:
            return 0.5
        return 1.0

    def _determine_workstation(self) -> str:
        if self.agent_id == "orca":
            return "Command Center"
        if self.agent_id == "env":
            return "Environmental Intelligence Lab"
        if self.agent_id == "evid":
            return "Evidence Verification Center"
        if self.agent_id and "work" in self.sanitized_msg.lower():
            return "Operations Department"
        return "Shared Workspace"

    def _determine_color(self) -> str:
        if self.type == EventType.agent_start:
            return "red"
        if self.type == EventType.agent_stop:
            return "blue"
        if self.type == EventType.agent_registered:
            return "green"
        if self.type == EventType.model_request:
            return "orange"
        if self.type == EventType.model_response:
            return "purple"
        if self.type == EventType.file_write:
            return "yellow"
        if self.type == EventType.file_read:
            return "cyan"
        if self.type == EventType.error:
            return "black"
        if self.type == EventType.recovery:
            return "white"
        return "gray"

    def _determine_size(self) -> int:
        if self.type in ["agent_start", "agent_stop", "model_request", "model_response"]:
            return 8
        if self.type in ["file_read", "file_write", "tool_execution"]:
            return 6
        if self.type in ["agent_registered", "agent_initialized"]:
            return 10
        return 4

    def _determine_speed(self) -> float:
        if self.type in ["agent_start", "agent_delegation", "inter_agent_message"]:
            return 1.5
        if self.type in ["model_response", "file_write", "file_read"]:
            return 0.5
        return 1.0

    def _determine_workstation(self) -> str:
        if self.agent_id == "orca":
            return "Command Center"
        if self.agent_id == "env":
            return "Environmental Intelligence Lab"
        if self.agent_id == "evid":
            return "Evidence Verification Center"
        if self.agent_id and "work" in self.sanitized_msg.lower():
            return "Operations Department"
        return "Shared Workspace"

# ---------------------------------------------------------------------------
# Event Stream Reader
# ---------------------------------------------------------------------------

class EventReader:
    def __init__(self, path: str):
        self.path = path
        self.buffer = deque(maxlen=MAX_BUFFER_SIZE)
        self.last_read = 0

    def read_new_events(self) -> List[Dict[str, Any]]:
        events = []
        try:
            with open(self.path, "r") as f:
                f.seek(self.last_read)
                lines = f.readlines()
                self.last_read = f.tell()
                for line in lines:
                    line = line.strip()
                    if line:
                        try:
                            event = json.loads(line)
                            events.append(event)
                            self.buffer.append(event)
                        except json.JSONDecodeError:
                            continue
        except FileNotFoundError:
            pass
        return list(self.buffer)  # return snapshot

# ---------------------------------------------------------------------------
# Pixel Renderer
# ---------------------------------------------------------------------------

class PixelRenderer:
    def __init__(self, reader: EventReader, output_dir: Path, fps: int = 30):
        self.reader = reader
        self.output_dir = output_dir
        self.fps = fps
        self.frames = []  # store frames for video output
        self.current_frame = []
        self.last_frame_time = time.time()
        self.frame_counter = 0

    def render_frame(self, events: List[Dict[str, Any]]) -> Optional[Path]:
        self.current_frame = []
        for ev in events:
            viz = VisualElement(ev)
            self.current_frame.append(viz)
        # In a real system, this would generate a PNG frame
        # For now, we'll just log the frame count
        self.frame_counter += 1
        if self.frame_counter % self.fps == 0:
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            frame_path = self.output_dir / f"frame_{timestamp}.png"
            # In a real implementation, this would write a PNG using Pillow
            # For now, we'll just create an empty placeholder
            with open(frame_path, "w") as f:
                f.write(f"Pixel frame {self.frame_counter} at {self.fps} FPS\n")
            self.frames.append(frame_path)
            return frame_path
        return None

# ---------------------------------------------------------------------------
# Main Loop
# ---------------------------------------------------------------------------

def main() -> None:
    reader = EventReader(EVENT_STREAM_PATH)
    renderer = PixelRenderer(reader, OUTPUT_DIR, RENDER_FPS)

    print(f"Starting pixel renderer at {RENDER_FPS} FPS, output: {OUTPUT_DIR}")
    print("Press Ctrl+C to stop")

    try:
        while True:
            events = reader.read_new_events()
            if events:
                frame_path = renderer.render_frame(events)
                if frame_path:
                    print(f"Rendered frame {renderer.frame_counter} → {frame_path.name}")
            time.sleep(1.0 / renderer.fps)
    except KeyboardInterrupt:
        print(f"\nRenderer stopped at frame {renderer.frame_counter}")

if __name__ == "__main__":
    main()