import time
import json
import logging
import sys
import os

# Ensure we can import from battery_agent which is two levels up from specific baseline execution context, 
# or just one level up from project root. Assuming project root is needed.
# Typically run from project root, but let's be safe.
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))

from battery_agent.simulation import BatterySimulator
from battery_agent.analysis import ResultAnalyzer
from battery_agent.schemas import SimulationConfig
from battery_agent.utils.data import load_and_visualize_real_data, construct_sim_data
from battery_agent.utils.exp import calculate_loss # Re-use exp utils
from loss.factory import LossFactory # Keep local loss factory if it is specific to BO specific logic, or consider migrating later.

logger = logging.getLogger(__name__)

def black_box_function(exp_idx,
                       configs,
                       time_stamp,
                       parameterization,
                       name_mapping,
                       scale_factor,
                       baseline_sim_data=None):
    """
    Unified black box function, routing based on experiment type.
    """
    experiment_type = configs.get("exp.EXPERIMENT_TYPE", "real_vs_sim")

    if experiment_type == "sim_vs_sim":
        return black_box_function_sim_vs_sim(exp_idx, configs, time_stamp,
                                             parameterization, name_mapping,
                                             scale_factor, baseline_sim_data)
    else:
        return black_box_function_real_vs_sim(exp_idx, configs, time_stamp,
                                              parameterization, name_mapping,
                                              scale_factor)


def black_box_function_real_vs_sim(exp_idx, configs, time_stamp,
                                   parameterization, name_mapping,
                                   scale_factor):
    """Real Data vs Sim Black Box"""
    iteration_start_time = time.time()
    total_loss = 1e6 # Default high loss
    loss_list = {}

    # 1. Parameter Prep
    fixed_parameters = configs.get("BO.fixed_parameters", {})
    
    # Scale back
    params_to_update = {
        name_mapping[k]: (v / scale_factor)
        for k, v in parameterization.items()
    }
    
    if fixed_parameters:
        params_to_update.update(fixed_parameters)

    # 2. Setup Modules
    simulator = BatterySimulator()
    
    try:
        real_data = load_and_visualize_real_data(time_stamp=time_stamp)
        if real_data is None:
             raise ValueError("Real data could not be loaded.")
        
        # 3. Config & Run
        pybamm_configs = configs.get("pybamm")
        # NOTE(配置字段用法说明)
        # - 透传到仿真层：MODEL_NAME / DEFAULT_PARAMS_SET / MODEL_OPTIONS / SOLVER -> SimulationConfig
        # - 上层消费/加工：SINGLE_CYCLE + exp.EXP_CYCLES -> sim_config.experiment_protocol
        sim_config = SimulationConfig(
            model_name=pybamm_configs.get("MODEL_NAME", "SPMe"),
            param_set_name=pybamm_configs.get("DEFAULT_PARAMS_SET", "Chen2020"),
            params_to_update=params_to_update,
            model_options=pybamm_configs.get("MODEL_OPTIONS"),
            solver_config=pybamm_configs.get("SOLVER"),
            test_id=f"bo_exp_{exp_idx}",
            experiment_protocol=None
        )
        
        cycles = configs.get("exp.EXP_CYCLES", 1)
        single_cycle = pybamm_configs.get("SINGLE_CYCLE")
        if single_cycle:
             cycle_tuple = tuple(single_cycle)
             sim_config.experiment_protocol = [cycle_tuple] * cycles

        logger.info(f"[INFO] Running Simulation...")
        result = simulator.run(sim_config)
        
        if not result.success:
            logger.info(f"[Error] Simulation failed: {result.error_message}")
            return {"black_box_output": (-abs(total_loss), 0.0)}, {}, total_loss

        # 4. Data Construction & Loss
        sim_data = construct_sim_data(result.solution)
        
        for loss_name in configs.get("BO.loss_setting.loss_type").keys():
            loss_list[loss_name] = {"loss_name": loss_name}
            loss_calculator = LossFactory.get_loss(loss_name)
            
            try:
                kwargs = {
                    'calculate_type': configs.get(f"BO.loss_setting.loss_type.{loss_name}.calculate_type"),
                    'calculate_cycles': configs.get(f"BO.loss_setting.loss_type.{loss_name}.calculate_cycles"),
                    'experiment_type': "real_vs_sim"
                }
                loss_value = loss_calculator.calculate_loss(real_data, sim_data, **kwargs)
                loss_list[loss_name]["loss_value"] = loss_value
            except Exception as e:
                logger.error(f"[ERROR] {loss_name} calc failed: {e}")
                loss_list[loss_name]["loss_value"] = 1e6

        total_loss = LossFactory.get_loss("total").calculate_loss(loss_list=loss_list)

    except Exception as e:
        logger.error(f"[ERROR] Black box exception: {e}", exc_info=True)
        return {"black_box_output": (-abs(total_loss), 0.0)}, loss_list, total_loss

    iteration_end_time = time.time()
    logger.info(f"[INFO] Iteration time: {iteration_end_time - iteration_start_time:.2f}s")
    return {"black_box_output": (-abs(total_loss), 0.0)}, loss_list, total_loss

