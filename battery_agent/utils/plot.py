import logging
import os
import matplotlib.pyplot as plt
import matplotlib.cm as cm
from matplotlib import gridspec

logger = logging.getLogger(__name__)


def plot_real_cycles(real_data,
                     cycle_index: list[int] | str = "all",
                     current_or_voltage: str = "both",
                     figsize=(12, 8),
                     time_stamp=None):
    """
    绘制指定周期的真实数据
    
    ['cycle_number', 'current_in_A', 'voltage_in_V', 'charge_capacity_in_Ah', 'discharge_capacity_in_Ah', 'time_in_s', 'temperature_in_C', 'internal_resistance_in_ohm']
    """
    if cycle_index == "all":
        cycle_indices = sorted(
            [cycle_data['cycle_number'] for cycle_data in real_data.values()])
    else:
        cycle_indices = cycle_index

    # 创建一个颜色映射
    cmap = cm.get_cmap('viridis', len(cycle_indices))

    # 创建一个归一化对象，用于颜色条
    norm = plt.Normalize(vmin=min(cycle_indices), vmax=max(cycle_indices))

    # 使用 gridspec 创建布局
    fig = plt.figure(figsize=figsize)
    gs = gridspec.GridSpec(2, 2, width_ratios=[1, 0.02], wspace=0.05)

    axes = [fig.add_subplot(gs[i, 0]) for i in range(2)]

    for i, cycle_idx in enumerate(cycle_indices):
        cycle_data = real_data[f"cycle_{cycle_idx}"]
        color = cmap(i)  # 获取渐变颜色

        if current_or_voltage == "both":
            axes[0].plot(cycle_data['time_in_s'],
                         cycle_data['current_in_A'],
                         color=color)
            axes[1].plot(cycle_data['time_in_s'],
                         cycle_data['voltage_in_V'],
                         color=color)
        elif current_or_voltage == "current":
            axes[0].plot(cycle_data['time_in_s'],
                         cycle_data['current_in_A'],
                         color=color)
        elif current_or_voltage == "voltage":
            axes[1].plot(cycle_data['time_in_s'],
                         cycle_data['voltage_in_V'],
                         color=color)

    # 添加标签和图例
    axes[0].set_ylabel('Current (A)')
    axes[1].set_ylabel('Voltage (V)')
    axes[1].set_xlabel('Time (s)')

    # 添加颜色条到最右侧
    cbar_ax = fig.add_subplot(gs[:, 1])  # 使用 gridspec 定义颜色条的位置
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])  # 仅用于颜色条
    cbar = fig.colorbar(sm, cax=cbar_ax)
    cbar.set_label('Cycle Index')

    # 调整布局以避免 tight_layout 警告
    plt.subplots_adjust(right=0.85, wspace=0.1)

    save_path = f"./results/{time_stamp}/plot/real_cycles_{cycle_index}.png"
    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    plt.savefig(save_path)

    return fig


