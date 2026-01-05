import time
import json
import logging
import yaml
import os

from loss.factory import LossFactory
from utils.data import load_and_visualize_real_data, construct_sim_data
from pybamm_runner import build_simulation, solve_simulation

logger = logging.getLogger(__name__)


def black_box_function(exp_idx,
                       configs,
                       time_stamp,
                       parameterization,
                       name_mapping,
                       scale_factor,
                       baseline_sim_data=None):
    """
    统一的黑盒函数，根据实验类型选择不同的处理逻辑
    
    Args:
        exp_idx: 实验索引
        configs: 配置管理器
        time_stamp: 时间戳
        parameterization: 参数化配置
        name_mapping: 名称映射
        scale_factor: 缩放因子
    
    Returns:
        objective_value: 目标值
        loss_list: 损失列表
        total_loss: 总损失
    """
    # 获取实验类型
    experiment_type = configs.get("exp.EXPERIMENT_TYPE", "real_vs_sim")

    if experiment_type == "sim_vs_sim":
        return black_box_function_sim_vs_sim(exp_idx, configs, time_stamp,
                                             parameterization, name_mapping,
                                             scale_factor, baseline_sim_data)
    else:
        # 默认运行真实数据 vs 仿真数据的实验
        return black_box_function_real_vs_sim(exp_idx, configs, time_stamp,
                                              parameterization, name_mapping,
                                              scale_factor)


def black_box_function_real_vs_sim(exp_idx, configs, time_stamp,
                                   parameterization, name_mapping,
                                   scale_factor):
    """真实数据 vs 仿真数据的黑盒函数"""
    iteration_start_time = time.time()
    total_loss = -1e6  # 默认值

    # 获取固定参数
    fixed_parameters = configs.get("BO.fixed_parameters", {})

    # 还原原始参数名称
    parameterization_backup = parameterization.copy()
    parameterization = {
        name_mapping[k]: (v / scale_factor)
        for k, v in parameterization.items()
    }
    # 检查是否有参数为零
    for param, value in parameterization.items():
        if value == 0:
            logger.info(f"[WARNING] parameter {param} is zero!")

    loss_list = {}
    for loss_name in configs.get("BO.loss_setting.loss_type").keys():
        loss_list[loss_name] = {}
        loss_list[loss_name]["loss_name"] = loss_name
        loss_list[loss_name]["loss_value"] = total_loss

    try:
        real_data_path = configs.get("exp.REAL_VS_SIM.real_world_data_path")
        real_data = load_and_visualize_real_data(time_stamp=time_stamp,
                                                 data_path=real_data_path)
        sim_data = {}

        # run pybamm simulation
        try:
            logger.info(f"[INFO] Building simulation...")
            sim, param = build_simulation(configs, parameterization,
                                          fixed_parameters)
            logger.info(f"[INFO] Solving simulation...")
            sim_sol, solve_time = solve_simulation(sim)
            logger.info(f"[INFO] Constructing simulation data...")
            sim_data = construct_sim_data(sim_sol)
            logger.info(f"[INFO] Construct simulation data done.")

            # TODO: plot curves
            from utils.plot import plot_multiple_curves
            context, detail_info = plot_multiple_curves(
                sim=sim,
                ori_data=real_data['cycle_data'],
                cycle_idxs=[1],
                is_plot=False,
                is_save=True,
                save_dir=f'./results/{time_stamp}/plot',
                model=configs.get("pybamm.MODEL_NAME", ""),
                param=configs.get("pybamm.DEFAULT_PARAMS_SET", ""),
                id=f'sim_exp_{exp_idx}')
        except Exception as e:
            logger.info(f"[Error] in PyBaMM simulation: {e}")
            # Penalize this trial but keep return shape consistent in finally
            total_loss = 1e6
            loss_list = {
                k: {
                    "loss_name": k,
                    "loss_value": -1e6
                }
                for k in configs.get("BO.loss_setting.loss_type").keys()
            }

        # LOSS ALL
        for loss_name, value in loss_list.items():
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
                    "real_vs_sim"
                }
                loss_value = loss_calculator.calculate_loss(
                    real_data, sim_data, **kwargs)
                loss_list[loss_name]["loss_value"] = loss_value
                logger.info(f"[INFO] Loss of {loss_name}: {loss_value}")

            except Exception as e:
                logger.info(f"[ERROR] Error in {loss_name} calculation: {e}")
                loss_list[loss_name]["loss_value"] = -1e6

        print("#" * 88)
        print(f"[DEBUG] loss_list: {loss_list}")
        print("#" * 88)
        total_loss = LossFactory.get_loss("total").calculate_loss(
            loss_list=loss_list)
        print(f"[DEBUG] total_loss: {total_loss}")

    except Exception as e:
        logger.info(f"[ERROR] Error in black_box_function: {e}")

    finally:
        # 记录迭代结束时间和耗时
        iteration_end_time = time.time()
        elapsed_time = iteration_end_time - iteration_start_time
        logger.info(f"[INFO] Total loss calculated: {total_loss}")
        logger.info(f"[INFO] loss_list: {loss_list}")
        logger.info(
            f"[INFO] Iteration completed. Time of this iteration: {elapsed_time:.2f} seconds."
        )
        return {
            "black_box_output": (-abs(total_loss), 0.0)
        }, loss_list, total_loss


