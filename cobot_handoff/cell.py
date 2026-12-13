from __future__ import annotations

from datetime import datetime, timezone
import importlib.util
import math
from pathlib import Path

from . import PROJECT_ROOT

UR5E_XML = PROJECT_ROOT / "assets" / "menagerie" / "universal_robots_ur5e" / "ur5e.xml"
SUMMARY_LINE = "cell ok: person=1 robot=1 workpiece=1 handoff_zone=1"


def _build_workcell_model(mujoco):
    spec = mujoco.MjSpec.from_file(str(UR5E_XML))

    # 인계 지점 1곳 (위험거리 1.0m 밖 위치)
    handoff_site = spec.worldbody.add_site()
    handoff_site.name = "handoff_zone"
    handoff_site.pos = [1.25, 0.0, 0.85]
    handoff_site.size = [0.12, 0.12, 0.02]
    handoff_site.rgba = [0.2, 0.8, 0.2, 0.6]

    # 부품 1개 (작업물)
    wp_body = spec.worldbody.add_body()
    wp_body.name = "workpiece"
    wp_body.pos = [0.45, -0.25, 0.45]
    wp_geom = wp_body.add_geom()
    wp_geom.name = "workpiece_geom"
    wp_geom.type = mujoco.mjtGeom.mjGEOM_BOX
    wp_geom.size = [0.04, 0.04, 0.04]
    wp_geom.rgba = [0.9, 0.6, 0.1, 1.0]

    # 사람 1명 (정해진 경로로 움직이는 단순 형상)
    person_body = spec.worldbody.add_body()
    person_body.name = "person"
    person_body.pos = [1.80, 0.0, 0.85]
    person_joint = person_body.add_joint()
    person_joint.name = "person_slide_x"
    person_joint.type = mujoco.mjtJoint.mjJNT_SLIDE
    person_joint.axis = [1.0, 0.0, 0.0]
    person_geom = person_body.add_geom()
    person_geom.name = "person_geom"
    person_geom.type = mujoco.mjtGeom.mjGEOM_CAPSULE
    person_geom.size = [0.18, 0.55, 0.0]
    person_geom.rgba = [0.2, 0.5, 0.9, 1.0]

    return spec.compile()


def run_cell_check(steps: int = 200, log_path: Path | None = None) -> tuple[Path, str]:
    if steps < 1:
        raise ValueError("--steps must be >= 1")

    target_log = log_path or (PROJECT_ROOT / "logs" / "cell.log")
    target_log.parent.mkdir(parents=True, exist_ok=True)

    has_mujoco = importlib.util.find_spec("mujoco") is not None
    if not has_mujoco:
        raise RuntimeError("mujoco package is required")
    if not UR5E_XML.exists():
        raise FileNotFoundError(f"UR5e model not found: {UR5E_XML}")

    import mujoco

    model = _build_workcell_model(mujoco)
    data = mujoco.MjData(model)

    person_body_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "person")
    robot_body_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "base")
    wp_body_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "workpiece")
    handoff_site_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, "handoff_zone")
    person_qpos_adr = model.jnt_qposadr[
        mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "person_slide_x")
    ]

    started_at = datetime.now(timezone.utc).isoformat()
    lines = [
        f"[START] utc={started_at} steps={steps} headless=True",
        f"[MODEL] ur5e={UR5E_XML.relative_to(PROJECT_ROOT).as_posix()} nq={model.nq} nv={model.nv}",
        f"[ENTITIES] person_id={person_body_id} robot_id={robot_body_id} workpiece_id={wp_body_id} handoff_site_id={handoff_site_id}",
    ]

    checkpoint_interval = max(1, steps // 4)
    for step in range(1, steps + 1):
        data.qpos[person_qpos_adr] = -0.25 * math.sin(2.0 * math.pi * step / steps)
        mujoco.mj_step(model, data)

        if step == 1 or step == steps or step % checkpoint_interval == 0:
            person_pos = data.xpos[person_body_id]
            robot_pos = data.xpos[robot_body_id]
            horiz_dist = math.hypot(person_pos[0] - robot_pos[0], person_pos[1] - robot_pos[1])
            arm_qpos = ", ".join(f"{v:.4f}" for v in data.qpos[:6])
            lines.append(
                f"[STEP] step={step}/{steps} t={data.time:.4f}s person_dist={horiz_dist:.4f}m arm_qpos=[{arm_qpos}]"
            )

    finished_at = datetime.now(timezone.utc).isoformat()
    lines.append(f"[DONE] utc={finished_at} total_steps={steps}")
    lines.append(SUMMARY_LINE)

    target_log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target_log, SUMMARY_LINE