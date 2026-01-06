import logging
import os
import time
import pybamm
from tqdm import tqdm

from utils.exp import get_configs, init_experiment, save_to_jsonl
from utils.data import load_and_visualize_real_data, load_battery_data, load_simulated_battery_data, make_cccv
from memory import BatteryAgentMemory

from battery_agent.simulation import BatterySimulator
from battery_agent.analysis import ResultAnalyzer
from battery_agent.schemas import SimulationConfig
from battery_agent.constants import SEARCH_KEYS
from battery_agent.agent import BatteryDesignAgent

from battery_agent.utils.plot import plot_parameter_convergence

logger = logging.getLogger(__name__)

def degradation_pipeline(
    RESULTS_DIR: str,
    time_stamp: str,
    multi_modal: bool = False,
    ori_settings: dict= None,
    yaml_path: str = None,
    test_id: int = None
):
    logger.info(f"[Info] Degradation pipeline starts.")
    
    # 1. Initialization
    params_jsonl_path, capacity_jsonl_path, all_messages_jsonl_path = init_experiment(
        RESULTS_DIR, time_stamp)

    # Initial param set for degradation (SEI related mostly)
    # The original code hardcoded a dict here, we should probably move this to a config or keep it if it's specific.
    # For now, we will respect the original code's initial params for "degradation" context if not provided.
    
    # Loading configs
    from params import initial_params_for_first_cycle
    pybamm_configs = get_configs(config_type="pybamm", config_name="all")
    # NOTE(配置字段用法说明)
    # - 透传到仿真层：SOLVER -> SimulationConfig.solver_config（由 battery_agent/simulation.py 创建 CasadiSolver）
    # - 上层消费/加工：SINGLE_CYCLE/电压上下限等 -> experiment_protocol（make_cccv 的输出会传到仿真层）
    exp_configs = get_configs(config_type="exp", config_name="all")
    llm_configs = get_configs(config_type="llm", config_name="all")
    
    search_rounds = exp_configs['SEARCH_ROUNDS']
    cycle_idxs = exp_configs['INDEX_TO_SEARCH']
    
    # Setup initial search groups
    # Setup initial search groups
    if isinstance(ori_settings, dict):
        param_name = ori_settings['param_name']
        model_name = ori_settings['model_name']
        param_groups_list = [{}]
        ori_data = load_simulated_battery_data(
            ori_settings,
            cycle_len=cycle_idxs[-1] + 1,
            solver_config=pybamm_configs.get("SOLVER"),
        )
    else:
        param_name = pybamm_configs['DEFAULT_PARAMS_SET']
        model_name = pybamm_configs['DFN']
        param_groups_list = [initial_params_for_first_cycle.copy()]
        # Fallback to real data if not sim settings
        ori_data = load_and_visualize_real_data(time_stamp)

    # Inject initial SEI params for degradation task to ensure plotting works for round 1
    # This applies to both 'Simulated Data' (dict) and 'Real Data' (else) modes
    if not param_groups_list[0].get("SEI resistivity [Ohm.m]"):
         param_groups_list[0].update({
            "SEI resistivity [Ohm.m]": 200000.0,
            "SEI kinetic rate constant [m.s-1]": 1e-12, 
            "SEI open-circuit potential [V]": 0.4,
            "SEI reaction exchange current density [A.m-2]": 1.5e-7,
            "SEI solvent diffusivity [m2.s-1]": 2.5e-22
        })

    battery_agent_memory = BatteryAgentMemory(
        memory_path=os.path.join(RESULTS_DIR, "memory.jsonl"))

    # Initialize Modules
    # Initialize Modules
    simulator = BatterySimulator()
    analyzer = ResultAnalyzer(results_dir=RESULTS_DIR)
    agent = BatteryDesignAgent(
        memory=battery_agent_memory, 
        search_keys=SEARCH_KEYS, 
        llm_configs=llm_configs
    )

    # Pre-fetch voltage limits
    try:
        base_param = pybamm.ParameterValues(param_name)
        v_min = base_param["Lower voltage cut-off [V]"]
        v_max = base_param["Upper voltage cut-off [V]"]
    except:
        v_min, v_max = 2.5, 4.2

    start_time = time.time()
    
    # ===== NEW: Parameter State Management =====
    # Maintain best parameter configuration for inheritance
    best_params = {}  # Best parameter configuration found so far
    best_loss = float('inf')  # Best loss value (average across cycles)
    best_round_sub = None  # Identifier of best configuration
    param_history = []  # Track parameter changes
    
    def validate_param_completeness(llm_params: dict, critical_params: list = None) -> dict:
        """
        Validate and complete parameter set.
        If critical parameters are missing, inherit from best_params.
        For degradation, SEI-related parameters are also critical.
        """
        if critical_params is None:
            # Default critical parameters for degradation (SEI + geometry)
            critical_params = [
                'Negative electrode porosity',
                'Positive electrode porosity',
                'Negative electrode thickness [m]',
                'Positive electrode thickness [m]',
                'SEI resistivity [Ohm.m]',
                'SEI kinetic rate constant [m.s-1]'
            ]
        
        completed_params = llm_params.copy()
        missing_params = []
        
        # Check if critical parameters are missing
        for param in critical_params:
            if param not in completed_params and param in best_params:
                completed_params[param] = best_params[param]
                missing_params.append(param)
        
        if missing_params:
            logger.warning(
                f"[Parameter Validation] Missing critical parameters: {missing_params}. "
                f"Inherited from best configuration (Round {best_round_sub})."
            )
        
        return completed_params
    
    def detect_performance_degradation(current_loss: float, threshold: float = 1.2) -> bool:
        """Detect if performance has degraded significantly."""
        if best_loss == float('inf'):
            return False
        if current_loss > best_loss * threshold:
            logger.warning(
                f"[Performance Degradation] Current loss ({current_loss:.4f}) is "
                f"{current_loss/best_loss:.2f}x worse than best ({best_loss:.4f}). "
                f"Threshold: {threshold}"
            )
            return True
        return False
    
    def merge_params_with_best(llm_params: dict) -> dict:
        """
        Merge LLM suggested parameters with best configuration.
        LLM params override best params for specified keys.
        """
        if not best_params:
            return llm_params.copy()
        
        # Start with best params, then update with LLM suggestions
        merged = best_params.copy()
        merged.update(llm_params)
        
        logger.info(
            f"[Parameter Merge] Merged {len(llm_params)} LLM suggestions with "
            f"{len(best_params)} best parameters. Total: {len(merged)} parameters."
        )
        
        return merged
    
    def calculate_average_loss(loss_list: list) -> float:
        """Calculate average V_rmse across all cycles for degradation task."""
        if not loss_list:
            return float('inf')
        
        v_rmse_values = []
        for loss_dict in loss_list:
            if isinstance(loss_dict, dict) and 'V_rmse' in loss_dict:
                v_rmse_values.append(loss_dict['V_rmse'])
        
        if not v_rmse_values:
            return float('inf')
        
        return sum(v_rmse_values) / len(v_rmse_values)

    # 3. Main Loop
    for round_index in tqdm(range(1, search_rounds+1)):
        logger.info(f"[Info] Round {round_index} starts.")
        save_to_jsonl(list(param_groups_list), params_jsonl_path, mode="a")
        
        cycle_description = ''
        round_best_loss = float('inf')
        round_best_params = None
        
        for sub_idx, new_params in enumerate(param_groups_list):
            identifier = f'round_{round_index}_sub_{sub_idx}'
            
            # Param log
            logger.info(f"Sub-experiment {sub_idx} params: {new_params}")
            
            # Prepare Config
            experiment_protocol = []
            if isinstance(ori_settings, dict):
                 experiment_protocol = make_cccv(
                     charge_c_rate=ori_settings['charge_c_rate'], 
                     charge_v_cut=v_max, 
                     discharge_c_rate=ori_settings['discharge_c_rate'], 
                     discharge_v_cut=v_min, 
                     cycle_len=cycle_idxs[-1]+1
                 )

            sim_config = SimulationConfig(
                model_name=model_name,
                param_set_name=param_name,
                params_to_update=new_params,
                experiment_protocol=experiment_protocol,
                solver_config=pybamm_configs.get("SOLVER"),
                test_id=identifier
            )
            
            # Run
            sim_result = simulator.run(sim_config)
            
            # Analyze
            context, detail_info, loss_list = analyzer.analyze(
                sim_result,
                ori_data=ori_data,
                cycle_idxs=cycle_idxs,
                param_set_name=param_name,
                model_name=model_name,
                test_id=identifier,
                return_loss=True
            )
            
            if sim_result.success:
                logger.info(context)
                # Append detailed loss info to description for Agent
                context_string = "\nThe performance metrics are as follows:\n"
                for i, c_idx in enumerate(cycle_idxs):
                    if i < len(loss_list):
                        context_string += f"Cycle {c_idx} metrics: {loss_list[i]}\n"
                context += context_string
                
                # Calculate average loss across cycles
                current_avg_loss = calculate_average_loss(loss_list)
                
                # Track round best
                if current_avg_loss < round_best_loss:
                    round_best_loss = current_avg_loss
                    round_best_params = new_params.copy()
                
                # Update global best
                if current_avg_loss < best_loss:
                    old_best = best_loss
                    best_loss = current_avg_loss
                    best_params = new_params.copy()
                    best_round_sub = identifier
                    logger.info(
                        f"[Best Update] New best configuration: {identifier} "
                        f"(Avg V_rmse: {old_best:.4f} -> {best_loss:.4f})"
                    )
                    
                    # Record parameter history
                    param_history.append({
                        'round': round_index,
                        'sub': sub_idx,
                        'identifier': identifier,
                        'params': new_params.copy(),
                        'avg_v_rmse': current_avg_loss,
                        'loss_list': loss_list
                    })
                
                # Check for performance degradation
                if round_index > 2:  # Only check after initial exploration
                    if detect_performance_degradation(current_avg_loss, threshold=1.5):
                        logger.warning(
                            f"[Warning] Performance degraded in {identifier}. "
                            f"Consider rolling back to best configuration."
                        )
            else:
                logger.error(f"Simulation failed: {sim_result.error_message}")
                context += f"Error: {sim_result.error_message}\n"
                
            cycle_description += context

        # 4. Agent Interaction
        
        # Image path (assumes first sub-experiment)
        image_path = None
        if llm_configs['PROMPT']['WITH_FIGURE']:
             image_path = os.path.join(RESULTS_DIR, "plot", f"round_{round_index}_sub_0.png")

        if round_index == 1:
            proto_desc = f"Charge at {ori_settings['charge_c_rate']}C, Discharge at {ori_settings['discharge_c_rate']}C" if isinstance(ori_settings, dict) else "Standard Protocol"
            protocols = f"The protocols are: [{proto_desc}]"
            
            messages = agent.generate_message(
                    current_params=round_best_params if round_best_params else new_params,
                    cycle_description=cycle_description,
                    round_index=round_index,
                    image_path=image_path,
                    protocols=protocols,
                    multi_modal=multi_modal,
                    cycle_idxs=cycle_idxs,
                    best_params=best_params,
                    best_loss=best_loss,
                    best_round_sub=best_round_sub)
        else:
            messages = agent.generate_message(
                current_params=round_best_params if round_best_params else new_params,
                cycle_description=cycle_description,
                round_index=round_index,
                image_path=image_path,
                multi_modal=multi_modal,
                cycle_idxs=cycle_idxs,
                best_params=best_params,
                best_loss=best_loss,
                best_round_sub=best_round_sub)

        battery_agent_memory.add_messages_memory(messages)
        logger.info(f"[Info] Message generated.")

        # API Call
        logger.info(f"[Info] Calling LLM...")
        llm_response, param_groups_list = agent.propose_parameters(
            mode="first_cycle",
            messages=battery_agent_memory.get_messages_memory(),
            multi_vote_number=exp_configs["MULTI_VOTE_NUMBER"],
            log_path=all_messages_jsonl_path
        )
        
        # Retry loop
        retry = 0
        while (not param_groups_list) and (retry < 3):
             if time.time() - start_time > 10000: return
             time.sleep(3)
             llm_response, param_groups_list = agent.propose_parameters(
                mode="first_cycle",
                messages=battery_agent_memory.get_messages_memory(),
                multi_vote_number=exp_configs["MULTI_VOTE_NUMBER"],
                log_path=all_messages_jsonl_path
            )
             retry += 1
             
        battery_agent_memory.add_messages_memory([{
            "role": "assistant",
            "content": llm_response
        }])
        logger.info(f"[Info] Params updated.")
        
        # ===== NEW: Parameter Validation and Inheritance =====
        if param_groups_list and round_index > 1:  # Skip validation for Round 1 (exploration)
            validated_groups = []
            for llm_params in param_groups_list:
                # Validate and complete parameters
                validated_params = validate_param_completeness(llm_params)
                
                # Merge with best params (LLM params override best params)
                merged_params = merge_params_with_best(validated_params)
                
                validated_groups.append(merged_params)
            
            if validated_groups:
                param_groups_list = validated_groups
                logger.info(
                    f"[Parameter Validation] Validated and merged {len(param_groups_list)} "
                    f"parameter groups with best configuration."
                )

        # --- Plot Parameter Convergence ---
        if yaml_path and test_id is not None:
             try:
                 plot_parameter_convergence(RESULTS_DIR, yaml_path, test_id, SEARCH_KEYS, suffix="degradation")
             except Exception as e:
                 logger.warning(f"Failed to plot parameter convergence: {e}")
        
        # --- NEW: Save Parameter History ---
        if param_history:
            param_history_path = os.path.join(RESULTS_DIR, "param_history.jsonl")
            try:
                save_to_jsonl(param_history, param_history_path, mode="w")
                logger.info(f"[Parameter History] Saved {len(param_history)} parameter configurations to {param_history_path}")
            except Exception as e:
                logger.warning(f"Failed to save parameter history: {e}")
        
        # --- NEW: Final Summary ---
        if best_round_sub:
            logger.info(
                f"[Final Summary] Best configuration: {best_round_sub} "
                f"with Avg V_rmse: {best_loss:.4f}"
            )
            logger.info(f"[Final Summary] Best parameters: {best_params}")
