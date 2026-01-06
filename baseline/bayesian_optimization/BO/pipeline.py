import logging
import argparse
import time
import json
import yaml
import csv
from tqdm import tqdm
import os
import matplotlib
matplotlib.use("Agg")  # 使用非交互式后端以在后台运行
import matplotlib.pyplot as plt

from ax.service.ax_client import AxClient, ObjectiveProperties

from utils.base import init_experiment
from utils.bo import BOConfigManager, pbounds_to_ax_parameters
from black_box import black_box_function
from battery_agent.simulation import BatterySimulator
from battery_agent.schemas import SimulationConfig
from battery_agent.utils.data import construct_sim_data

# 获取当前脚本的绝对路径
current_file_path = os.path.abspath(__file__)
# 获取 BO 目录的路径
bo_dir = os.path.dirname(current_file_path)
# 获取项目根目录 (从 baseline/bayesian_optimization/BO 向上三级)
project_root = os.path.dirname(os.path.dirname(os.path.dirname(bo_dir)))
# 获取 configs 目录的路径
configs_dir = os.path.join(os.path.dirname(bo_dir), "configs")
# 设置结果保存的根目录
results_base_dir = os.path.join(project_root, "results")

time_stamp, RESULTS_DIR = init_experiment(
    results_dir=os.path.join(results_base_dir, "{time_stamp}"),
    code_dir=bo_dir,
    config_src_dir=configs_dir,
    SEED=1234
)


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config_dir", type=str, default="./configs")
    return parser.parse_args()


def main():
    logger = logging.getLogger(__name__)

    print("[INFO] Starting Bayesian Optimization pipeline...")
    print(f"[INFO] Time stamp: {time_stamp}")
    print(f"[INFO] Results directory: {RESULTS_DIR}")

    args = parse_args()
    logger.info(f"Args: {json.dumps(vars(args), indent=4)}")

    config_dir = os.path.join(RESULTS_DIR, args.config_dir)
    configs = BOConfigManager(config_dir=config_dir)
    logger.info(f"Configs: {json.dumps(configs.get_all_configs(), indent=4)}")

    start_time = time.time()

    # 根据实验类型运行不同的贝叶斯优化流程
    experiment_type = configs.get("exp.EXPERIMENT_TYPE", "real_vs_sim")
    logger.info(f"[INFO] Experiment type: {experiment_type}")

    if experiment_type == "sim_vs_sim":
        run_bo_sim_vs_sim(configs)
    else:
        # 默认运行真实数据 vs 仿真数据的实验
        run_bo_real_vs_sim(configs)

    end_time = time.time()

    print("[INFO] Ending Bayesian Optimization pipeline...")
    print(f"[INFO] Time taken: {end_time - start_time} seconds")
    logger.info(f"[INFO] Time taken: {end_time - start_time} seconds")