def black_box_function_sim_vs_sim(exp_idx, configs, time_stamp,
                                  parameterization, name_mapping, scale_factor,
                                  baseline_sim_data):
    """Sim vs Sim Black Box"""
    iteration_start_time = time.time()
    total_loss = 1e6
    loss_list = {}

    # 1. Parameter Prep
    fixed_parameters = configs.get("BO.fixed_parameters", {})
    
    # Scale back
    params_to_update = {
        name_mapping[k]: (v / scale_factor)
        for k, v in parameterization.items()
    }
    
    if fixed_parameters:
        params_to_update.update(fixed_parameters)

    # 2. Setup Modules
    simulator = BatterySimulator()
    
    try:
        if baseline_sim_data is None:
             raise ValueError("Baseline simulation data is missing.")
        
        # 3. Config & Run
        pybamm_configs = configs.get("pybamm")
        # NOTE(配置字段用法说明)
        # - 透传到仿真层：MODEL_NAME / DEFAULT_PARAMS_SET / MODEL_OPTIONS / SOLVER -> SimulationConfig
        # - 上层消费/加工：SINGLE_CYCLE + exp.EXP_CYCLES -> sim_config.experiment_protocol
        sim_config = SimulationConfig(
            model_name=pybamm_configs.get("MODEL_NAME", "SPMe"),
            param_set_name=pybamm_configs.get("DEFAULT_PARAMS_SET", "Chen2020"),
            params_to_update=params_to_update,
            model_options=pybamm_configs.get("MODEL_OPTIONS"),
            solver_config=pybamm_configs.get("SOLVER"),
            test_id=f"bo_sim_vs_sim_exp_{exp_idx}",
            experiment_protocol=None
        )
        
        cycles = configs.get("exp.EXP_CYCLES", 1)
        single_cycle = pybamm_configs.get("SINGLE_CYCLE")
        if single_cycle:
             cycle_tuple = tuple(single_cycle)
             sim_config.experiment_protocol = [cycle_tuple] * cycles

        logger.info(f"[INFO] Running Simulation for Trial {exp_idx}...")
        result = simulator.run(sim_config)
        
        if not result.success:
            logger.info(f"[Error] Simulation failed: {result.error_message}")
            return {"black_box_output": (-abs(total_loss), 0.0)}, {}, total_loss

        # 4. Data Construction & Loss
        sim_data = construct_sim_data(result.solution)
        
        for loss_name in configs.get("BO.loss_setting.loss_type").keys():
            loss_list[loss_name] = {"loss_name": loss_name}
            loss_calculator = LossFactory.get_loss(loss_name)
            
            try:
                kwargs = {
                    'calculate_type': configs.get(f"BO.loss_setting.loss_type.{loss_name}.calculate_type"),
                    'calculate_cycles': configs.get(f"BO.loss_setting.loss_type.{loss_name}.calculate_cycles"),
                    'experiment_type': "sim_vs_sim"
                }
                # Use baseline_sim_data as the reference
                loss_value = loss_calculator.calculate_loss(baseline_sim_data, sim_data, **kwargs)
                loss_list[loss_name]["loss_value"] = loss_value
            except Exception as e:
                logger.error(f"[ERROR] {loss_name} calc failed: {e}")
                loss_list[loss_name]["loss_value"] = 1e6

        total_loss = LossFactory.get_loss("total").calculate_loss(loss_list=loss_list)

    except Exception as e:
        logger.error(f"[ERROR] Black box exception in sim_vs_sim: {e}", exc_info=True)
        return {"black_box_output": (-abs(total_loss), 0.0)}, loss_list, total_loss

    iteration_end_time = time.time()
    logger.info(f"[INFO] Iteration time: {iteration_end_time - iteration_start_time:.2f}s")
    return {"black_box_output": (-abs(total_loss), 0.0)}, loss_list, total_loss