def black_box_function_sim_vs_sim(exp_idx, configs, time_stamp,
                                  parameterization, name_mapping, scale_factor,
                                  baseline_sim_data):
    """
    仿真数据 vs 仿真数据的黑盒函数
    
    Args:
        exp_idx: 实验索引
        configs: 配置管理器
        time_stamp: 时间戳
        parameterization: 参数化配置
        name_mapping: 名称映射
        scale_factor: 缩放因子
    
    Returns:
        objective_value: 目标值
        loss_list: 损失列表
        total_loss: 总损失
    """
    iteration_start_time = time.time()
    total_loss = -1e6  # 默认值

    # 获取固定参数
    fixed_parameters = configs.get("BO.fixed_parameters", {})

    # 还原原始参数名称
    parameterization_backup = parameterization.copy()
    parameterization = {
        name_mapping[k]: (v / scale_factor)
        for k, v in parameterization.items()
    }

    # 检查是否有参数为零
    for param, value in parameterization.items():
        if value == 0:
            logger.info(f"[WARNING] parameter {param} is zero!")

    loss_list = {}
    for loss_name in configs.get("BO.loss_setting.loss_type").keys():
        loss_list[loss_name] = {}
        loss_list[loss_name]["loss_name"] = loss_name
        loss_list[loss_name]["loss_value"] = total_loss

    try:
        if baseline_sim_data is None:
            logger.error(f"[ERROR] Baseline simulation data is None")
            return total_loss

        # 获取当前参数集的仿真数据
        current_sim_data = {}
        try:
            logger.info(f"[INFO] Building current simulation...")
            current_sim, current_param = build_simulation(
                configs, parameterization, fixed_parameters)
            logger.info(f"[INFO] Solving current simulation...")
            current_sim_sol, current_solve_time = solve_simulation(current_sim)
            logger.info(f"[INFO] Constructing current simulation data...")
            current_sim_data = construct_sim_data(current_sim_sol)
            logger.info(f"[INFO] Current simulation data constructed.")
        except Exception as e:
            logger.error(f"[ERROR] Error in current PyBaMM simulation: {e}")
            # Penalize this trial but keep return shape consistent in finally
            total_loss = 1e6
            loss_list = {
                k: {
                    "loss_name": k,
                    "loss_value": -1e6
                }
                for k in configs.get("BO.loss_setting.loss_type").keys()
            }

        # 计算损失：当前仿真数据 vs 基准仿真数据
        for loss_name, value in loss_list.items():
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
                    baseline_sim_data, current_sim_data, **kwargs)
                loss_list[loss_name]["loss_value"] = loss_value
                logger.info(f"[INFO] Loss of {loss_name}: {loss_value}")

            except Exception as e:
                logger.error(f"[ERROR] Error in {loss_name} calculation: {e}")
                loss_list[loss_name]["loss_value"] = -1e6

        print("#" * 88)
        print(f"[DEBUG] loss_list: {loss_list}")
        print("#" * 88)

        total_loss = LossFactory.get_loss("total").calculate_loss(
            loss_list=loss_list)
        print(f"[DEBUG] total_loss: {total_loss}")

        # 保存对比图（可选）
        try:
            from utils.plot import plot_multiple_curves_sim_vs_sim
            context, detail_info = plot_multiple_curves_sim_vs_sim(
                sim=current_sim,
                ori_data=baseline_sim_data,
                cycle_idxs=[1],
                is_plot=False,
                is_save=True,
                save_dir=f'./results/{time_stamp}/plot',
                model=configs.get("pybamm.EXP_SETTING.model_name", ""),
                param=configs.get("pybamm.EXP_SETTING.param_name", ""),
                id=f'sim_vs_sim_exp_{exp_idx}')
        except Exception as e:
            logger.warning(f"[WARNING] Failed to save comparison plot: {e}")

    except Exception as e:
        logger.error(f"[ERROR] Error in black_box_function_sim_vs_sim: {e}")

    finally:
        # 记录迭代结束时间和耗时
        iteration_end_time = time.time()
        elapsed_time = iteration_end_time - iteration_start_time
        logger.info(f"[INFO] Total loss calculated: {total_loss}")
        logger.info(f"[INFO] loss_list: {loss_list}")
        logger.info(
            f"[INFO] Iteration completed. Time of this iteration: {elapsed_time:.2f} seconds."
        )

        return {
            "black_box_output": (-abs(total_loss), 0.0)
        }, loss_list, abs(total_loss)
