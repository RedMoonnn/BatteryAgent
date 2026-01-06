import pybamm
import time
import logging
from typing import Optional, Dict, Any, List

from battery_agent.schemas import SimulationConfig, SimulationResult
from battery_agent.constants import DEFAULT_MODEL_OPTIONS

logger = logging.getLogger(__name__)

DEFAULT_CASADI_SOLVER_KWARGS: Dict[str, Any] = {
    "mode": "safe",
    "dt_max": 60,
    # Keep the current behavior as defaults; can be overridden via SimulationConfig.solver_config
    "extra_options_setup": {
        "max_num_steps": 2500,
        "abstol": 1e-4,
        "reltol": 1e-4,
    },
}

# Keep this in sync with the pybamm.CasadiSolver signature (pybamm==25.6.0 in this env).
_CASADI_SOLVER_ALLOWED_KWARGS = {
    "mode",
    "rtol",
    "atol",
    "root_method",
    "root_tol",
    "max_step_decrease_count",
    "dt_max",
    "extrap_tol",
    "on_extrapolation",
    "extra_options_setup",
    "extra_options_call",
    "return_solution_if_failed_early",
    "perturb_algebraic_initial_conditions",
    "integrators_maxcount",
}


def build_casadi_solver(solver_config: Optional[Dict[str, Any]] = None) -> pybamm.CasadiSolver:
    """
    Build a pybamm.CasadiSolver from an optional config dict.

    Supported formats:
    - Flat dict of CasadiSolver kwargs, e.g. {"mode": "safe", "dt_max": 30, ...}
    - Nested dict with "kwargs", e.g. {"type": "casadi", "kwargs": {...}}
    """
    cfg: Dict[str, Any] = {}
    if isinstance(solver_config, dict):
        if isinstance(solver_config.get("kwargs"), dict):
            cfg = dict(solver_config["kwargs"])
        else:
            cfg = dict(solver_config)

    # Merge defaults with overrides (deep-merge for extra_options_* dicts).
    merged = dict(DEFAULT_CASADI_SOLVER_KWARGS)

    # Handle deep-merge semantics for nested dict options
    if "extra_options_setup" in cfg:
        override = cfg.get("extra_options_setup")
        if override is None:
            merged["extra_options_setup"] = None
        elif isinstance(override, dict) and isinstance(DEFAULT_CASADI_SOLVER_KWARGS.get("extra_options_setup"), dict):
            merged["extra_options_setup"] = {**DEFAULT_CASADI_SOLVER_KWARGS["extra_options_setup"], **override}
        else:
            merged["extra_options_setup"] = override
        cfg.pop("extra_options_setup", None)

    if "extra_options_call" in cfg:
        override = cfg.get("extra_options_call")
        if override is None:
            merged["extra_options_call"] = None
        elif isinstance(override, dict):
            # no default provided, but keep the override dict as-is
            merged["extra_options_call"] = dict(override)
        else:
            merged["extra_options_call"] = override
        cfg.pop("extra_options_call", None)

    # Shallow-merge remaining overrides
    merged.update(cfg)

    # Filter unsupported keys to avoid runtime TypeError from unexpected config entries
    solver_kwargs = {k: v for k, v in merged.items() if k in _CASADI_SOLVER_ALLOWED_KWARGS and v is not None}
    return pybamm.CasadiSolver(**solver_kwargs)


