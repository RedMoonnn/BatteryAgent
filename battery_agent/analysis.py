import os
import logging
import numpy as np
from typing import Dict, Any, List, Optional, Tuple

from battery_agent.schemas import SimulationResult
from battery_agent.utils.exp import calculate_loss, log_experiment_csv
from battery_agent.utils.plot import plot_multiple_curves, plot_sim_capacity
# Note: We might need to adjust imports if we move things around, but for now we use existing utils.

logger = logging.getLogger(__name__)

class ResultAnalyzer:
    """
    Handles analysis of simulation results:
    - Computing metrics (Loss)
    - Plotting
    - Saving results
    """

    def __init__(self, results_dir: str):
        self.results_dir = results_dir
        self.plot_dir = os.path.join(results_dir, "plot")
        os.makedirs(self.plot_dir, exist_ok=True)

    def analyze(self, 
                result: SimulationResult, 
                ori_data: Any, # Real data
                cycle_idxs: List[int],
                param_set_name: str,
                model_name: str,
                test_id: str,
                return_loss: bool = True
               ) -> Tuple[str, Dict[str, Any], List[Dict[str, float]]]:
        """
        Performs full analysis similar to the legacy 'simulate_capacity' tail logic.
        Returns:
            context (str): Text description of the result.
            detail_info (dict): Detailed cycle info.
            losses (list): List of loss dictionaries per cycle.
        """
        
        if not result.success or result.solution is None:
            return f"Simulation failed: {result.error_message}", {}, []

        sim_solution = result.solution
        
        # 1. Plotting and Context Generation
        # We reuse the existing util function but wrap it neatly.
        # Note: plot_multiple_curves expects a 'sim' object that has a 'solution' attribute.
        # Our result.solution IS the solution object. 
        # The existing plot code expects 'sim.solution'.
        # We create a mock object to satisfy the legacy plot interface without rewriting it entirely yet.
        class MockSim:
            def __init__(self, sol):
                self.solution = sol
        
        mock_sim = MockSim(sim_solution)

        is_success, context, detail_info = self._plot_and_describe(
            mock_sim, ori_data, cycle_idxs, model_name, param_set_name, test_id
        )
        
        # Add capacity info to context
        for cycle_idx in cycle_idxs:
            try:
                # Check if cycle exists in solution
                if cycle_idx >= len(sim_solution.cycles):
                    continue
                    
                capacity = sim_solution.cycles[cycle_idx]["Discharge capacity [A.h]"].entries[-1]
                
                # Fetch target capacity if available
                # Note: ori_data structure varies (dict or list), handling broadly here
                target_capacity = None
                if isinstance(ori_data, dict) and cycle_idx in ori_data:
                     # Access logic depends on exact ori_data structure from `load_simulated_battery_data`
                     pass 
                # Simplification: legacy code handled target_capacity lookup inside plotting or passed it.
                # For now, we append the capacity we found.
                
                context += f'Cycle {cycle_idx} simulated capacity: {capacity:.4f} Ah\n'
            except Exception as e:
                logger.warning(f"Failed to extract capacity for cycle {cycle_idx}: {e}")

        # 2. Compute Loss (if requested)
        all_loss_metrics = []
        if return_loss:
            for cycle_idx in cycle_idxs:
                try:
                    # reusing utils.exp.calculate_loss which behaves well
                    # It expects 'sim' (MockSim works) and 'target_cycle_data'
                    # Warning: calculate_loss implementation in utils/exp.py expects target_cycle_data[cycle_idx]
                    loss = calculate_loss(mock_sim, ori_data, cycle_idx=cycle_idx)
                    all_loss_metrics.append(loss)
                except Exception as e:
                    logger.error(f"Loss calculation failed for cycle {cycle_idx}: {e}")
            
            # Append loss info to context
            if all_loss_metrics:
                 context += "Performance metrics:\n"
                 # Simple average for context
                 keys = all_loss_metrics[0].keys()
                 means = {k: sum(d[k] for d in all_loss_metrics) / len(all_loss_metrics) for k in keys}
                 for k, v in means.items():
                     context += f"Mean {k}: {v:.4f}\n"

        return context, detail_info, all_loss_metrics

    def _plot_and_describe(self, sim, ori_data, cycle_idxs, model, param, identifier):
        """Wrapper for the legacy plot_multiple_curves function to keep main logic clean."""
        # This function returns (context, detail_info)
        # Note: legacy plot_multiple_curves returns (context, detail_info) directly.
        context, detail_info = plot_multiple_curves(
            sim=sim,
            ori_data=ori_data,
            cycle_idxs=cycle_idxs,
            is_plot=False, # We usually don't want popups in backend
            is_save=True,
            save_dir=self.plot_dir,
            model=model,
            param=param,
            id=identifier,
            add_request=False # We handle prompt generation separately in Agent
        )
        return True, context, detail_info
