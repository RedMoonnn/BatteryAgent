import logging
import os
import matplotlib.pyplot as plt
import matplotlib.cm as cm
from matplotlib import gridspec

# 设置matplotlib配置，增加最大图形数量警告阈值
plt.rcParams['figure.max_open_warning'] = 50

logger = logging.getLogger(__name__)


def close_all_figures():
    """
    关闭所有打开的matplotlib图形，释放内存
    """
    plt.close('all')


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

    # 关闭图形以释放内存
    plt.close(fig)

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

    # 关闭图形以释放内存
    plt.close(fig)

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

    # 关闭图形以释放内存
    plt.close(fig)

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

    # 关闭图形以释放内存
    plt.close(fig)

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
                label=None):
    if isinstance(x, np.ndarray) or isinstance(x, list):
        ax.plot(x, y, label=label, alpha=0.8, linewidth=1.5)
    else:
        ax.plot(y, label=label, alpha=0.8, linewidth=1.5)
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
        plt.close(fig)  # 明确关闭图形以释放内存


def plot_multiple_curves(sim,
                         ori_data=None,
                         cycle_idxs=[1, 99, 299],
                         is_plot=True,
                         is_save=False,
                         save_dir='./pybamm_output/compare_models',
                         model='',
                         param='',
                         id=0,
                         add_request=True):
    fig, axs = plt.subplots(2, 1, figsize=(10, 10))

    context = ''
    detail_info = {
        'simulated': {},
        'real': {},
    }
    for cycle_idx in cycle_idxs:
        time = sim.solution.cycles[cycle_idx]["Time [s]"].entries
        current = sim.solution.cycles[cycle_idx]["Current [A]"].entries
        voltage = sim.solution.cycles[cycle_idx][
            "Terminal voltage [V]"].entries
        print(f"[INFO] length of time: {len(time)}")
        print(f"[INFO] length of voltage: {len(voltage)}")
        print(f"[INFO] length of current: {len(current)}")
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
                    label=f'{model}-{param}-{cycle_idx}')
        plot_figure(axs[1],
                    time - time[0],
                    y=voltage,
                    title=f'{model} {param} Voltage vs Time',
                    xlabel='Time [s]',
                    ylabel='voltage [V]',
                    label=f'{model}-{param}-{cycle_idx}')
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
            context += f'Simulated battery {period_name} last {(time[period[1]]- time[period[0]]):.2f} seconds \n '
            detail_info['simulated'][period_name] = {
                'voltage': voltage[period[0]:period[1] + 1],
                'current': current[period[0]:period[1] + 1],
                'time': time[period[0]:period[1] + 1],
            }

        if ori_data:
            time = np.array(ori_data[cycle_idx]['time_in_s'])
            current = np.array(ori_data[cycle_idx]['current_in_A'])
            voltage = np.array(ori_data[cycle_idx]['voltage_in_V'])
            charge_capacity = np.array(
                ori_data[cycle_idx]['charge_capacity_in_Ah'])
            discharge_capacity = np.array(
                ori_data[cycle_idx]['discharge_capacity_in_Ah'])
            # Qdlin = cycle_info[cycle_idx]['Qdlin']
            discharge_mask = current < 0
            charge_mask = current > 0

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
                # print(f'Real battery {period_name} last {(time[period[1]]- time[period[0]]):.2f} seconds')
                context += f'Real battery {period_name} last {(time[period[1]]- time[period[0]]):.2f} seconds \n '
                detail_info['real'][period_name] = {
                    'voltage': voltage[period[0]:period[1] + 1],
                    'current': current[period[0]:period[1] + 1],
                    'time': time[period[0]:period[1] + 1],
                }

    # print('Could you describe the problem and analyze problem with the corresponding current and voltage curves then output the next updated params ')
    if add_request == True:
        context += 'Could you describe the problem and analyze problem with the corresponding current and voltage curves then output the next updated params, you just need to updated these params, and not change other params '
    plt.tight_layout()
    if is_save:
        os.makedirs(save_dir, exist_ok=True)
        fig.savefig(f'{save_dir}/{id}.png')

    if is_plot:
        plt.show()
    else:
        plt.close(fig)  # 明确关闭图形以释放内存

    return context, detail_info

