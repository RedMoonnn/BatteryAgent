from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any

@dataclass
class SimulationConfig:
    """Configuration for a single battery simulation run."""
    model_name: str
    param_set_name: str
    params_to_update: Dict[str, float]
    experiment_protocol: List[str] = field(default_factory=list)
    model_options: Optional[Dict[str, Any]] = None
    # Solver configuration (e.g. CasadiSolver kwargs). If omitted, defaults are used.
    solver_config: Optional[Dict[str, Any]] = None
    
    # Optional metadata
    test_id: Optional[str] = None
    target_capacity: Optional[float] = None


@dataclass
class SimulationResult:
    """Result of a simulation run."""
    success: bool
    solution: Any = None  # The PyBaMM solution object
    capacity: Optional[float] = None
    error_message: Optional[str] = None
    metrics: Dict[str, float] = field(default_factory=dict)
    
    # Store relevant time/capacity data for easier plotting later without full solution object if needed
    cycle_data: List[Dict[str, Any]] = field(default_factory=list)
