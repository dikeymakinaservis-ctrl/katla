"""Katla - Ana paket."""

# Surum tek kaynak: bu satir. main_window ve tools/make_version_info.py buradan okur.
__version__ = "3.1"

# Core matematik
from .core import (
    MATERIALS, STANDARD_V,
    SingleBend, ProfileSegment, ProfileResult,
    compute_profile, compute_cone,
    bend_allowance, bend_deduction, k_factor,
    tonnage_per_meter, kn_to_ton,
    min_flange, min_inside_radius, recommend_die,
    material, material_names, material_code, fmt, fmt_signed,
)

# Makine veritabani
from .machine import (
    Machine, MachineType, ToolStyle,
    FrameSpec, RamSpec, ClampSpec, HolderSpec,
    WTClampSpec, WTRailSpec, BedClampSpec,
    PanelSpec, FootPedalSpec,
    get_machine, list_machines,
    machines_by_tonnage, machines_by_length,
    MACHINES,
)

# Takim veritabani
from .tooling import (
    Tool, ToolType,
    PROMACAM_PUNCHES, PROMACAM_DIES,
    WT_PUNCHES, WT_DIES,
    EUROPEAN_PUNCHES, EUROPEAN_DIES,
    AMERICAN_PUNCHES, AMERICAN_DIES,
    HOLDERS,
    get_tool, get_tools_by_style, get_tools_by_type,
    get_punches, get_dies, get_holders,
    find_die_for_v, find_punch_for_angle,
    recommend_tooling,
    ALL_TOOLS,
)

# Profil sablonlari
from .profiles import (
    ProfileType, ProfileTemplate, ProfileCalculation,
    PROFILE_TEMPLATES, SEGMENT_GENERATORS,
    create_profile_segments, get_profile_template,
    list_profile_templates, calculate_profile,
    generate_u_channel, generate_z_profile, generate_omega,
    generate_hat_profile, generate_c_profile, generate_j_profile,
    generate_corner_bend_l,
)

# Büküm sirasi / Olcum
from .bend_sequence import (
    FoldCard, BendSequence, SingleBendMeasurement,
)

# Is gecmisi
from .jobs import (
    Job, JobStatus, JobType,
    BendRecord, ProfileBendRecord, ProfileRecord,
    ConeRecord, MeasurementRecord,
    JobStore, get_job_store,
)

# Carpisma kontrolu
from .collision import (
    CollisionType, Severity, CollisionResult, CollisionReport,
    check_sequence_collisions, recommend_tooling_no_collision,
)

# Backgauge & Crowning
from .backgauge_crowning import (
    BackgaugeStep, BackgaugeProgram, CrowningCompensation,
    generate_backgauge_program, calculate_crowning,
)

# Optimizasyon
from .optimizer import (
    OptimizationGoal, OptimizationConfig,
    SequenceStep, OptimizedSequence,
    optimize_bend_sequence, improve_sequence_greedy,
)

# DXF cikti
from .dxf_export import (
    DxfDocument, DxfEntity,
    export_flat_pattern_dxf, save_dxf_file,
)

# PDF rapor
from . import report

# CNC / G-Code
from .cnc_export import (
    CNCFormat, BendDirection, CNCProgram, CNCBendCommand,
    export_cnc, export_optimized_sequence, backgauge_to_cnc,
)

# Springback
from .springback import (
    SpringbackModel, MaterialGroup, SpringbackParams, SpringbackResult,
    SpringbackDatabase,
    springback_empirical, springback_analytical,
    springback_machine_compensated, springback_learned,
    calculate_springback, quick_springback,
    springback_coefficient_table,
)

# Maliyet tahmini
from .cost_estimation import (
    CostComponent, CostRate, CostBreakdown, CostEstimate,
    DEFAULT_RATES, MATERIAL_PRICES, MACHINE_HOURLY_RATES,
    estimate_total_cost, quick_bend_cost,
    estimate_material_cost, estimate_machine_time,
    estimate_labor, estimate_tool_wear, estimate_setup_cost,
    estimate_handling, estimate_quality_cost, estimate_scrap_cost,
    cost_per_bend, cost_per_kg, compare_scenarios,
)