class BatterySimulator:
    """
    Handles the execution of PyBaMM simulations.
    This class is pure: input config -> output result.
    No plotting or file I/O inside.
    """

    def __init__(self):
        pass

    def run(self, config: SimulationConfig) -> SimulationResult:
        try:
            # 1. Select Model
            model = self._get_model(config.model_name, config.model_options)

            # 2. Prepare Parameters
            param = self._prepare_parameters(config.param_set_name, config.params_to_update)

            # 3. Prepare Experiment
            experiment = self._prepare_experiment(config.experiment_protocol, param)

            # 4. Create and Solve Simulation
            solver = build_casadi_solver(config.solver_config)
            sim = pybamm.Simulation(
                model,
                parameter_values=param,
                experiment=experiment,
                solver=solver
            )
            
            # Use try-block for the solve call specifically
            start_time = time.time()
            sim.solve()
            elapsed = time.time() - start_time
            logger.info(f"Simulation solved in {elapsed:.2f}s")
            
            # 5. Extract results
            # We assume we care about the last cycle's discharge capacity for now, consistent with legacy code.
            # But we store the whole solution in the result object for the analyzer to use.
            
            # Safeguard: check if solution has cycles
            if not sim.solution.cycles:
                 return SimulationResult(success=False, error_message="No cycles in solution")

            # Extract last cycle capacity as a quick metric
            last_cycle = sim.solution.cycles[-1]
            # Note: The key string might vary depending on model options, but usually standard.
            capacity = last_cycle["Discharge capacity [A.h]"].entries[-1]

            return SimulationResult(
                success=True,
                solution=sim.solution,
                capacity=capacity
            )

        except Exception as e:
            # Handle solver errors more gracefully (it's expected when Agent explores bad params)
            if "IDASolve" in str(e) or "CVode" in str(e) or "convergence failed" in str(e):
                logger.warning(f"Simulation failed (physics convergence error): {e}")
            else:
                logger.error(f"Simulation failed: {e}", exc_info=True)
            return SimulationResult(success=False, error_message=str(e))

    def _get_model(self, model_name: str, options: Optional[Dict[str, Any]] = None):
        if options is None:
            options = DEFAULT_MODEL_OPTIONS
        
        # Ensure options are dict
        if not isinstance(options, dict):
             options = DEFAULT_MODEL_OPTIONS

        if model_name == 'SPM':
            return pybamm.lithium_ion.SPM(options=options)
        elif model_name == 'SPMe':
            return pybamm.lithium_ion.SPMe(options=options)
        elif model_name == 'DFN':
            return pybamm.lithium_ion.DFN(options=options)
        else:
            raise ValueError(f"Unknown model name: {model_name}")

    def _prepare_parameters(self, param_set_name: str, params_to_update: Dict[str, float]) -> pybamm.ParameterValues:
        # Load base parameters
        # Support for specific parameter sets like in the original code
        param = pybamm.ParameterValues(param_set_name)
        
        # Legacy compatibility: Merge Chen2020 if needed for Prada2013/ORegan2022
        if param_set_name in ['Prada2013', 'ORegan2022']:
            params_Chen2020 = pybamm.ParameterValues('Chen2020')
            append_params = {}
            for i in params_Chen2020:
                if i not in param:
                    append_params[i] = params_Chen2020[i]
            param.update(append_params, check_already_exists=False)

        # Update with search parameters
        if params_to_update:
            param.update(params_to_update, check_already_exists=False)
            
        return param

    def _prepare_experiment(self, protocol: List[str], param_values: pybamm.ParameterValues) -> pybamm.Experiment:
        # If protocol is provided, use it. 
        # Note: The original code had logic to use 'make_cccv' if ori_settings was a dict.
        # Here we assume the caller has already constructed the protocol list/object or passed the correct strings.
        
        # If config.experiment_protocol contains pybamm objects (like Experiment), return it directly
        if isinstance(protocol, pybamm.Experiment):
            return protocol
            
        if protocol and isinstance(protocol, list):
             return pybamm.Experiment(protocol)
        
        # Default experiment fallback (CALCE) if empty list
        # This fallback logic was in the original pybamm_runner.
        return pybamm.Experiment([(
            "Rest for 1 second",
            "Charge at 0.2C until 4.2 V",
            "Rest for 1 second",
            "Hold at 4.2 V until C/20",
            "Rest for 90 second",
            "Discharge at 0.2C until 2.5 V",
            "Rest for 90 second",
        )] * 1) # Default to 1 cycle if unspecified, or let caller control cycles