def plot_real_capacity(real_data,
                       cycle_index: list[int] | str = "all",
                       figsize=(12, 8),
                       time_stamp=None):
    """
    绘制指定周期或所有周期的真实容量变化图
    
    参数:
    real_data: 包含cycle_data的字典
    cycle_index: 可选，指定特定周期或"all"表示所有周期
    figsize: 图形大小，默认(12, 8)
    time_stamp: 时间戳，用于保存文件
    
    返回:
    fig: 图形对象
    """
    # 提取每个cycle的discharge_capacity_in_Ah的最后一个值
    all_cycle_capacities = []
    all_cycle_numbers = []

    # 检查数据格式，支持两种可能的数据结构
    if 'formatted_cycle_data' in real_data:
        # 使用formatted_cycle_data
        for cycle_key, cycle_data in real_data['formatted_cycle_data'].items():
            if 'discharge_capacity_in_Ah' in cycle_data and cycle_data[
                    'discharge_capacity_in_Ah']:
                # 获取最后一个值作为该cycle的容量
                last_capacity = cycle_data['discharge_capacity_in_Ah'][-1]
                all_cycle_capacities.append(last_capacity)
                all_cycle_numbers.append(cycle_data['cycle_number'])
    elif 'cycle_data' in real_data:
        # 使用原始cycle_data
        for cycle_data in real_data['cycle_data']:
            if 'discharge_capacity_in_Ah' in cycle_data and cycle_data[
                    'discharge_capacity_in_Ah']:
                # 获取最后一个值作为该cycle的容量
                last_capacity = cycle_data['discharge_capacity_in_Ah'][-1]
                all_cycle_capacities.append(last_capacity)
                all_cycle_numbers.append(cycle_data['cycle_number'])
    else:
        logger.error(
            "[Error] Data does not contain 'cycle_data' or 'formatted_cycle_data' field"
        )
        return None

    if not all_cycle_capacities:
        logger.error("[Error] No valid capacity data found")
        return None

    # 根据cycle_index参数筛选数据
    if cycle_index != "all":
        cycle_capacities = []
        cycle_numbers = []
        for cycle_idx in cycle_index:
            if cycle_idx in all_cycle_numbers:
                cycle_capacities.append(
                    all_cycle_capacities[all_cycle_numbers.index(cycle_idx)])
                cycle_numbers.append(cycle_idx)
            else:
                logger.error(f"[Error] Cycle {cycle_idx} not found in data")
                return None
    else:
        cycle_capacities = all_cycle_capacities
        cycle_numbers = all_cycle_numbers

    # 按cycle_number排序
    sorted_data = sorted(zip(cycle_numbers, cycle_capacities))
    cycle_numbers, cycle_capacities = zip(*sorted_data)

    # 创建图形
    fig, ax = plt.subplots(figsize=figsize)

    # 绘制容量变化曲线
    ax.plot(cycle_numbers,
            cycle_capacities,
            'b-o',
            linewidth=2,
            markersize=3,
            markerfacecolor='white',
            markeredgewidth=2)

    # 设置标签和标题
    ax.set_xlabel('Cycle Index', fontsize=12)
    ax.set_ylabel('Discharge Capacity (Ah)', fontsize=12)

    # 根据cycle_index设置标题
    if cycle_index == "all":
        title = 'Battery Capacity Degradation Over All Cycles'
    else:
        title = f'Battery Capacity for Cycle {cycle_index}'

    ax.set_title(title, fontsize=14, fontweight='bold')

    # 添加网格
    ax.grid(True, alpha=0.3)

    # 设置x轴刻度为整数
    ax.xaxis.set_major_locator(plt.MaxNLocator(integer=True))

    # 添加数据标签（如果cycle数量不多的话）
    if len(cycle_numbers) <= 20:
        for i, (cycle_num,
                capacity) in enumerate(zip(cycle_numbers, cycle_capacities)):
            ax.annotate(f'{capacity:.3f}', (cycle_num, capacity),
                        textcoords="offset points",
                        xytext=(0, 10),
                        ha='center',
                        fontsize=8)

    # 调整布局
    plt.subplots_adjust(left=0.1, right=0.95, top=0.95, bottom=0.1)

    save_path = f"./results/{time_stamp}/plot/real_capacity_{cycle_index}.png"
    os.makedirs(os.path.dirname(save_path), exist_ok=True)

    plt.savefig(save_path, dpi=300, bbox_inches='tight')

    # 根据cycle_index设置日志信息
    if cycle_index == "all":
        logger.info(
            f"[Info] All cycles capacity degradation plot saved to: {save_path}"
        )
    else:
        logger.info(
            f"[Info] Cycle {cycle_index} capacity plot saved to: {save_path}")

    return fig


