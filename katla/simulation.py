"""Katla - Bending Simulation / Animation.

Büküm suresini animasyonlu gosterir: ponson hareketi, sac egilmesi,
backgauge hareketi, kraf dagilimi.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from enum import Enum
import math
import time
from pathlib import Path

from .core import (
    ProfileSegment, bend_deduction, k_factor, material, SingleBend,
    tonnage_per_meter, kn_to_ton,
)
from .profiles import ProfileCalculation, calculate_profile
from .machine import Machine, get_machine
from .tooling import Tool, get_tool
from .optimizer import SequenceStep


class SimulationState(Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    STEP_COMPLETE = "step_complete"
    FINISHED = "finished"
    ERROR = "error"


class ViewMode(Enum):
    SIDE = "side"           # Yan kesit (2D)
    ISOMETRIC = "isometric" # 3D izometrik
    TOP = "top"             # Ust gorunum
    FRONT = "front"         # On gorunum


@dataclass
class SimulationConfig:
    """Simulasyon ayarlari."""
    fps: int = 30                    # Kare/saniye
    speed_multiplier: float = 1.0    # Hiz carpani (1.0 = gercek zaman)
    show_forces: bool = True         # Kraf vektorleri goster
    show_backgauge: bool = True      # Backgauge goster
    show_crowning: bool = True       # Crowning goster
    show_dimensions: bool = True     # Olculer goster
    auto_camera: bool = True         # Otomatik kamera takibi
    record_frames: bool = False      # Kareleri kaydet (video icin)
    output_path: str = ""            # Cikti dosyasi (video/gif)


@dataclass
class SimulationFrame:
    """Tek bir simulasyon karesi."""
    frame_number: int
    time_elapsed: float              # Gecen sure (saniye)
    bend_index: int                  # Mevcut büküm indeksi
    bend_progress: float             # Bu bükümdeki ilerleme (0-1)
    punch_position: tuple[float, float]  # Ponson pozisyonu (x, y)
    punch_angle: float = 0.0         # Ponson egimi (derece)
    sheet_polygon: list[tuple[float, float]] = field(default_factory=list)  # Sac profili
    backgauge_x: float = 0.0         # Backgauge X
    backgauge_y: float = 0.0         # Backgauge Y (R ekseni)
    crowning_offset: float = 0.0     # Crowning ofseti (mm)
    force_kn: float = 0.0            # Anlik kraf (kN)
    max_stress_mpa: float = 0.0      # Maksimum gerilim (MPa)
    bend_angle_current: float = 0.0  # Anlik büküm acisi


@dataclass
class SimulationResult:
    """Simulasyon sonucu."""
    frames: list[SimulationFrame] = field(default_factory=list)
    total_time: float = 0.0          # Toplam simulasyon suresi (saniye)
    total_frames: int = 0
    bend_results: list[dict] = field(default_factory=list)  # Her büküm icin sonuc
    collision_warnings: list[str] = field(default_factory=list)
    max_force_kn: float = 0.0
    max_stress_mpa: float = 0.0
    state: SimulationState = SimulationState.IDLE
    error_message: str = ""


# ---------------------------------------------------------------------------
# Fizik Motoru (Basit)
# ---------------------------------------------------------------------------

class BendPhysics:
    """Büküm fizigi hesaplamalari."""

    @staticmethod
    def calculate_force(angle: float, radius: float, thickness: float,
                        v_die: float, material_name: str,
                        bend_length: float) -> float:
        """Hava büküm krafi (kN).

        core.tonnage_per_meter() kN/m verir; büküm boyu (mm) ile ölçeklenir.
        Hava bükümde kuvvet açıya bağlı değildir; angle/radius yalnız
        çağrı uyumu için durur.
        """
        mat = material(material_name)
        kn_per_m = tonnage_per_meter(mat.get("sigma_b", 400), thickness, v_die)
        return kn_per_m * max(0.0, bend_length) / 1000.0

    @staticmethod
    def calculate_stress(angle: float, radius: float, thickness: float,
                         material_name: str) -> float:
        """Maksimum gerilim (MPa)."""
        mat = material(material_name)
        sigma_y = mat.get("sigma_y", 235)
        # Basit: gerilim ~ akma gerilimi * (1 + büküm orani)
        bend_ratio = angle / 90.0
        stress = mat.get("sigma_y", 235) * (1.0 + 0.3 * bend_ratio)
        return stress

    @staticmethod
    def sheet_profile_during_bend(initial_polygon: list[tuple[float, float]],
                                  bend_center: tuple[float, float],
                                  bend_radius: float,
                                  target_angle: float,
                                  current_progress: float,
                                  heading: float) -> list[tuple[float, float]]:
        """Büküm sirasinda sac profili (basit daire yayi)."""
        if current_progress <= 0:
            return initial_polygon

        # Basit: büküm merkezi etrafinda dondur
        cx, cy = bend_center
        angle_rad = math.radians(target_angle * current_progress)
        cos_a = math.cos(angle_rad)
        sin_a = math.sin(angle_rad)

        new_poly = []
        for px, py in initial_polygon:
            # Büküm merkezine gore
            dx = px - cx
            dy = py - cy
            # Sadece büküm ekseninin uzerindeki noktalari dondur
            # (basit: tum noktalari dondur)
            rx = dx * cos_a - dy * sin_a
            ry = dx * sin_a + dy * cos_a
            new_poly.append((cx + rx, cy + ry))

        return new_poly


# ---------------------------------------------------------------------------
# Simulasyon Motoru
# ---------------------------------------------------------------------------

class BendingSimulator:
    """Büküm simulasyon motoru."""

    def __init__(self, config: SimulationConfig = None):
        self.config = config or SimulationConfig()
        self.state = SimulationState.IDLE
        self.frames: list[SimulationFrame] = []
        self.current_frame = 0
        self.current_time = 0.0
        self.bend_index = 0
        self.bend_progress = 0.0
        self.start_time = 0.0

        # Veriler
        self.profile_calc: Optional[ProfileCalculation] = None
        self.segments: list[ProfileSegment] = []
        self.sequence: list[SequenceStep] = []
        self.punch: Optional[object] = None
        self.die: Optional[object] = None
        self.machine: Optional[object] = None
        self.material_name: str = "S235 Yumusak Celik"
        self.thickness: float = 3.0
        self.radius: float = 3.0
        self.v_die: float = 24.0
        self.bend_length: float = 1000.0   # Büküm boyu (mm)

        # Sonuclar
        self.result = SimulationResult()

    def load_sequence(self, profile_calc: ProfileCalculation,
                      segments: list[ProfileSegment],
                      punch_code: str, die_code: str,
                      machine_name: str = "",
                      material_name: str = "S235 Yumusak Celik",
                      thickness: float = 3.0,
                      radius: float = 3.0,
                      v_die: float = 24.0,
                      bend_length: float = 1000.0):
        """Simulasyon verilerini yukle (olculer mm)."""
        from .tooling import get_tool
        from .machine import get_machine

        self.profile_calc = profile_calc
        self.segments = profile_calc.segments
        self.punch = get_tool(punch_code)
        self.die = get_tool(die_code)
        self.machine = get_machine(machine_name) if machine_name else None
        self.material_name = material_name
        self.thickness = thickness
        self.radius = radius
        self.v_die = v_die
        self.bend_length = max(1.0, bend_length)

        # SequenceStep'leri olustur
        from .optimizer import SequenceStep
        self.sequence = []
        flat_pos = 0.0
        bend_count = 0

        for i, seg in enumerate(profile_calc.segments[:-1]):
            if seg.angle > 0:
                from .core import bend_deduction, k_factor, material
                mat = material(material_name)
                k = k_factor(radius, thickness, mat)
                bd = bend_deduction(seg.angle, radius, thickness, k)
                flat_pos += seg.length - bd

                step = SequenceStep(
                    original_index=i,
                    segment_index=bend_count,
                    length=seg.length,
                    angle=seg.angle,
                    deduction=bd,
                    flat_position=flat_pos,
                    backgauge_x=max(0.0, seg.length - 10.0),
                )
                self.sequence.append(step)
                bend_count += 1

        self.frames = []
        self.result = SimulationResult()
        self.state = SimulationState.IDLE

    def run(self, progress_callback=None) -> SimulationResult:
        """Simulasyonu calistir."""
        self.state = SimulationState.RUNNING
        self.frames = []
        self.result = SimulationResult()
        self.result.state = SimulationState.RUNNING

        fps = self.config.fps
        dt = 1.0 / fps / self.config.speed_multiplier

        total_bends = len(self.sequence)
        if total_bends == 0:
            self.state = SimulationState.FINISHED
            self.result.state = SimulationState.FINISHED
            return self.result

        frame_num = 0
        total_frames_estimate = 0

        # Her büküm icin tahmini kare sayisi
        tonnage_t = kn_to_ton(
            tonnage_per_meter(material(self.material_name).get("sigma_b", 400),
                              self.thickness, self.v_die)
            * self.bend_length / 1000.0)
        for step in self.sequence:
            bend_time = estimate_bend_time(step.angle, self.thickness, tonnage_t)
            frames_for_bend = int(bend_time * self.config.fps * self.config.speed_multiplier)
            total_frames_estimate += frames_for_bend

        self.result.total_frames = total_frames_estimate

        for bend_idx, step in enumerate(self.sequence):
            self.bend_index = bend_idx
            bend_time = estimate_bend_time(step.angle, self.thickness, tonnage_t)
            frames_for_bend = int(bend_time * self.config.fps * self.config.speed_multiplier)

            # Ponson pozisyonlari (baslangic -> bitis)
            # Ponson yukaridan asagi iner
            start_y = 100.0  # Ponson baslangic yuksekligi (mm)
            end_y = -50.0    # Ponson bitis yuksekligi (mm) - kalip seviyesinin altinda
            punch_x = step.backgauge_x  # Ponson X pozisyonu (backgauge ile ayni)

            # Büküm merkezi
            cx = step.backgauge_x
            cy = 0.0

            for frame_in_bend in range(frames_for_bend):
                # Son kare 1.0 olmali: büküm tam açıya ulaşsın
                progress = (frame_in_bend + 1) / frames_for_bend
                self.bend_progress = progress

                # Ponson pozisyonu (interpolasyon)
                py = start_y + (end_y - start_y) * progress
                px = punch_x

                # Anlik aci
                current_angle = step.angle * progress

                # Kraf ve gerilim: kullanici girdileriyle
                force = BendPhysics.calculate_force(
                    current_angle, self.radius, self.thickness, self.v_die,
                    self.material_name, self.bend_length)
                stress = BendPhysics.calculate_stress(
                    current_angle, self.radius, self.thickness, self.material_name)

                # Sac profili (basit)
                # Duz kenar + yay
                sheet_poly = self._generate_sheet_polygon(progress, bend_idx)

                # Backgauge pozisyonu
                bg_x = step.backgauge_x
                bg_y = 0.0

                # Crowning ofseti
                crowning = 0.0  # basit

                frame = SimulationFrame(
                    frame_number=len(self.frames),
                    time_elapsed=len(self.frames) / (fps * self.config.speed_multiplier),
                    bend_index=bend_idx,
                    bend_progress=progress,
                    punch_position=(px, py),
                    punch_angle=0.0,
                    sheet_polygon=self._generate_sheet_polygon(progress, bend_idx),
                    backgauge_x=bg_x,
                    backgauge_y=bg_y,
                    crowning_offset=crowning,
                    force_kn=force,
                    max_stress_mpa=stress,
                    bend_angle_current=current_angle,
                )
                self.frames.append(frame)

                if progress_callback:
                    progress_callback(len(self.frames), total_frames_estimate)

        self.result.frames = self.frames
        self.result.total_time = len(self.frames) / (self.config.fps * self.config.speed_multiplier)
        self.result.total_frames = len(self.frames)
        self.result.state = SimulationState.FINISHED
        self.state = SimulationState.FINISHED

        return self.result

    def _generate_sheet_polygon(self, progress: float, bend_idx: int) -> list[tuple[float, float]]:
        """Simdiki büküm ilerlemesine gore sac profili."""
        # Basit: büküm merkezi etrafinda daire yayi
        if bend_idx >= len(self.sequence):
            return []

        step = self.sequence[bend_idx]
        angle_rad = math.radians(step.angle * progress)
        turn = math.pi - math.radians(step.angle)

        # Basit: duz kenar + yay
        points = []
        x, y = 0.0, 0.0
        heading = 0.0

        # Onceki bükümler
        for i in range(bend_idx):
            s = self.sequence[i]
            if s.angle > 0:
                points.append((x + math.cos(heading) * s.length, y + math.sin(heading) * s.length))
                heading += math.pi - math.radians(s.angle)

        # Mevcut büküm
        if step.angle > 0:
            # Duz kisim
            x += math.cos(heading) * step.length
            y += math.sin(heading) * step.length
            points.append((x, y))

            # Yay (progress oraninda)
            if progress > 0:
                angle_rad = math.radians(step.angle)
                turn = math.pi - angle_rad
                r_mid = 3.0 + 1.5  # radius + t/2
                s = r_mid * math.tan(angle_rad / 2.0)

                arc_start_x = x - math.cos(heading) * s
                arc_start_y = y - math.sin(heading) * s

                cx = arc_start_x - math.sin(heading) * r_mid
                cy = arc_start_y + math.cos(heading) * r_mid

                a0 = math.atan2(arc_start_y - cy, arc_start_x - cx)
                a1 = a0 + turn * progress

                steps = max(4, int(abs(turn * progress) / math.pi * 12))
                for j in range(1, steps + 1):
                    a = a0 + (a1 - a0) * j / steps
                    bx = cx + r_mid * math.cos(a)
                    by = cy + r_mid * math.sin(a)
                    points.append((bx, by))

        return points

    def pause(self):
        self.state = SimulationState.PAUSED
        self.result.state = SimulationState.PAUSED

    def resume(self):
        if self.state == SimulationState.PAUSED:
            self.state = SimulationState.RUNNING
            self.result.state = SimulationState.RUNNING

    def step_forward(self):
        """Tek kare ileri."""
        if self.current_frame < len(self.frames) - 1:
            self.current_frame += 1

    def step_backward(self):
        """Tek kare geri."""
        if self.current_frame > 0:
            self.current_frame -= 1

    def get_current_frame(self) -> Optional[SimulationFrame]:
        if 0 <= self.current_frame < len(self.frames):
            return self.frames[self.current_frame]
        return None

    def export_frames_json(self, path: str) -> bool:
        """Kareleri JSON olarak kaydet."""
        import json
        data = {
            "config": {
                "fps": self.config.fps,
                "speed_multiplier": self.config.speed_multiplier,
            },
            "frames": [
                {
                    "frame": f.frame_number,
                    "time": f.time_elapsed,
                    "bend_index": f.bend_index,
                    "progress": f.bend_progress,
                    "punch_pos": f.punch_position,
                    "punch_angle": f.punch_angle,
                    "sheet_poly": f.sheet_polygon,
                    "backgauge": [f.backgauge_x, f.backgauge_y],
                    "crowning": f.crowning_offset,
                    "force_kn": f.force_kn,
                    "stress_mpa": f.max_stress_mpa,
                    "bend_angle": f.bend_angle_current,
                }
                for f in self.frames
            ],
            "total_time": self.result.total_time,
            "total_frames": self.result.total_frames,
        }
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            return True
        except Exception:
            return False


# ---------------------------------------------------------------------------
# Yardimci: Büküm suresi tahmini
# ---------------------------------------------------------------------------

def estimate_bend_time(angle: float, thickness: float, tonnage_t: float) -> float:
    """Büküm icin tahmini sure (saniye)."""
    base = 5.0  # Temel sure
    angle_factor = max(1.0, angle / 90.0)
    tonnage_factor = max(1.0, tonnage_t / 20.0)
    return base * angle_factor * tonnage_factor


# ---------------------------------------------------------------------------
# Kolay kullanim
# ---------------------------------------------------------------------------

def simulate_bending(profile_calc: ProfileCalculation,
                     punch_code: str, die_code: str,
                     machine_name: str = "",
                     material_name: str = "S235 Yumusak Celik",
                     thickness: float = 3.0,
                     radius: float = 3.0,
                     v_die: float = 24.0,
                     bend_length: float = 1000.0,
                     config: SimulationConfig = None) -> SimulationResult:
    """Hizli simulasyon calistir."""
    sim = BendingSimulator(config)
    sim.load_sequence(profile_calc, profile_calc.segments, punch_code, die_code,
                      machine_name, material_name, thickness, radius, v_die,
                      bend_length)
    return sim.run()


def quick_simulate(material_name: str, thickness: float, angle: float,
                   length_m: float, bend_count: int) -> SimulationResult:
    """Hizli tek büküm simulasyonu."""
    from .core import SingleBend, ProfileCalculation

    bend = SingleBend(
        material=material_name,
        thickness=thickness,
        v_die=8 * thickness,
        radius=thickness,
        angle=angle,
        leg_a=100.0,
        leg_b=100.0,
        length_m=length_m,
    ).compute()

    calc = ProfileCalculation(
        flat_length=bend.flat,
        bend_count=bend_count,
        total_deduction=bend.deduction,
        deductions=[bend.deduction] * bend_count,
        k_factor_used=bend.k,
        params={
            "material_name": material_name,
            "thickness": thickness,
            "v_die": bend.v_die,
            "radius": bend.radius,
        },
        warnings=[],
    )

    return simulate_bending(calc, "PR-01", "PR-D24")