def run_bo_real_vs_sim(configs: BOConfigManager):
    """运行真实数据 vs 仿真数据的贝叶斯优化"""
    logger = logging.getLogger(__name__)

    # 加载固定参数
    fixed_parameters = configs.get("BO.fixed_parameters")
    logger.info(f"[INFO] Fixed parameters: {json.dumps(fixed_parameters, indent=4)}")

    # 加载缩放因子
    scale_factor = configs.get("BO.scale_factor")
    pbounds_range = configs.get_pbounds_range()
    ax_parameters, name_mapping = pbounds_to_ax_parameters(
        pbounds_range, scale_factor=scale_factor)
    logger.info(f"[INFO] AX Parameter bounds: {json.dumps(ax_parameters, indent=4)}")
    logger.info(f"[INFO] AX Name mapping: {json.dumps(name_mapping, indent=4)}")

    try:
        ax_client = AxClient(random_seed = configs.get("exp.RANDOM_SEED"))
        ax_client.create_experiment(
            name="Real Data vs Simulation Bayesian Optimization Experiment",
            parameters=ax_parameters,
            objectives={
                "black_box_output": ObjectiveProperties(minimize=False)
            },
        )

        for exp_idx in tqdm(range(1, configs.get("BO.BO_search_trials") + 1)):
            logger.info(f"[INFO] Trial {exp_idx} started.")

            # 信息:
            # exp_idx 用于记录循环中的实验索引
            # trial_index 用于记录 ax_client 中的试验索引
            parameterization, trial_index = ax_client.get_next_trial()
            parameterization_truth = {
                k: (v / scale_factor)
                for k, v in parameterization.items()
            }
            logger.info(
                f"[INFO] Parameterization Truth [Trial {exp_idx}]: {json.dumps(parameterization_truth, indent=4)}"
            )

            # 这里的本地评估可以替换为部署到外部系统。
            # 调用黑盒函数，计算目标值
            objective_value, loss_list, total_loss = black_box_function(
                exp_idx, configs, time_stamp, parameterization, name_mapping,
                scale_factor)
            ax_client.complete_trial(trial_index=trial_index,
                                     raw_data=objective_value)

            logger.info(f"[INFO] Loss list [Trial {exp_idx}]: {json.dumps(loss_list, indent=4)}")
            logger.info(
                f"[INFO] Objective value [Trial {exp_idx}]: {objective_value}")

            with open(f'{RESULTS_DIR}/bo_records.jsonl', 'a') as f:
                f.write(
                    json.dumps({
                        "exp_idx": exp_idx,
                        "parameters": parameterization_truth,
                        "loss_list": loss_list,
                        "total_loss": total_loss,
                        "objective_value": objective_value,
                        "experiment_type": "real_vs_sim"
                    }) + '\n')

            logger.info(f"[INFO] Trial {exp_idx} completed.")

        # 保存结果
        best_parameters, values = ax_client.get_best_parameters()

        # 还原原始名称
        restored_parameters = {
            name_mapping[k]: (v / scale_factor)
            for k, v in best_parameters.items()
        }
        logger.info(f"[INFO] Best parameters: {json.dumps(restored_parameters, indent=4)}")
        print(f"[INFO] Best parameters: {json.dumps(restored_parameters, indent=4)}")
        logger.info(f"[INFO] Best Objective value: {values}")
        print(f"[INFO] Best Objective value: {values}")

        ax_client.save_to_json_file(f"{RESULTS_DIR}/ax_client_saved.json")

        # 保存结果
        # 保存最佳参数到单独文件
        with open(f'{RESULTS_DIR}/best_parameters_real_vs_sim.json', 'w') as f:
            json.dump(
                {
                    "best_parameters": restored_parameters,
                    "best_objective_value": values,
                    "experiment_type": "real_vs_sim",
                    "timestamp": time_stamp
                },
                f,
                indent=4)

        logger.info("[INFO] Optimization results saved.")

    except Exception as e:
        logger.error(f"[ERROR] An error occurred during execution: {e}",
                     exc_info=True)