def plot_sim_capacity(sim_sol,
                      research_round: int,
                      cycle_index: list[int] | str = "all",
                      figsize=(12, 8),
                      time_stamp=None):
    """
    绘制指定周期或所有周期的仿真容量变化图
    """
    # 提取每个cycle的discharge_capacity_in_Ah的最后一个值
    all_cycle_capacities = []
    all_cycle_numbers = []

    if cycle_index == "all":
        cycle_index_to_plot = list(range(0, len(sim_sol.cycles)))
    else:
        cycle_index_to_plot = cycle_index

    for cycle_idx in cycle_index_to_plot:
        cycle_solution = sim_sol.cycles[cycle_idx]
        all_cycle_capacities.append(
            cycle_solution['Discharge capacity [A.h]'].entries[-1])
        all_cycle_numbers.append(cycle_idx)

    # 创建图形
    fig, ax = plt.subplots(figsize=figsize)

    # 绘制容量变化曲线
    ax.plot(all_cycle_numbers,
            all_cycle_capacities,
            'b-o',
            linewidth=2,
            markersize=3,
            markerfacecolor='white',
            markeredgewidth=2)

    ax.set_xlabel('Cycle Index', fontsize=12)
    ax.set_ylabel('Discharge Capacity (Ah)', fontsize=12)

    ax.set_title(f'Battery Capacity for Cycle {cycle_index}',
                 fontsize=14,
                 fontweight='bold')

    # 添加数据标签（如果cycle数量不多的话）
    if len(all_cycle_numbers) <= 20:
        for i, (cycle_num, capacity) in enumerate(
                zip(all_cycle_numbers, all_cycle_capacities)):
            ax.annotate(f'{capacity:.3f}', (cycle_num, capacity),
                        textcoords="offset points",
                        xytext=(0, 10),
                        ha='center',
                        fontsize=8)

    plt.subplots_adjust(left=0.1, right=0.95, top=0.95, bottom=0.1)

    save_path = f"./results/{time_stamp}/plot/sim_capacity_{research_round}_{cycle_index}.png"
    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    plt.savefig(save_path, dpi=300, bbox_inches='tight')

    return fig


def plot_real_and_sim_cycles(real_data,
                             sim_sol,
                             cycle_indices,
                             figsize=(12, 8),
                             time_stamp=None):
    """
    同时绘制指定周期的真实数据和仿真数据进行比较
    
    参数:
    real_data: 真实数据字典或数组
    sim_sol: 仿真解决方案对象
    cycle_indices: 要绘制的周期索引列表或范围
    figsize: 图形大小，默认(12, 8)
    
    返回:
    fig, axes: 图形对象和子图数组，可用于进一步自定义
    """
    # 创建一个包含两个子图的figure
    fig, axes = plt.subplots(2, 1, figsize=figsize, sharex=True)

    # 设置线型和颜色，以区分不同周期和数据类型
    real_style = '-'  # 实线表示真实数据
    sim_style = '--'  # 虚线表示仿真数据

    # 循环处理每个指定的周期
    for cycle_idx in cycle_indices:
        # 绘制真实数据
        try:
            cycle_data = real_data[cycle_idx]
            time_real = [
                time_in_s - cycle_data['time_in_s'][0]
                for time_in_s in cycle_data['time_in_s']
            ]
            current_real = cycle_data['current_in_A']
            voltage_real = cycle_data['voltage_in_V']

            # 绘制真实数据的电流和电压
            axes[0].plot(time_real,
                         current_real,
                         linestyle=real_style,
                         label=f'Real Cycle {cycle_idx}')
            axes[1].plot(time_real,
                         voltage_real,
                         linestyle=real_style,
                         label=f'Real Cycle {cycle_idx}')

        except (KeyError, IndexError) as e:
            print(
                f"Warning: Could not plot real data for cycle {cycle_idx}: {e}"
            )

        # 绘制仿真数据
        try:
            cycle_solution = sim_sol.cycles[cycle_idx]
            time_sim = cycle_solution["Time [s]"].entries
            time_sim = time_sim - time_sim[0]  # 从0开始
            current_sim = -cycle_solution["Current [A]"].entries
            voltage_sim = cycle_solution["Terminal voltage [V]"].entries

            # 绘制仿真数据的电流和电压
            axes[0].plot(time_sim,
                         current_sim,
                         linestyle=sim_style,
                         label=f'Sim Cycle {cycle_idx}')
            axes[1].plot(time_sim,
                         voltage_sim,
                         linestyle=sim_style,
                         label=f'Sim Cycle {cycle_idx}')

        except (KeyError, IndexError, AttributeError) as e:
            print(
                f"Warning: Could not plot simulation data for cycle {cycle_idx}: {e}"
            )

    # 添加标签和标题
    axes[0].set_ylabel('Current [A]')
    axes[0].set_title('Current vs Time: Real vs Simulation')
    axes[0].grid(True)

    axes[1].set_ylabel('Voltage [V]')
    axes[1].set_xlabel('Time [s]')
    axes[1].set_title('Voltage vs Time: Real vs Simulation')
    axes[1].grid(True)

    # 添加图例
    # 如果周期太多，可能需要调整图例位置或格式
    if len(cycle_indices) <= 5:
        axes[0].legend()
        axes[1].legend()
    else:
        axes[0].legend(loc='upper right', ncol=2, fontsize='small')
        axes[1].legend(loc='upper right', ncol=2, fontsize='small')

    # 调整布局
    plt.subplots_adjust(left=0.1, right=0.95, top=0.95, bottom=0.1)

    cycle_indices_str = "_".join(str(i) for i in cycle_indices)
    plt.savefig(
        f"./chkpts/{time_stamp}/degradation_compare_{cycle_indices_str}.png")

    return fig, axes


