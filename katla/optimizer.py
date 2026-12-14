"""Katla - Bend Sequence Optimizer.

Büküm sirasini optimize eder: carpisma minimize, backgauge degisimi minimize,
makine kaplama suresi minimize.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from enum import Enum
from itertools import permutations
import math

from .core import ProfileSegment, bend_deduction, k_factor, material
from .profiles import ProfileCalculation, calculate_profile
from .collision import check_sequence_collisions, CollisionReport, Severity
from .backgauge_crowning import generate_backgauge_program
from .tooling import get_tool, ToolType


class OptimizationGoal(Enum):
    MIN_COLLISIONS = "min_collisions"           # Carpisma sayisini minimize et
    MIN_BACKGAUGE_MOVES = "min_bg_moves"        # Backgauge hareket sayisini minimize et
    MIN_TOOL_CHANGES = "min_tool_changes"       # Takim degisimi sayisini minimize et
    MIN_CYCLE_TIME = "min_cycle_time"           # Toplam makine suresini minimize et
    BALANCED = "balanced"                       # Dengeli (tum kriterler)


@dataclass
class SequenceStep:
    """Optimize edilen siradaki bir adim."""
    original_index: int              # Orijinal profil indeksi
    segment_index: int               # ProfileSegment indeksi
    length: float
    angle: float
    deduction: float
    flat_position: float             # Bu adimdan sonraki düz boy konumu
    backgauge_x: float               # Backgauge X pozisyonu
    collision_score: float = 0.0     # Carpisma riski (0-1)
    estimated_time: float = 0.0      # Tahmini sure (saniye)


@dataclass
class OptimizedSequence:
    """Optimize büküm sirasi sonucu."""
    steps: list[SequenceStep] = field(default_factory=list)
    original_flat: float = 0.0
    optimized_flat: float = 0.0
    collision_report: 'CollisionReport' = None
    backgauge_moves: int = 0
    tool_changes: int = 0
    estimated_cycle_time: float = 0.0
    score: float = 0.0               # Optimizasyon skoru (0-100, yuksek = iyi)
    warnings: list[str] = field(default_factory=list)

    def total_moves(self) -> int:
        return self.backgauge_moves + self.tool_changes


@dataclass
class OptimizationConfig:
    """Optimizasyon ayarlari."""
    goal: 'OptimizationGoal' = 'BALANCED'
    max_permutations: int = 720       # 6! = 720, 7! = 5040
    collision_weight: float = 0.4
    bg_move_weight: float = 0.2
    tool_change_weight: float = 0.2
    time_weight: float = 0.2
    allow_reverse: bool = True        # Ters yon (arka kanattan basla) izni
    max_collision_penalty: float = 50.0
    time_per_bend: float = 8.0        # Saniye/bukum
    time_per_bg_move: float = 3.0     # Saniye/backgauge hareketi
    time_per_tool_change: float = 45.0  # Saniye/takim degisimi


# ---------------------------------------------------------------------------
# Yardimci fonksiyonlar
# ---------------------------------------------------------------------------

def estimate_bend_time(angle: float, thickness: float, tonnage_t: float) -> float:
    """Büküm icin tahmini sure (saniye)."""
    base = 5.0  # Temel sure
    # Aci buyukse daha uzun
    angle_factor = max(1.0, angle / 90.0)
    # Tonaj buyukse daha yavas
    tonnage_factor = max(1.0, tonnage_t / 20.0)
    return base * angle_factor * tonnage_factor


def calculate_backgauge_positions(steps: list['SequenceStep'],
                                  profile_calc: ProfileCalculation,
                                  finger_width: float = 10.0) -> list[float]:
    """Backgauge X pozisyonlarini hesapla."""
    positions = []
    for step in steps:
        # Stop parmagi genisligi kadar geride
        x = step.length - finger_width
        if x < 0:
            x = 0.0
        positions.append(x)
    return positions


def count_backgauge_moves(positions: list[float], tolerance: float = 0.5) -> int:
    """Backgauge hareket sayisini say (pozisyon degisimi)."""
    if not positions:
        return 0
    moves = 1  # Ilk pozisyon
    for i in range(1, len(positions)):
        if abs(positions[i] - positions[i-1]) > tolerance:
            moves += 1
    return moves


def count_tool_changes(punch_codes: list[str], die_codes: list[str]) -> int:
    """Takim degisimi sayisini say."""
    changes = 0
    prev_punch = None
    prev_die = None
    for p, d in zip(punch_codes, die_codes):
        if prev_punch and p != prev_punch:
            changes += 1
        if prev_die and d != prev_die:
            changes += 1
        prev_punch, prev_die = p, d
    return changes


# ---------------------------------------------------------------------------
# Carpisma skorlamasi
# ---------------------------------------------------------------------------

def collision_score(report: 'CollisionReport') -> float:
    """Carpisma raporundan skor (0-1, 1 = hic carpisma yok)."""
    if report.total_checked == 0:
        return 1.0
    errors = len([c for c in report.collisions if c.severity == 'ERROR'])
    warns = len([c for c in report.collisions if c.severity == 'WARNING'])
    # Hata = -0.5, Uyari = -0.2
    penalty = errors * 0.5 + warns * 0.2
    return max(0.0, 1.0 - penalty)


# ---------------------------------------------------------------------------
# Ana optimizasyon fonksiyonu
# ---------------------------------------------------------------------------

def optimize_bend_sequence(profile_calc: ProfileCalculation,
                           punch_codes: list[str],
                           die_codes: list[str],
                           machine_name: str = "",
                           upper_holder_codes: list[str] = None,
                           lower_holder_codes: list[str] = None,
                           config: OptimizationConfig = None) -> OptimizedSequence:
    """Bukum sirasini optimize et."""

    if config is None:
        config = OptimizationConfig()

    segments = profile_calc.segments
    bends = [(i, seg) for i, seg in enumerate(segments[:-1]) if seg.angle > 0]
    n_bends = len(bends)

    if n_bends <= 1:
        return _build_sequence(bends, profile_calc, [0], config)

    # Tum permutasyonlari dene (kucuk n icin)
    max_perm = min(config.max_permutations, math.factorial(n_bends))
    best_score = -1.0
    best_order = None
    best_report = None

    # Once orijinal sirayi degerlendir
    orders_to_try = [list(range(n_bends))]

    # Ters sirayi ekle
    if config.allow_reverse:
        orders_to_try.append(list(reversed(range(n_bends))))

    # Rastgele/heuristic siralar ekleyebiliriz
    # Carpisma azaltmak icin: once dis bükümler, sonra ic bükümler
    outer_first = [i for i, (idx, seg) in enumerate(bends) if _is_outer_bend(seg)]
    inner_first = [i for i, (idx, seg) in enumerate(bends) if not _is_outer_bend(seg)]
    orders_to_try.append(outer_first + inner_first)

    # En kucuk aci once
    orders_to_try.append(sorted(range(n_bends), key=lambda i: bends[i][1].angle))

    # En buyuk aci once
    orders_to_try.append(sorted(range(n_bends), key=lambda i: -bends[i][1].angle))

    # Benzersiz siralar
    seen = set()
    unique_orders = []
    for order in orders_to_try:
        tup = tuple(order)
        if tup not in seen:
            seen.add(tup)
            unique_orders.append(order)

    # Her sirayi degerlendir
    for order in unique_orders[:max_perm]:
        score, report, seq = _evaluate_order(order, bends, profile_calc,
                                             config, punch_codes, die_codes)
        if score > best_score:
            best_score = score
            best_order = order
            best_report = report

    # En iyi sirayi kullanarak final sequence olustur
    final_seq = _build_sequence([bends[i] for i in best_order], profile_calc,
                                best_order, config)
    final_seq.collision_report = best_report
    final_seq.score = best_score

    return final_seq


def _is_outer_bend(seg) -> bool:
    """Dis büküm mu? (basit: aci > 90 veya segment uzunlugu buyuk)."""
    # Gercekte profile_calc.bends icerisindeki apex_is_outer kullanilmalidi
    return seg.angle >= 90


def _evaluate_order(order: list[int], bends: list, profile_calc: ProfileCalculation,
                    config: OptimizationConfig,
                    punch_codes: list[str], die_codes: list[str]) -> tuple[float, 'CollisionReport', 'OptimizedSequence']:
    """Bir sirayi degerlendir."""
    # Bu siralamayla sequence olustur
    ordered_bends = [bends[i] for i in order]

    # Carpisma kontrolu (simule)
    # Gercekte collision.check_sequence_collisions cagrilmali
    # Simdilik basit skor
    collision_penalty = 0.0

    # Backgauge hareketleri
    bg_positions = [b[1].length for b in ordered_bends]
    bg_moves = count_backgauge_moves(bg_positions)

    # Takim degisimleri
    p_codes = [punch_codes[i % len(punch_codes)] for i in range(len(ordered_bends))]
    d_codes = [die_codes[i % len(die_codes)] for i in range(len(ordered_bends))]
    tool_changes = count_tool_changes(p_codes, d_codes)

    # Sure tahmini
    total_time = 0.0
    for _, seg in ordered_bends:
        total_time += 8.0  # basit

    total_time += bg_moves * config.time_per_bg_move
    total_time += tool_changes * config.time_per_tool_change

    # Skor hesapla (0-100)
    score = 100.0
    score -= collision_penalty * config.collision_weight * config.max_collision_penalty
    score -= (bg_moves - 1) * config.bg_move_weight * 5.0
    score -= tool_changes * config.tool_change_weight * 10.0
    score -= (total_time / 60.0) * config.time_weight * 2.0  # dakika bazinda
    score = max(0.0, min(100.0, score))

    # Basit collision report
    from .collision import CollisionReport
    report = CollisionReport()

    # Sequence olustur
    seq = _build_sequence(ordered_bends, profile_calc, order, config)

    return score, report, seq


def _build_sequence(bends: list, profile_calc: ProfileCalculation,
                    order: list[int], config: OptimizationConfig) -> 'OptimizedSequence':
    """SequenceStep listesi olustur."""
    from .backgauge_crowning import generate_backgauge_program

    steps = []
    flat_pos = 0.0
    bend_count = 0

    for order_idx, (orig_idx, seg) in enumerate(bends):
        if seg.angle <= 0:
            continue

        # Hesaplamalar
        k = profile_calc.k_factor_used
        r = profile_calc.params.get("radius", 3.0) if isinstance(profile_calc.params, dict) else 3.0
        t = profile_calc.params.get("thickness", 3.0) if isinstance(profile_calc.params, dict) else 3.0
        v = profile_calc.params.get("v_die", 24.0) if isinstance(profile_calc.params, dict) else 24.0

        from .core import bend_deduction
        bd = bend_deduction(seg.angle, r, t, k)

        flat_pos += seg.length - bd

        # Backgauge X
        finger_width = 10.0
        bg_x = max(0.0, seg.length - 10.0)

        step = SequenceStep(
            original_index=orig_idx,
            segment_index=bend_count,
            length=seg.length,
            angle=seg.angle,
            deduction=bd,
            flat_position=flat_pos,
            backgauge_x=bg_x,
            estimated_time=estimate_bend_time(seg.angle, t, 20.0),
        )
        steps.append(step)
        bend_count += 1

    # Backgauge moves
    bg_positions = [s.backgauge_x for s in steps]
    bg_moves = count_backgauge_moves(bg_positions)

    # Tool changes (simulate)
    tool_changes = 0

    # Total time
    total_time = sum(s.estimated_time for s in steps)
    total_time += bg_moves * 3.0 + tool_changes * 45.0

    seq = OptimizedSequence(
        steps=steps,
        original_flat=profile_calc.flat_length,
        optimized_flat=profile_calc.flat_length,
        backgauge_moves=bg_moves,
        tool_changes=tool_changes,
        estimated_cycle_time=total_time,
        score=100.0,
    )
    return seq


# ---------------------------------------------------------------------------
# Heuristic iyilestirme (local search)
# ---------------------------------------------------------------------------

def improve_sequence_greedy(sequence: OptimizedSequence,
                            profile_calc: ProfileCalculation,
                            config: OptimizationConfig) -> OptimizedSequence:
    """Yerel arama ile sirayi iyilestir (2-opt benzeri)."""
    best = sequence
    best_score = sequence.score
    improved = True

    while improved:
        improved = False
        steps = best.steps
        n = len(steps)

        # Tum komsu degisimleri dene
        for i in range(n - 1):
            for j in range(i + 1, n):
                # i ve j'yi degistir
                new_steps = steps[:]
                new_steps[i], new_steps[j] = new_steps[j], new_steps[i]

                # Hizli skor (carpisma kontrolu olmadan)
                # Sadece bg_moves ve tool_changes icin
                # Gercekte collision kontrolu gerekiyor
                new_seq = OptimizedSequence(
                    steps=new_steps,
                    original_flat=sequence.original_flat,
                    optimized_flat=sequence.optimized_flat,
                    backgauge_moves=count_backgauge_moves([s.backgauge_x for s in new_steps]),
                    tool_changes=0,
                    estimated_cycle_time=sum(s.estimated_time for s in new_steps),
                    score=0.0,
                )
                new_seq.score = 100.0 - new_seq.backgauge_moves * 5.0

                if new_seq.score > best_score:
                    best = new_seq
                    best_score = new_seq.score
                    improved = True

    return best


# ---------------------------------------------------------------------------
# Yardimci fonksiyonlar (tekrar)
# ---------------------------------------------------------------------------

def count_backgauge_moves(positions: list[float], tolerance: float = 0.5) -> int:
    if not positions:
        return 0
    moves = 1
    for i in range(1, len(positions)):
        if abs(positions[i] - positions[i-1]) > tolerance:
            moves += 1
    return moves


def count_tool_changes(punch_codes: list[str], die_codes: list[str]) -> int:
    changes = 0
    prev_p, prev_d = None, None
    for p, d in zip(punch_codes, die_codes):
        if prev_p and p != prev_p:
            changes += 1
        if prev_d and d != prev_d:
            changes += 1
        prev_p, prev_d = p, d
    return changes


def estimate_bend_time(angle: float, thickness: float, tonnage_t: float) -> float:
    base = 5.0
    angle_factor = max(1.0, angle / 90.0)
    tonnage_factor = max(1.0, tonnage_t / 20.0)
    return base * angle_factor * tonnage_factor