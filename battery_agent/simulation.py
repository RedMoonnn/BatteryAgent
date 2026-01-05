import pybamm
import time
import logging
from typing import Optional, Dict, Any, List

from battery_agent.schemas import SimulationConfig, SimulationResult
from battery_agent.constants import DEFAULT_MODEL_OPTIONS

logger = logging.getLogger(__name__)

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
            solver = pybamm.CasadiSolver(mode="safe", dt_max=60)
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
            "Rest for 120 second",
            "Charge at C/2 until 4.2 V",
            "Rest for 120 second",
            "Hold at 4.2 V until 50 mA",
            "Rest for 90 second",
            "Discharge at C/2 until 2.7 V",
            "Rest for 90 second",
        )] * 1) # Default to 1 cycle if unspecified, or let caller control cycles