def plot_real_and_sim_capacity(real_data,
                               sim_sol,
                               cycle_indices,
                               figsize=(12, 8),
                               time_stamp=None):
    """
    同时绘制指定周期的真实数据和仿真数据进行比较
    """
    pass


#####################################################################
############## from call api all params new.ipynb ###################
#####################################################################

import os
import numpy as np
import pickle
import pandas as pd
import matplotlib.pyplot as plt


def plot_figure(ax,
                x=None,
                y=None,
                title='',
                xlabel='',
                ylabel='',
                label=None,
                linestyle='-'):
    if isinstance(x, np.ndarray) or isinstance(x, list):
        ax.plot(x, y, label=label, alpha=0.8, linewidth=1.5, linestyle=linestyle)
    else:
        ax.plot(y, label=label, alpha=0.8, linewidth=1.5, linestyle=linestyle)
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.legend()


def plot_curves(sim,
                cycle_idx=1,
                is_plot=True,
                is_save=False,
                model='',
                param=''):
    time = sim.solution.cycles[cycle_idx]["Time [s]"].entries
    current = sim.solution.cycles[cycle_idx]["Current [A]"].entries
    voltage = sim.solution.cycles[cycle_idx]["Terminal voltage [V]"].entries
    capacity = sim.solution.cycles[cycle_idx][
        "Discharge capacity [A.h]"].entries

    fig, axs = plt.subplots(4, 1, figsize=(10, 20))

    plot_figure(axs[0],
                x=time,
                y=-current,
                title=f'{model} {param} Current vs Time',
                xlabel='Time [s]',
                ylabel='Current [A]')
    plot_figure(axs[1],
                x=time,
                y=voltage,
                title=f'{model} {param} Voltage vs Time',
                xlabel='Time [s]',
                ylabel='voltage [V]')
    plot_figure(axs[2],
                x=time,
                y=capacity,
                title=f'{model} {param} Capacity vs Time',
                xlabel='Time [s]',
                ylabel='Discharge capacity [A.h]')
    plot_figure(axs[3],
                x=capacity,
                y=voltage,
                title=f'{model} {param} Capacity vs Voltage',
                xlabel='Discharge capacity [A.h]',
                ylabel='voltage [V]')

    plt.tight_layout()

    if is_save:
        fig.savefig(
            f'./pybamm_output/compare_models/{model}_{param}_{cycle_idx}.png')

    if is_plot:
        plt.show()
    else:
        plt.close()


