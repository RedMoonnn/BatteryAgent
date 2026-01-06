import logging
import pickle
import pybamm
from typing import Sequence, Union
Number = Union[int, float]


from .plot import plot_real_cycles, plot_real_capacity

logger = logging.getLogger(__name__)


def load_and_visualize_real_data(time_stamp: str):
    real_data = load_battery_data()
    if real_data is None:
        logger.error("[Error] real_data is None, cannot visualize.")
        return None
    
    logger.info(
        f"[Info] Real cycle data keys: {real_data['cycle_data'][0].keys()}")

    formatted_real_data = real_data['formatted_cycle_data']
    plot_real_cycles(real_data=formatted_real_data,
                     cycle_index="all",
                     time_stamp=time_stamp)
    plot_real_capacity(real_data=real_data,
                       cycle_index="all",
                       time_stamp=time_stamp)

    try:
        plot_real_cycles(real_data=formatted_real_data,
                         cycle_index=[200, 400, 600],
                         time_stamp=time_stamp)
        plot_real_capacity(real_data=real_data,
                           cycle_index=[200, 400, 600],
                           time_stamp=time_stamp)
    except Exception as e:
        logger.error(f"[Error] {e}")

    return real_data


def load_battery_data(data_path="./real_world_data/CALCE_CS2_33.pkl"):
    """加载电池数据"""
    try:
        with open(data_path, 'rb') as f:
            real_data = pickle.load(f)

        if 'cycle_data' not in real_data:
            logger.error("[Error] Data does not contain 'cycle_data' field")
            return None

        logger.info(
            f"[Info] Loaded data, total cycles: {len(real_data['cycle_data'])}"
        )

        real_data['formatted_cycle_data'] = {
            f"cycle_{cycle_data['cycle_number']}": {
                'cycle_number':
                cycle_data['cycle_number'],
                'current_in_A':
                cycle_data['current_in_A'],
                'voltage_in_V':
                cycle_data['voltage_in_V'],
                'charge_capacity_in_Ah':
                cycle_data['charge_capacity_in_Ah'],
                'discharge_capacity_in_Ah':
                cycle_data['discharge_capacity_in_Ah'],
                'time_in_s': [
                    time - min(cycle_data['time_in_s'])
                    for time in cycle_data['time_in_s']
                ],
                'temperature_in_C':
                cycle_data['temperature_in_C'],
                'internal_resistance_in_ohm':
                cycle_data['internal_resistance_in_ohm']
            }
            for cycle_data in real_data['cycle_data']
        }
        return real_data

    except Exception as e:
        logger.error(f"[Error] Failed to load data: {str(e)}")
        return None

def assign_variables_from_dict(d):
    for key, value in d.items():
        exec(f"{key} = {value}", globals())


def make_cccv(charge_c_rate: Number, charge_v_cut: Number, discharge_c_rate: Number, discharge_v_cut: Number, cycle_len: int = 1, rest: str | None = None):
    """
    Classic CCCV 充电: CC 到 v_max, 然后保持直到电流阈值 (e.g. 'C/20' 或 '50 mA')。
    CV 放电: CC 到 voltage cut-off
    """
    return pybamm.Experiment([(
        "Rest for 1 second",
        f"Charge at {charge_c_rate}C until {charge_v_cut} V", 
        "Rest for 1 second",
        f"Hold at {charge_v_cut} V until C/20", 
        "Rest for 90 second",
        f"Discharge at {discharge_c_rate}C until {discharge_v_cut} V", 
        "Rest for 90 second"
        )
    ] * cycle_len)
    


import pybamm

def load_simulated_battery_data(settings, cycle_len=2, solver_config=None):
    """
    从给定的设置加载模拟的电池数据。
    charge_c_rate, discharge_c_rate, model_name, param_name, parameter_change
    """
    options = {
        "SEI": "reaction limited",  # 确保启用 SEI 模型
        "SEI film resistance": "distributed",
    }
    models = {
        'SPM': pybamm.lithium_ion.SPM(options=options),
        'SPMe': pybamm.lithium_ion.SPMe(options=options),
        'DFN': pybamm.lithium_ion.DFN(options=options),
    }
    model = models[settings['model_name']]

    param = pybamm.ParameterValues(settings['param_name'])
    params_Chen2020 = pybamm.ParameterValues('Chen2020')
    if settings['param_name'] in ['Prada2013', 'ORegan2022']:
        append_params = {}
        for i in params_Chen2020:
            if i not in param:
                append_params[i] = params_Chen2020[i]
        param.update(append_params, check_already_exists=False)

    v_min = param["Lower voltage cut-off [V]"]
    v_max = param["Upper voltage cut-off [V]"]

    param.update(settings['parameter_change'], check_already_exists=False)
    # protocols = make_cc(charge_c_rate=charge_c_rate, charge_v_cut=v_max, discharge_c_rate=discharge_c_rate, discharge_v_cut=v_min, cycle_len=cycle_len)
    experiment = make_cccv(charge_c_rate=settings['charge_c_rate'], charge_v_cut=v_max, discharge_c_rate=settings['discharge_c_rate'], discharge_v_cut=v_min, cycle_len=cycle_len)

    sim = pybamm.Simulation(model, parameter_values=param, experiment=experiment)
    # Use configurable solver settings (default values are defined in battery_agent.simulation)
    try:
        from battery_agent.simulation import build_casadi_solver
        solver = build_casadi_solver(solver_config)
    except Exception:
        solver = pybamm.CasadiSolver(mode="safe", dt_max=60)
    sol = sim.solve(solver=solver)
    
    cycle_data = []
    for cycle_idx in range(cycle_len):
        cycle_info ={}
        cycle_info['time_in_s'] = sim.solution.cycles[cycle_idx]["Time [s]"].entries
        cycle_info['current_in_A'] = -sim.solution.cycles[cycle_idx]["Current [A]"].entries
        cycle_info['voltage_in_V'] = sim.solution.cycles[cycle_idx]["Terminal voltage [V]"].entries
        cycle_info['discharge_capacity_in_Ah'] = sim.solution.cycles[cycle_idx]["Discharge capacity [A.h]"].entries
    
        cycle_data.append(cycle_info)
    return cycle_data

