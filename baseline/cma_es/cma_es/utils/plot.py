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
