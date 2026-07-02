from typing import Any


class ProcessManager:
    """流程管理器"""

    def __init__(self, scene_config):
        """初始化流程管理器"""
        self.scene_config = scene_config

    def get_step_info_and_next_step(self, current_step_id) -> tuple[dict[str, Any] | None, int]:
        """获取当前步骤信息及下一个步骤ID（整合流程控制逻辑）"""
        steps = self.scene_config["steps"]
        if current_step_id == 1:
            return steps[0].value, steps[1].value["step_id"]
        else:
            for i, step in enumerate(steps):
                if step.value["step_id"] == current_step_id:
                    next_step = steps[i + 1].value["step_id"] if i + 1 < len(steps) else 99
                    return step.value, next_step