def plot_multiple_curves(sim,
                         ori_data=None,
                         cycle_idxs=(1, 99, 299),
                         is_plot=True,
                         is_save=False,
                         save_dir='./pybamm_output/compare_models',
                         model='',
                         param='',
                         id='0',
                         add_request=True):
    fig, axs = plt.subplots(2, 1, figsize=(10, 10))

    context = f'{id} info:'
    detail_info = []
    for cycle_idx in cycle_idxs:
        if cycle_idx >= len(sim.solution.cycles):
            logger.warning(
                f"Cycle {cycle_idx} not found in simulation solution (n_cycles={len(sim.solution.cycles)}). Skipping."
            )
            continue

        cycle_detail = {
            'cycle_idx': cycle_idx,
            'simulated': {},
            'real': {},
        }
        time = sim.solution.cycles[cycle_idx]["Time [s]"].entries
        current = sim.solution.cycles[cycle_idx]["Current [A]"].entries
        voltage = sim.solution.cycles[cycle_idx][
            "Terminal voltage [V]"].entries
        capacity = sim.solution.cycles[cycle_idx][
            "Discharge capacity [A.h]"].entries

        discharge_mask = current > 0
        charge_mask = current < 0

        plot_figure(axs[0],
                    time - time[0],
                    y=-current,
                    title=f'{model} {param} Current vs Time',
                    xlabel='Time [s]',
                    ylabel='Current [A]',
                    label=f'{model}-{param}-{cycle_idx}',
                    linestyle='--')
        plot_figure(axs[1],
                    time - time[0],
                    y=voltage,
                    title=f'{model} {param} Voltage vs Time',
                    xlabel='Time [s]',
                    ylabel='voltage [V]',
                    label=f'{model}-{param}-{cycle_idx}',
                    linestyle='--')
        # plot_figure(axs[2], time-time[0], y=capacity, title=f'{model} {param} Capacity vs Time', xlabel='Time [s]', ylabel='Discharge capacity [A.h]', label=f'{model}-{param}-{cycle_idx}')
        # plot_figure(axs[3], x=voltage[discharge_mask], y=capacity[discharge_mask], title=f'{model} {param} Capacity vs Voltage discharge', xlabel='voltage [V]', ylabel='Discharge capacity [A.h]', label=f'{model}-{param}-{cycle_idx}')

        from utils.data import get_all_periods
        periods = get_all_periods(current)
        print(periods)
        period_names = [
            'first rest', 'Charge Constant Current', 'second rest',
            'Charge Constant Voltage', 'third rest',
            'Discharge Constant Current', 'fourth rest'
        ]
        for i in range(len(periods)):
            period_name = period_names[i]

            period = periods[i]
            if 'rest' in period_name:
                continue
            # print(f'Simulated battery {period_name} last {(time[period[1]]- time[period[0]]):.2f} seconds')
            context += f'Simulated battery cycle {cycle_idx} {period_name} last {(time[period[1]]- time[period[0]]):.2f} seconds \n '
            cycle_detail['simulated'][period_name] = {
                'voltage': voltage[period[0]:period[1] + 1],
                'current': current[period[0]:period[1] + 1],
                'time': time[period[0]:period[1] + 1],
            }

        if ori_data:
            time = np.array(ori_data[cycle_idx]['time_in_s'])
            current = np.array(ori_data[cycle_idx]['current_in_A'])
            voltage = np.array(ori_data[cycle_idx]['voltage_in_V'])
            # charge_capacity = np.array(
            #     ori_data[cycle_idx]['charge_capacity_in_Ah'])
            # discharge_capacity = np.array(
            #     ori_data[cycle_idx]['discharge_capacity_in_Ah'])
            # Qdlin = cycle_info[cycle_idx]['Qdlin']
            # discharge_mask = current < 0
            # charge_mask = current > 0

            # fig, axs = plt.subplots(4, 1, figsize=(10, 20))
            # print(voltage.shape, discharge_capacity.shape, discharge_mask.shape)
            plot_figure(axs[0],
                        x=time - time[0],
                        y=current,
                        title=f'{model} {param} Current vs Time',
                        xlabel='Time [s]',
                        ylabel='Current [A]',
                        label=f'origin-{cycle_idx}')
            plot_figure(axs[1],
                        x=time - time[0],
                        y=voltage,
                        title=f'{model} {param} Voltage vs Time',
                        xlabel='Time [s]',
                        ylabel='voltage [V]',
                        label=f'origin-{cycle_idx}')
            # plot_figure(axs[2], x=(time-time[0])[charge_mask], y=charge_capacity[charge_mask], title=f'{model} {param} Capacity vs Time', xlabel='Time [s]', ylabel='Discharge capacity [A.h]', label=f'origin-{cycle_idx}')
            # plot_figure(axs[3],  x=voltage[discharge_mask], y=discharge_capacity[discharge_mask], title=f'{model} {param} Capacity vs Voltage', xlabel='voltage [V]', ylabel='Discharge capacity [A.h]', label=f'origin-{cycle_idx}')
            # print('origin discharge capacity:', discharge_capacity[discharge_mask].max())
            from utils.data import get_all_periods
            periods = get_all_periods(current)

            if len(periods) == 7:
                period_names = ['first rest', 'Charge Constant Current', 'second rest', 'Charge Constant Voltage', 'third rest', 'Discharge Constant Current', 'fourth rest']
            elif len(periods) == 5:
                period_names = ['first rest', 'Charge Constant Current', 'second rest', 'Discharge Constant Current', 'third rest']
                
            for i in range(len(periods)):
                period_name = period_names[i]
                period = periods[i]
                if 'rest' in period_name:
                    continue
                # print(f'Real battery {period_name} last {(time[period[1]]- time[period[0]]):.2f} seconds')
                context += f'Real battery cycle {cycle_idx} {period_name} last {(time[period[1]]- time[period[0]]):.2f} seconds \n '
                cycle_detail['real'][period_name] = {
                    'voltage': voltage[period[0]:period[1] + 1],
                    'current': current[period[0]:period[1] + 1],
                    'time': time[period[0]:period[1] + 1],
                }
        detail_info.append(cycle_detail)
    # print('Could you describe the problem and analyze problem with the corresponding current and voltage curves then output the next updated params ')
    if add_request == True:
        context += 'Could you describe the problem and analyze problem with the corresponding current and voltage curves then output the next updated params, you just need to updated these params, and not change other params '
    plt.tight_layout()
    if is_save:
        if not os.path.exists(save_dir):
            os.makedirs(save_dir)
        fig.savefig(f'{save_dir}/{id}.png')

    if is_plot:
        plt.show()
    else:
        plt.close()

    return context, detail_info