def plot_multiple_curves_sim_vs_sim(sim,
                         ori_data=None,
                         cycle_idxs=[1, 99, 299],
                         is_plot=True,
                         is_save=False,
                         save_dir='./pybamm_output/compare_models',
                         model='',
                         param='',
                         id=0,
                         add_request=True):
    fig, axs = plt.subplots(2, 1, figsize=(10, 10))

    context = ''
    detail_info = {
        'simulated': {},
        'real': {},
    }
    for cycle_idx in cycle_idxs:
        time = sim.solution.cycles[cycle_idx]["Time [s]"].entries
        current = sim.solution.cycles[cycle_idx]["Current [A]"].entries
        voltage = sim.solution.cycles[cycle_idx][
            "Terminal voltage [V]"].entries
        print(f"[INFO] length of time: {len(time)}")
        print(f"[INFO] length of voltage: {len(voltage)}")
        print(f"[INFO] length of current: {len(current)}")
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
                    label=f'{model}-{param}-{cycle_idx}')
        plot_figure(axs[1],
                    time - time[0],
                    y=voltage,
                    title=f'{model} {param} Voltage vs Time',
                    xlabel='Time [s]',
                    ylabel='voltage [V]',
                    label=f'{model}-{param}-{cycle_idx}')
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
            context += f'Simulated battery {period_name} last {(time[period[1]]- time[period[0]]):.2f} seconds \n '
            detail_info['simulated'][period_name] = {
                'voltage': voltage[period[0]:period[1] + 1],
                'current': current[period[0]:period[1] + 1],
                'time': time[period[0]:period[1] + 1],
            }

        if ori_data:
            cycle_idx_str = f"cycle_{cycle_idx}"
            time = np.array(ori_data[cycle_idx_str]['time_in_s'])
            current = np.array(ori_data[cycle_idx_str]['current_in_A'])
            voltage = np.array(ori_data[cycle_idx_str]['voltage_in_V'])
            # charge_capacity = np.array(
            #     ori_data[cycle_idx_str]['charge_capacity_in_Ah'])
            # discharge_capacity = np.array(
            #     ori_data[cycle_idx_str]['discharge_capacity_in_Ah'])
            # # Qdlin = cycle_info[cycle_idx]['Qdlin']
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
                # print(f'Real battery {period_name} last {(time[period[1]]- time[period[0]]):.2f} seconds')
                context += f'Real battery {period_name} last {(time[period[1]]- time[period[0]]):.2f} seconds \n '
                detail_info['real'][period_name] = {
                    'voltage': voltage[period[0]:period[1] + 1],
                    'current': current[period[0]:period[1] + 1],
                    'time': time[period[0]:period[1] + 1],
                }

    # print('Could you describe the problem and analyze problem with the corresponding current and voltage curves then output the next updated params ')
    if add_request == True:
        context += 'Could you describe the problem and analyze problem with the corresponding current and voltage curves then output the next updated params, you just need to updated these params, and not change other params '
    plt.tight_layout()
    if is_save:
        os.makedirs(save_dir, exist_ok=True)
        fig.savefig(f'{save_dir}/{id}.png')

    if is_plot:
        plt.show()
    else:
        plt.close(fig)  # 明确关闭图形以释放内存

    return context, detail_info