def run_bo_sim_vs_sim(configs: BOConfigManager):
    """运行仿真数据 vs 仿真数据的贝叶斯优化"""
    logger = logging.getLogger(__name__)

    exp_setting_path = os.path.join(os.path.dirname(RESULTS_DIR),
                                    'exp_setting.csv')
    file_exists = os.path.isfile(exp_setting_path)
    with open(exp_setting_path, mode='a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        # 只在文件第一次创建时写表头
        if not file_exists:
            print(f"[INFO] Writing exp setting to {exp_setting_path}")
            writer.writerow(['exp_index', 'time_stamp'])
        writer.writerow(
            [configs.get("exp.SIM_VS_SIM.baseline_sim_id"), time_stamp])

    # 检查实验类型
    experiment_type = configs.get("exp.EXPERIMENT_TYPE")
    if experiment_type != "sim_vs_sim":
        logger.warning(
            f"[WARNING] Expected experiment_type 'sim_vs_sim', got '{experiment_type}'"
        )

    # 加载缩放因子
    scale_factor = configs.get("BO.scale_factor")
    pbounds_range = configs.get_pbounds_range()

    # --- 动态添加Baseline真值中包含但未在BO.yaml定义的参数 (如 SEI) ---
    baseline_sim_config_path = configs.get("exp.SIM_VS_SIM.baseline_sim_config")
    baseline_sim_id = configs.get("exp.SIM_VS_SIM.baseline_sim_id")
    
    if baseline_sim_config_path and os.path.exists(baseline_sim_config_path):
        try:
            with open(baseline_sim_config_path, 'r', encoding='utf-8') as f:
                baseline_configs = yaml.safe_load(f)
                
            if baseline_sim_id in baseline_configs:
                target_params = baseline_configs[baseline_sim_id].get('parameter_change', {})
                for param_name, target_val in target_params.items():
                    if param_name not in pbounds_range:
                        # 简单的启发式范围设定
                        if "SEI" in param_name or "resistivity" in param_name:
                             # SEI 电阻率通常跨度较大
                             lower = target_val / 10.0
                             upper = target_val * 5.0
                             if "SEI resistivity" in param_name:
                                 lower = min(lower, 150000.0)
                        else:
                             lower = target_val * 0.5
                             upper = target_val * 1.5
                        
                        pbounds_range[param_name] = (lower, upper)
                        logger.info(f"[INFO] Dynamically added {param_name} to search space: [{lower:.2e}, {upper:.2e}]")
        except Exception as e:
            logger.warning(f"[WARNING] Failed to dynamically load parameters: {e}")
    # -----------------------------------------------------------

    ax_parameters, name_mapping = pbounds_to_ax_parameters(
        pbounds_range, scale_factor=scale_factor)
    logger.info(f"[INFO] AX Parameter bounds: {json.dumps(ax_parameters, indent=4)}")
    logger.info(f"[INFO] AX Name mapping: {json.dumps(name_mapping, indent=4)}")

    baseline_sim_data = get_sim_baseline_data(configs=configs)
    if baseline_sim_data is None:
        logger.error(f"[ERROR] Failed to get baseline simulation data")
        return

    try:
        start_time = time.time()

        ax_client = AxClient()
        ax_client.create_experiment(
            name="Simulation vs Simulation Bayesian Optimization Experiment",
            parameters=ax_parameters,
            objectives={
                "black_box_output": ObjectiveProperties(minimize=False)
            },
        )

        best_trial_index = -1
        best_total_loss = 1e10
        best_loss_list = {}
        for exp_idx in tqdm(range(1, configs.get("BO.BO_search_trials") + 1)):
            logger.info(f"[INFO] Trial {exp_idx} started.")

            # 信息:
            # exp_idx 用于记录循环中的实验索引
            # trial_index 用于记录 ax_client 中的试验索引
            parameterization, trial_index = ax_client.get_next_trial()
            parameterization_truth = {
                k: (v / scale_factor)
                for k, v in parameterization.items()
            }
            logger.info(
                f"[INFO] Parameterization Truth [Trial {exp_idx}]: {json.dumps(parameterization_truth, indent=4)}"
            )

            # 调用仿真数据 vs 仿真数据的黑盒函数
            objective_value, loss_list, total_loss = black_box_function(
                exp_idx, configs, time_stamp, parameterization, name_mapping,
                scale_factor, baseline_sim_data)
            ax_client.complete_trial(trial_index=trial_index,
                                     raw_data=objective_value)

            if total_loss < best_total_loss:
                best_trial_index = exp_idx
                best_total_loss = total_loss
                best_loss_list = loss_list

            logger.info(f"[INFO] Loss list [Trial {exp_idx}]: {json.dumps(loss_list, indent=4)}")
            logger.info(
                f"[INFO] Objective value [Trial {exp_idx}]: {objective_value}")

            # 保存实验记录
            with open(f'{RESULTS_DIR}/bo_sim_vs_sim_records.jsonl', 'a') as f:
                f.write(
                    json.dumps({
                        "exp_idx": exp_idx,
                        "total_time": time.time() - start_time,
                        "parameters": parameterization_truth,
                        "loss_list": loss_list,
                        "total_loss": total_loss,
                        "objective_value": objective_value,
                        "experiment_type": "sim_vs_sim"
                    }) + '\n')

            logger.info(f"[INFO] Trial {exp_idx} completed.")

            # --- 新增：动态绘制参数辨识收敛图 ---
            try:
                plot_parameter_convergence(RESULTS_DIR, configs, name_mapping, scale_factor)
            except Exception as plot_e:
                logger.warning(f"[WARNING] Failed to plot convergence: {plot_e}")

        # 保存结果
        best_parameters, values = ax_client.get_best_parameters()

        # 还原原始名称
        restored_parameters = {
            name_mapping[k]: (v / scale_factor)
            for k, v in best_parameters.items()
        }
        logger.info(f"[INFO] Best parameters: {json.dumps(restored_parameters, indent=4)}")
        print(f"[INFO] Best parameters: {json.dumps(restored_parameters, indent=4)}")
        logger.info(f"[INFO] Best Objective value: {values}")
        print(f"[INFO] Best Objective value: {values}")

        # 保存AX客户端状态
        ax_client.save_to_json_file(
            f"{RESULTS_DIR}/ax_client_sim_vs_sim_saved.json")

        logger.info(f"[INFO] Best Objective value: {values}")
        print(f"[INFO] Best Objective value: {values}")

        # 保存AX客户端状态
        ax_client.save_to_json_file(
            f"{RESULTS_DIR}/ax_client_sim_vs_sim_saved.json")

        # 保存最佳参数到单独文件
        with open(f'{RESULTS_DIR}/best_parameters_sim_vs_sim.json', 'w') as f:
            json.dump(
                {
                    "timestamp": time_stamp,
                    "experiment_type": "sim_vs_sim",
                    "best_parameters": restored_parameters,
                    "best_objective_value": values,
                    "best_trial_index": best_trial_index,
                    "best_total_loss": best_total_loss,
                    "best_loss_list": best_loss_list
                },
                f,
                indent=4)

        logger.info("[INFO] Optimization results saved.")
        
        # --- Value Add: Plot Best Result vs Baseline ---
        try:
            plot_best_result_comparison(configs, restored_parameters, baseline_sim_data)
        except Exception as e:
            logger.error(f"[ERROR] Failed to plot best result comparison: {e}")
            print(f"[ERROR] Failed to plot best result comparison: {e}")

    except Exception as e:
        logger.error(f"[ERROR] An error occurred during execution: {e}",
                     exc_info=True)


def plot_best_result_comparison(configs, best_parameters, baseline_sim_data):
    """
    Rerun simulation with best parameters and plot comparison with baseline
    """
    from battery_agent.utils.plot import plot_multiple_curves
    import numpy as np
    
    logger = logging.getLogger(__name__)
    logger.info("[INFO] Re-running simulation with best parameters for plotting...")
    
    fixed_parameters = configs.get("BO.fixed_parameters", {})
    params_to_update = best_parameters.copy()
    if fixed_parameters:
        params_to_update.update(fixed_parameters)

    simulator = BatterySimulator()
    pybamm_configs = configs.get("pybamm")
    # NOTE(配置字段用法说明)
    # - “透传到仿真层(BatterySimulator)”：MODEL_NAME / DEFAULT_PARAMS_SET / MODEL_OPTIONS / SOLVER
    #   这些字段会原样塞进 SimulationConfig，最终由 battery_agent/simulation.py 使用。
    # - “上层消费/加工(pipeline 内处理)”：SINGLE_CYCLE + exp.EXP_CYCLES -> experiment_protocol
    #   这里会把 SINGLE_CYCLE 组装成 pybamm.Experiment 的 protocol 列表后再传下去。
    
    cycles = configs.get("exp.EXP_CYCLES", 1)
    single_cycle = pybamm_configs.get("SINGLE_CYCLE")
    experiment_protocol = None
    if single_cycle:
         cycle_tuple = tuple(single_cycle)
         experiment_protocol = [cycle_tuple] * cycles
         
    sim_config = SimulationConfig(
        model_name=pybamm_configs.get("MODEL_NAME", "SPMe"),
        param_set_name=pybamm_configs.get("DEFAULT_PARAMS_SET", "Chen2020"),
        params_to_update=params_to_update,
        model_options=pybamm_configs.get("MODEL_OPTIONS"),
        solver_config=pybamm_configs.get("SOLVER"),
        test_id=f"best_result_plot",
        experiment_protocol=experiment_protocol
    )
    
    result = simulator.run(sim_config)
    
    if result.success:
        # Prepare data for plot_multiple_curves
        # baseline_sim_data keys are "cycle_1", etc.
        # plot_multiple_curves expects int keys for ori_data extraction
        ori_data_int_keys = {}
        for k, v in baseline_sim_data.items():
            if k.startswith("cycle_"):
                try:
                    idx = int(k.split("_")[1])
                    ori_data_int_keys[idx] = v
                except:
                    pass
                    
        # Determine cycle_idxs to plot
        cycle_idxs_to_plot = [1]
        if cycles > 1:
            cycle_idxs_to_plot = [1, cycles]
            if cycles > 2:
                cycle_idxs_to_plot = [1, cycles//2, cycles]
            cycle_idxs_to_plot = sorted(list(set(cycle_idxs_to_plot)))
        
        save_dir = os.path.join(RESULTS_DIR, "plot")
        
        plot_multiple_curves(
            sim=result, 
            ori_data=ori_data_int_keys,
            cycle_idxs=cycle_idxs_to_plot,
            is_plot=False,
            is_save=True,
            save_dir=save_dir,
            model="BestParams",
            param="Comparison",
            id="best_param_comparison_sim_vs_sim",
            add_request=False
        )
        logger.info(f"[INFO] Best result comparison plot saved to {save_dir}")
        print(f"[INFO] Best result comparison plot saved to {save_dir}")
    else:
        logger.error(f"[ERROR] Failed to re-run simulation with best parameters: {result.error_message}")


def get_sim_baseline_data(configs: BOConfigManager):
    logger = logging.getLogger(__name__)
    print(f"[INFO] Getting baseline simulation data...")

    # 获取固定参数
    fixed_parameters = configs.get("BO.fixed_parameters", {})

    # 加载基准仿真配置
    baseline_sim_config_path = configs.get(
        "exp.SIM_VS_SIM.baseline_sim_config")
    baseline_sim_id = configs.get("exp.SIM_VS_SIM.baseline_sim_id", 1)

    if not os.path.exists(baseline_sim_config_path):
        logger.error(
            f"[ERROR] Baseline simulation config not found: {baseline_sim_config_path}"
        )
        return None

    with open(baseline_sim_config_path, 'r', encoding='utf-8') as f:
        baseline_configs = yaml.safe_load(f)

    if baseline_sim_id not in baseline_configs:
        logger.error(
            f"[ERROR] Baseline simulation ID {baseline_sim_id} not found in config"
        )
        return None

    baseline_config = baseline_configs[baseline_sim_id]
    logger.info(f"[INFO] Baseline config: {json.dumps(baseline_config, indent=4)}")

    # 获取基准仿真数据
    baseline_sim_data = {}
    try:
        logger.info(f"[INFO] Building baseline simulation...")
        logger.info(f"[INFO] Building baseline simulation...")
        
        simulator = BatterySimulator()
        pybamm_configs = configs.get("pybamm")
        # NOTE(配置字段用法说明)
        # - 透传到仿真层：MODEL_NAME / DEFAULT_PARAMS_SET / MODEL_OPTIONS / SOLVER -> SimulationConfig
        # - 上层消费/加工：SINGLE_CYCLE + exp.EXP_CYCLES -> experiment_protocol
        cycles = configs.get("exp.EXP_CYCLES", 1)
        single_cycle = pybamm_configs.get("SINGLE_CYCLE")
        experiment_protocol = None
        if single_cycle:
             cycle_tuple = tuple(single_cycle)
             experiment_protocol = [cycle_tuple] * cycles

        # Baseline Simulation
        params_to_update = {}
        if fixed_parameters:
             params_to_update.update(fixed_parameters)
        params_to_update.update(baseline_config.get("parameter_change", {}))

        sim_config = SimulationConfig(
            model_name=pybamm_configs.get("MODEL_NAME", "SPMe"),
            param_set_name=pybamm_configs.get("DEFAULT_PARAMS_SET", "Chen2020"),
            params_to_update=params_to_update,
            model_options=pybamm_configs.get("MODEL_OPTIONS"),
            solver_config=pybamm_configs.get("SOLVER"),
            test_id=f"baseline_sim_{baseline_sim_id}",
            experiment_protocol=experiment_protocol
        )
        
        logger.info(
            f"[INFO] Baseline simulation changed parameters: {json.dumps(baseline_config.get('parameter_change', {}), indent=4)}"
        )
        logger.info(f"[INFO] Solving baseline simulation...")
        result = simulator.run(sim_config)
        baseline_sim_sol = result.solution

        # Raw Simulation (no parameter change)
        params_to_update_raw = {}
        if fixed_parameters:
             params_to_update_raw.update(fixed_parameters)
        
        sim_config_raw = SimulationConfig(
            model_name=pybamm_configs.get("MODEL_NAME", "SPMe"),
            param_set_name=pybamm_configs.get("DEFAULT_PARAMS_SET", "Chen2020"),
            params_to_update=params_to_update_raw,
            model_options=pybamm_configs.get("MODEL_OPTIONS"),
            solver_config=pybamm_configs.get("SOLVER"),
            test_id=f"baseline_sim_raw_{baseline_sim_id}",
            experiment_protocol=experiment_protocol
        )
        
        result_raw = simulator.run(sim_config_raw)
        baseline_sim_raw_sol = result_raw.solution
        logger.info(f"[INFO] Constructing baseline simulation data...")
        logger.info(f"[INFO] Baseline simulation data")
        baseline_sim_data = construct_sim_data(baseline_sim_sol)
        logger.info(f"[INFO] Baseline simulation raw data")
        baseline_sim_raw_data = construct_sim_data(baseline_sim_raw_sol)
        logger.info(f"[INFO] Baseline simulation data constructed.")
        print(f"[INFO] Baseline simulation data constructed.")
        
        logger.info(f"[INFO] Baseline simulation data loss calculation.")
        from loss.factory import LossFactory
        loss_list = {}
        for loss_name in configs.get("BO.loss_setting.loss_type", {}).keys():
            loss_list[loss_name] = {}
            loss_calculator = LossFactory.get_loss(loss_name)
            try:
                kwargs = {
                    'calculate_type':
                    configs.get(
                        f"BO.loss_setting.loss_type.{loss_name}.calculate_type"
                    ),
                    'calculate_cycles':
                    configs.get(
                        f"BO.loss_setting.loss_type.{loss_name}.calculate_cycles"
                    ),
                    'experiment_type':
                    "sim_vs_sim"
                }

                # 注意：这里将基准仿真数据作为"真实数据"，当前仿真数据作为"仿真数据"
                loss_value = loss_calculator.calculate_loss(
                    baseline_sim_data, baseline_sim_raw_data, **kwargs)
                loss_list[loss_name]["loss_value"] = loss_value
                logger.info(f"[INFO] Loss of {loss_name}: {loss_value}")

            except Exception as e:
                logger.error(f"[ERROR] Error in {loss_name} calculation: {e}")
                loss_list[loss_name]["loss_value"] = -1e6

        print("#" * 88)
        print(f"[DEBUG] baseline and raw simulation data loss_list: {json.dumps(loss_list, indent=4)}")
        print("#" * 88)

        total_loss = LossFactory.get_loss("total").calculate_loss(
            loss_list=loss_list)
        print(f"[DEBUG] total_loss: {total_loss}")
        print(f"[INFO] Baseline simulation data loss calculation.")
        
        return baseline_sim_data
    except Exception as e:
        logger.error(f"[ERROR] Error in baseline PyBaMM simulation: {e}")
        print(f"[ERROR] Error in baseline PyBaMM simulation: {e}")
        return None


def plot_parameter_convergence(results_dir, configs, name_mapping, scale_factor):
    """从 jsonl 记录中读取历史数据并绘制参数收敛轨迹（分为几何参数和 SEI 参数两组分开绘制）"""
    import math
    import numpy as np

    logger = logging.getLogger(__name__)
    
    records_path = os.path.join(results_dir, 'bo_sim_vs_sim_records.jsonl')
    if not os.path.exists(records_path):
        return

    # 1. 加载历史数据
    history = []
    with open(records_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                history.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    
    if not history:
        return

    trials = [h.get("exp_idx", i + 1) for i, h in enumerate(history)]
    
    # 获取要绘制的参数列表 (name_mapping 的 values 是原始名称)
    params_to_plot = list(name_mapping.values())
    reverse_name_mapping = {v: k for k, v in name_mapping.items()}
    
    # 2. 获取真值 (Ground Truth)
    baseline_config_path = configs.get("exp.SIM_VS_SIM.baseline_sim_config")
    baseline_id = configs.get("exp.SIM_VS_SIM.baseline_sim_id")
    truth_params = {}
    try:
        if baseline_config_path and os.path.exists(baseline_config_path):
            with open(baseline_config_path, 'r', encoding='utf-8') as f:
                all_truths = yaml.safe_load(f) or {}

            # baseline_id 可能是 int 或 str，尽量匹配
            if baseline_id in all_truths:
                truth_params = (all_truths.get(baseline_id) or {}).get('parameter_change', {}) or {}
            elif str(baseline_id) in all_truths:
                truth_params = (all_truths.get(str(baseline_id)) or {}).get('parameter_change', {}) or {}
            else:
                for k in all_truths:
                    if str(k) == str(baseline_id):
                        truth_params = (all_truths.get(k) or {}).get('parameter_change', {}) or {}
                        break
    except Exception as e:
        logger.warning(f"Failed to load ground truth for plotting: {e}")

    # 分组
    sei_keys = [k for k in params_to_plot if "SEI" in k]
    geom_keys = [k for k in params_to_plot if "SEI" not in k]

    def _plot_group(keys, group_name, title_desc):
        if not keys:
            return

        n_params = len(keys)
        n_cols = 3
        n_rows = math.ceil(n_params / n_cols)
        
        fig, axes = plt.subplots(n_rows, n_cols, figsize=(6 * n_cols, 4 * n_rows))
        
        # 处理只有一行或一列的特殊情况
        if n_params == 1:
            axes = [axes]
        elif isinstance(axes, np.ndarray):
            axes = axes.flatten()

        fig.suptitle(f"BO {title_desc} Converg. (ID: {baseline_id})", fontsize=18)

        for i, param_name in enumerate(keys):
            if i >= len(axes): break
            ax = axes[i]
            
            # 提取该参数的尝试轨迹
            short_name = reverse_name_mapping.get(param_name)
            if not short_name:
                ax.set_title(param_name.split('[')[0].strip(), fontsize=11)
                ax.text(0.5, 0.5, "No mapping", ha="center", va="center", transform=ax.transAxes)
                ax.axis("off")
                continue

            plot_y = [h.get("parameters", {}).get(short_name) for h in history]
            valid_x = [t for t, y in zip(trials, plot_y) if y is not None]
            valid_y = [y for y in plot_y if y is not None]
            
            if valid_y:
                ax.plot(valid_x, valid_y, marker='o', label='Trial', color='#2196F3')
            
            # 绘制真值水平线 (如果有的话)
            if param_name in truth_params:
                truth_val = truth_params[param_name]
                ax.axhline(y=truth_val, color='#F44336', linestyle='--', label='Truth')
                # 动态调整 y 轴范围以包含真值和尝试值
                all_vals = valid_y + [truth_val]
                if all_vals:
                    margin = (max(all_vals) - min(all_vals)) * 0.1
                    if margin == 0:
                        margin = 0.1
                    ax.set_ylim(min(all_vals) - margin, max(all_vals) + margin)

            ax.set_title(param_name.split('[')[0].strip(), fontsize=11)
            ax.set_xlabel("Trial")
            ax.grid(True, alpha=0.3)
            if i == 0: ax.legend()
        
        # 隐藏多余的子图
        for j in range(i + 1, len(axes)):
            axes[j].axis('off')

        plt.tight_layout(rect=[0, 0.03, 1, 0.95])
        
        filename = f'bo_trace_{group_name}.png'
        plot_dir = os.path.join(results_dir, "plot")
        os.makedirs(plot_dir, exist_ok=True)
        save_path = os.path.join(plot_dir, filename)
        fig.savefig(save_path)
        plt.close(fig)
        logger.info(f"BO {group_name} convergence plot saved to {save_path}")

    # 分别绘制
    _plot_group(geom_keys, "geometry", "Geometry")
    _plot_group(sei_keys, "sei", "SEI")


if __name__ == "__main__":
    main()