# DXF Import / Unfolding
from .unfolding import (
    DxfParser, DxfLine, DxfArc, DxfPolyline,
    DetectedBend, UnfoldResult,
    parse_dxf_file, detect_bends_from_dxf,
    unfold_from_bends, unfold_from_dxf_file, unfold_from_dxf_string,
    export_unfold_dxf, unfold_from_step_file,
)

# Ozel Takim Tasarimi
from .custom_tool import (
    PunchType, DieType, HolderType,
    ToolGeometry, CustomTool, CustomToolLibrary,
    create_standard_punch, create_gooseneck_punch,
    create_single_v_die, create_double_v_die,
    create_promecam_upper_holder,
    validate_tool_geometry, ValidationResult,
    get_tool_library, DEFAULT_LIBRARY_PATH,
)

# Simulasyon
from .simulation import (
    SimulationState, ViewMode, SimulationConfig,
    SimulationFrame, SimulationResult,
    BendingSimulator, BendPhysics,
    simulate_bending, quick_simulate,
)

# Sablonlar & Batch
from .templates import (
    TemplateCategory, TemplateParameter, ProjectTemplate,
    TemplateManager, BatchItem, BatchJob, BatchProcessor,
    create_standard_bend_template, create_u_channel_template,
    create_omega_template, create_cone_template, create_batch_template,
    BUILTIN_TEMPLATES,
    get_template_manager, get_batch_processor,
)

# Malzeme Veritabani
from .material_db import (
    MaterialCategory, SupplierType, PriceUnit,
    MaterialGrade, Supplier, PriceEntry, StockItem, PurchaseOrder,
    MaterialDatabase, get_material_database,
)

# Temalar, onizleme, arayuz bilesenleri
from . import theme, widgets, preview, views, main_window, cli, app