#####################################################################
############## from call api all params new.ipynb ###################
#####################################################################

import numpy as np

def get_all_periods(current):
    # 查找数组等于零的索引
    zero_indices = np.where(current == 0)[0]

    # 初始化一个列表来存储 periods
    periods = []

    # 检查数组中是否有零
    if zero_indices.size > 0:
        # 初始化第一个 period 的开始索引
        start_idx = zero_indices[0]
        
        # 遍历零索引以查找连续的 periods
        for i in range(1, len(zero_indices)):
            if zero_indices[i] != zero_indices[i-1] + 1:
                # period 结束
                end_idx = zero_indices[i-1]
                periods.append((start_idx, end_idx))
                # 新的 period 开始
                start_idx = zero_indices[i]
        
        # 追加最后一个 period
        periods.append((start_idx, zero_indices[-1]))

    # Print the periods
    # print("Periods where values are equal to zero:", periods)
    new_periods = []
    for i in range(len(periods)-1):
        new_periods.append(periods[i])
        new_periods.append([periods[i][1] + 1, periods[i+1][0]])
    new_periods.append(periods[-1])
    return new_periods


def construct_sim_data(sim_sol):
    """
    Construct simulation data dictionary from PyBaMM solution.
    """
    try:
        sim_data = {}

        logger.info(f"[Info] cycle num of solution: {len(sim_sol.cycles)}")
        for cycle in range(0, len(sim_sol.cycles)):
            cycle_str = f"cycle_{cycle+1}"
            print(f"DEBUG CONSTRUCT: created key {cycle_str}")
            sim_data[cycle_str] = {}
            # Verify keys exist in PyBaMM solution
            sim_data[cycle_str]['capacity_in_Ah'] = sim_sol.cycles[cycle][
                "Discharge capacity [A.h]"].entries[-1]
            
            sim_data[cycle_str]['time_in_s'] = sim_sol.cycles[cycle][
                "Time [s]"].entries
            sim_data[cycle_str][
                'current_in_A'] = -sim_sol.cycles[cycle]["Current [A]"].entries
            # Note: PyBaMM variable names might vary slightly (e.g. 'Terminal voltage [V]')
            # Check what 'Voltage [V]' refers to. In load_simulated_battery_data it uses "Terminal voltage [V]".
            # The code I copied uses "Voltage [V]". This might be a discrepancy.
            # I will use "Terminal voltage [V]" if "Voltage [V]" fails, or stick to the source if convinced.
            # Checking load_simulated_battery_data lines 147: cycle_info['voltage_in_V'] = sim.solution.cycles[cycle_idx]["Terminal voltage [V]"].entries
            # So "Terminal voltage [V]" is likely correct for modern PyBaMM.
            # The source code used "Voltage [V]". This might be old PyBaMM.
            # I will use "Terminal voltage [V]" to be safe for this environment.
            # Check available keys using .keys() to avoid implicit iteration issues
            # Try to get voltage using common keys
            try:
                sim_data[cycle_str]['voltage_in_V'] = sim_sol.cycles[cycle]["Terminal voltage [V]"].entries
            except KeyError:
                try:
                    sim_data[cycle_str]['voltage_in_V'] = sim_sol.cycles[cycle]["Voltage [V]"].entries
                except KeyError:
                    logger.warning(f"[Warning] Voltage variable not found in cycle {cycle}, setting to empty list.")
                    sim_data[cycle_str]['voltage_in_V'] = []

            logger.info(f"[Info] [{cycle_str}] processed.")

        return sim_data
    except Exception as e:
        logger.exception(f"[Error] constructing sim data: {e}")
        return {}