def plot_parameter_convergence(results_dir, yaml_path, test_id, search_keys=None, suffix=""):
    """
    从 bo_records.jsonl 或 bo_sim_vs_sim_records.jsonl 中读取历史数据
    并绘制参数收敛轨迹 (针对 Baseline)，分为几何参数和 SEI 参数两组分开绘制
    """
    import json
    import yaml
    import math

    # 1. 尝试查找记录文件
    record_files = ['bo_records.jsonl', 'bo_sim_vs_sim_records.jsonl']
    candidates = []
    for f_name in record_files:
        p = os.path.join(results_dir, f_name)
        if os.path.exists(p):
            candidates.append(p)
    
    if not candidates:
        logger.warning(f"No BO record file found in {results_dir}")
        return
    
    # 如果两个文件都存在，优先选择最近更新的那个（避免同一 results_dir 跑过多个实验时选错）
    params_path = max(candidates, key=os.path.getmtime)
    logger.info(f"Using BO record file for convergence plot: {os.path.basename(params_path)}")

    # 1. 加载历史数据
    history_params = []
    with open(params_path, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                data = json.loads(line)
                # Baseline 记录格式: {"parameters": {...}, ...}
                if "parameters" in data:
                    history_params.append(data["parameters"])
            except json.JSONDecodeError:
                continue
    
    if not history_params:
        logger.warning("No valid history parameters found")
        return

    rounds = list(range(1, len(history_params) + 1))
    
    # 2. 获取真值 (Ground Truth)
    # 如果参数中有 True/False，yaml可能加载为 boolean，需注意
    truth_params = {}
    try:
        if yaml_path and os.path.exists(yaml_path):
            with open(yaml_path, 'r', encoding='utf-8') as f:
                all_truths = yaml.safe_load(f)
            # test_id 可能是 int 或 str，尝试匹配
            if test_id in all_truths:
                truth_params = all_truths[test_id].get('parameter_change', {})
            elif str(test_id) in all_truths:
                truth_params = all_truths[str(test_id)].get('parameter_change', {})
            else:
                # 尝试用 key 匹配
                for k in all_truths:
                    if str(k) == str(test_id):
                        truth_params = all_truths[k].get('parameter_change', {})
                        break
    except Exception as e:
        logger.warning(f"Failed to load ground truth for plotting: {e}")

    # 如果没有传入 search_keys，从历史数据中获取
    if not search_keys and history_params:
        search_keys = list(history_params[0].keys())
        
    if not search_keys:
        return

    # 兼容：pipeline 可能传入“原始参数名”（包含空格/括号等），但记录文件里是 Ax 的 cleaned_name
    history_keyset = set(history_params[0].keys()) if history_params else set()
    
    def _clean_param_name(name: str) -> str:
        return (name.replace(" ", "_")
                    .replace("[", "")
                    .replace("]", "")
                    .replace("(", "")
                    .replace(")", ""))
    
    keys_to_use = []
    display_name = {}  # key_in_history -> display_name(尽量用原始名，便于读图/对齐truth)
    missing = []
    for k in search_keys:
        if k in history_keyset:
            keys_to_use.append(k)
            display_name[k] = k
            continue
        ck = _clean_param_name(k)
        if ck in history_keyset:
            keys_to_use.append(ck)
            display_name[ck] = k
            continue
        missing.append(k)
    
    if missing:
        logger.warning(f"Some parameters not found in BO records; skipped. count={len(missing)}")
    
    if not keys_to_use:
        logger.warning("No matching parameters found for convergence plotting.")
        return
    
    # 分组（基于展示名判断 SEI/Geometry）
    sei_keys = [k for k in keys_to_use if "SEI" in display_name.get(k, k)]
    geom_keys = [k for k in keys_to_use if "SEI" not in display_name.get(k, k)]

    def _plot_group(keys, group_name, title_desc):
        if not keys:
            return

        n_params = len(keys)
        n_cols = 3
        # 即使只有一个参数，也要保证是 grid 形式
        n_rows = math.ceil(n_params / n_cols)
        
        # 3. 绘图
        try:
            plt.switch_backend('Agg')  # 使用非交互式后端
        except Exception:
            pass
        
        fig, axes = plt.subplots(n_rows, n_cols, figsize=(6 * n_cols, 4 * n_rows))
        
        # 统一 axes 为 list
        if n_params == 1:
            axes = [axes]
        elif isinstance(axes, np.ndarray):
            axes = axes.flatten()
        
        title_suffix = f" - {suffix}" if suffix else ""
        fig.suptitle(f"Baseline {title_desc} Converg. (ID: {test_id}){title_suffix}", fontsize=18)

        for i, param_name in enumerate(keys):
            if i >= len(axes): break
            ax = axes[i]
            show_name = display_name.get(param_name, param_name)
            
            # 提取该参数的这一轮次的所有值
            plot_y = []
            for h in history_params:
                # 如果某次没有该参数，用 None 填充或者取上一次的值？这里只有一种情况就是一直有
                val = h.get(param_name)
                plot_y.append(val)
            
            # 绘制 Baseline 曲线
            valid_y = [y for y in plot_y if y is not None]
            valid_x = [r for r, y in zip(rounds, plot_y) if y is not None]
            
            if valid_y:
                ax.plot(valid_x, valid_y, marker='x', label='Baseline (BO)', color='#2196F3', alpha=0.8)
            
            # 绘制真值水平线
            if show_name in truth_params:
                truth_val = truth_params[show_name]
                ax.axhline(y=truth_val, color='#F44336', linestyle='--', label='Truth', linewidth=2)
                
                # 调整 Y 轴范围以包含真值和预测值
                all_vals = valid_y + [truth_val]
                if all_vals:
                    mn, mx = min(all_vals), max(all_vals)
                    margin = (mx - mn) * 0.2 if mx != mn else abs(mx) * 0.1
                    if margin == 0: margin = 0.1
                    ax.set_ylim(mn - margin, mx + margin)

            ax.set_title(show_name, fontsize=10) # 尽量用原始参数名
            ax.set_xlabel("Trial")
            ax.grid(True, alpha=0.3)
            if i == 0: ax.legend()
        
        # 隐藏多余的子图
        if isinstance(axes, (list, np.ndarray)):
            for j in range(i + 1, len(axes)):
                axes[j].axis('off')

        plt.tight_layout(rect=[0, 0.03, 1, 0.95])
        
        file_suffix = f"_{suffix}" if suffix else ""
        filename = f'baseline_trace_{group_name}{file_suffix}.png'
        
        convergence_plot_path = os.path.join(results_dir, 'plot', filename)
        os.makedirs(os.path.dirname(convergence_plot_path), exist_ok=True)
        try:
            plt.savefig(convergence_plot_path)
            logger.info(f"Baseline {group_name} convergence plot saved to {convergence_plot_path}")
        except Exception as e:
            logger.error(f"Failed to save plot {filename}: {e}")
        finally:
            plt.close(fig)

    # 分别绘制
    if geom_keys:
        _plot_group(geom_keys, "geometry", "Geometry")
    if sei_keys:
        _plot_group(sei_keys, "sei", "SEI")