__all__ = [
    # Core
    "MATERIALS", "STANDARD_V",
    "SingleBend", "ProfileSegment", "ProfileResult",
    "compute_profile", "compute_cone",
    "bend_allowance", "bend_deduction", "k_factor",
    "tonnage_per_meter", "kn_to_ton",
    "min_flange", "min_inside_radius", "recommend_die",
    "material", "material_names", "material_code", "fmt", "fmt_signed",
    # Machine
    "Machine", "MachineType", "ToolStyle",
    "FrameSpec", "RamSpec", "ClampSpec", "HolderSpec",
    "WTClampSpec", "WTRailSpec", "BedClampSpec",
    "PanelSpec", "FootPedalSpec",
    "get_machine", "list_machines", "machines_by_tonnage",
    "machines_by_length", "MACHINES",
    # Tooling
    "Tool", "ToolType",
    "PROMACAM_PUNCHES", "PROMACAM_DIES",
    "WT_PUNCHES", "WT_DIES",
    "EUROPEAN_PUNCHES", "EUROPEAN_DIES",
    "AMERICAN_PUNCHES", "AMERICAN_DIES",
    "HOLDERS",
    "get_tool", "get_tools_by_style", "get_tools_by_type",
    "get_punches", "get_dies", "get_holders",
    "find_die_for_v", "find_punch_for_angle", "recommend_tooling",
    "ALL_TOOLS",
    # Profiles
    "ProfileType", "ProfileTemplate", "ProfileCalculation",
    "PROFILE_TEMPLATES", "SEGMENT_GENERATORS",
    "create_profile_segments", "get_profile_template",
    "list_profile_templates", "calculate_profile",
    "generate_u_channel", "generate_z_profile", "generate_omega",
    "generate_hat_profile", "generate_c_profile", "generate_j_profile",
    "generate_corner_bend_l",
    # Bend Sequence
    "FoldCard", "BendSequence", "SingleBendMeasurement",
    # Jobs
    "Job", "JobStatus", "JobType",
    "BendRecord", "ProfileBendRecord", "ProfileRecord",
    "ConeRecord", "MeasurementRecord",
    "JobStore", "get_job_store",
    # Collision
    "CollisionType", "Severity", "CollisionResult", "CollisionReport",
    "check_sequence_collisions", "recommend_tooling_no_collision",
    # Backgauge/Crowning
    "BackgaugeStep", "BackgaugeProgram", "CrowningCompensation",
    "generate_backgauge_program", "calculate_crowning",
    # Optimizer
    "OptimizationGoal", "OptimizationConfig",
    "SequenceStep", "OptimizedSequence",
    "optimize_bend_sequence", "improve_sequence_greedy",
    # DXF Export
    "DxfDocument", "DxfEntity",
    "export_flat_pattern_dxf", "save_dxf_file",
    # Report
    "report",
    # CNC
    "CNCFormat", "BendDirection", "CNCProgram", "CNCBendCommand",
    "export_cnc", "export_optimized_sequence", "backgauge_to_cnc",
    # Springback
    "SpringbackModel", "MaterialGroup", "SpringbackParams", "SpringbackResult",
    "SpringbackDatabase",
    "springback_empirical", "springback_analytical",
    "springback_machine_compensated", "springback_learned",
    "calculate_springback", "quick_springback",
    "springback_coefficient_table",
    # Cost
    "CostComponent", "CostRate", "CostBreakdown", "CostEstimate",
    "DEFAULT_RATES", "MATERIAL_PRICES", "MACHINE_HOURLY_RATES",
    "estimate_total_cost", "quick_bend_cost",
    "estimate_material_cost", "estimate_machine_time",
    "estimate_labor", "estimate_tool_wear", "estimate_setup_cost",
    "estimate_handling", "estimate_quality_cost", "estimate_scrap_cost",
    "cost_per_bend", "cost_per_kg", "compare_scenarios",
    # Unfolding
    "DxfParser", "DxfLine", "DxfArc", "DxfPolyline",
    "DetectedBend", "UnfoldResult",
    "parse_dxf_file", "detect_bends_from_dxf",
    "unfold_from_bends", "unfold_from_dxf_file", "unfold_from_dxf_string",
    "export_unfold_dxf", "unfold_from_step_file",
    # Custom Tool
    "PunchType", "DieType", "HolderType",
    "ToolGeometry", "CustomTool", "CustomToolLibrary",
    "create_standard_punch", "create_gooseneck_punch",
    "create_single_v_die", "create_double_v_die",
    "create_promecam_upper_holder",
    "validate_tool_geometry", "ValidationResult",
    "get_tool_library", "DEFAULT_LIBRARY_PATH",
    # Simulation
    "SimulationState", "ViewMode", "SimulationConfig",
    "SimulationFrame", "SimulationResult",
    "BendingSimulator", "BendPhysics",
    "simulate_bending", "quick_simulate",
    # Templates/Batch
    "TemplateCategory", "TemplateParameter", "ProjectTemplate",
    "TemplateManager", "BatchItem", "BatchJob", "BatchProcessor",
    "create_standard_bend_template", "create_u_channel_template",
    "create_omega_template", "create_cone_template", "create_batch_template",
    "BUILTIN_TEMPLATES",
    "get_template_manager", "get_batch_processor",
    # Material DB
    "MaterialCategory", "SupplierType", "PriceUnit",
    "MaterialGrade", "Supplier", "PriceEntry", "StockItem", "PurchaseOrder",
    "MaterialDatabase", "get_material_database",
    # Submodules
    "theme", "widgets", "preview", "views", "main_window", "cli", "app",
    "machine", "tooling", "profiles", "bend_sequence",
    "jobs", "collision", "backgauge_crowning", "optimizer",
    "dxf_export", "springback", "cost_estimation",
    "unfolding", "custom_tool", "simulation", "templates",
    "material_db", "cnc_export",
]