def plot_parameter_convergence(results_dir, yaml_path, test_id, search_keys, suffix=""):
    """从 params.jsonl 中读取历史数据并绘制参数收敛轨迹 (针对 Agent)，分为几何参数和 SEI 参数两组分开绘制"""
    import json
    import yaml
    import math
    from battery_agent.params import initial_params_for_first_cycle
    
    params_path = os.path.join(results_dir, 'params.jsonl')
    if not os.path.exists(params_path):
        return

    # 1. 加载历史数据
    history_params = []
    with open(params_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(data, list) and len(data) > 0:
                p = data[0]
                if not p and len(history_params) == 0:
                    p = {k: initial_params_for_first_cycle.get(k) for k in search_keys}
                history_params.append(p)
            elif isinstance(data, dict):
                history_params.append(data)
    
    if not history_params:
        return

    rounds = list(range(1, len(history_params) + 1))
    
    # 2. 获取真值 (Ground Truth)
    truth_params = {}
    try:
        if yaml_path and os.path.exists(yaml_path):
            with open(yaml_path, 'r', encoding='utf-8') as f:
                all_truths = yaml.safe_load(f) or {}

            # test_id 可能是 int 或 str，尽量匹配
            if test_id in all_truths:
                truth_params = (all_truths.get(test_id) or {}).get('parameter_change', {}) or {}
            elif str(test_id) in all_truths:
                truth_params = (all_truths.get(str(test_id)) or {}).get('parameter_change', {}) or {}
            else:
                for k in all_truths:
                    if str(k) == str(test_id):
                        truth_params = (all_truths.get(k) or {}).get('parameter_change', {}) or {}
                        break
    except Exception as e:
        logger.warning(f"Failed to load ground truth for plotting: {e}")

    # 分组
    sei_keys = [k for k in search_keys if "SEI" in k]
    geom_keys = [k for k in search_keys if "SEI" not in k]

    def _plot_group(keys, group_name, title_desc):
        if not keys:
            return

        n_params = len(keys)
        n_cols = 3
        n_rows = math.ceil(n_params / n_cols)
        
        # 3. 绘图
        try:
            plt.switch_backend('Agg')
        except Exception:
            pass
        fig, axes = plt.subplots(n_rows, n_cols, figsize=(6 * n_cols, 4 * n_rows))
        
        # 处理只有一行或一列的特殊情况，确保 axes 是列表
        if n_params == 1:
            axes = [axes]
        elif isinstance(axes, np.ndarray):
            axes = axes.flatten()
        
        title_suffix = f" - {suffix}" if suffix else ""
        fig.suptitle(f"Agent {title_desc} Converg. (ID: {test_id}){title_suffix}", fontsize=18)

        # 维护一个当前参数状态
        current_state = {k: initial_params_for_first_cycle.get(k) for k in keys}

        for i, param_name in enumerate(keys):
            if i >= len(axes): break
            ax = axes[i]
            
            # 提取并填充该参数的尝试轨迹
            plot_y = []
            last_val = current_state.get(param_name)
            
            for h in history_params:
                val = h.get(param_name)
                if val is not None:
                    last_val = val
                plot_y.append(last_val)
            
            if any(v is not None for v in plot_y):
                ax.plot(rounds, plot_y, marker='o', label='Agent', color='#4CAF50', alpha=0.7)
            
            # 绘制真值水平线
            if param_name in truth_params:
                truth_val = truth_params[param_name]
                ax.axhline(y=truth_val, color='#F44336', linestyle='--', label='Truth', linewidth=2)
                
                valid_plot_y = [v for v in plot_y if v is not None]
                if valid_plot_y:
                    all_vals = valid_plot_y + [truth_val]
                    margin = (max(all_vals) - min(all_vals)) * 0.2
                    if margin == 0: margin = abs(truth_val) * 0.1 if truth_val != 0 else 0.1
                    ax.set_ylim(min(all_vals)-margin, max(all_vals)+margin)

            ax.set_title(param_name.split('[')[0].strip(), fontsize=11)
            ax.set_xlabel("Round")
            ax.grid(True, alpha=0.3)
            if i == 0: ax.legend()
        
        # 隐藏多余的子图
        for j in range(i + 1, len(axes)):
            axes[j].axis('off')

        plt.tight_layout(rect=[0, 0.03, 1, 0.95])
        
        file_suffix = f"_{suffix}" if suffix else ""
        filename = f'agent_trace_{group_name}{file_suffix}.png'
        
        convergence_plot_path = os.path.join(results_dir, 'plot', filename)
        os.makedirs(os.path.dirname(convergence_plot_path), exist_ok=True)
        plt.savefig(convergence_plot_path)
        plt.close()
        logger.info(f"Agent {group_name} convergence plot saved to {convergence_plot_path}")

    # 分别绘制
    _plot_group(geom_keys, "geometry", "Geometry")
    _plot_group(sei_keys, "sei", "SEI")
