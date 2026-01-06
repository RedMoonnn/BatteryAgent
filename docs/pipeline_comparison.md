# BatteryAgent Pipeline 对比：首圈拟合 vs 老化预测

本文档详细对比了 BatteryAgent 中两个核心管线：`first_cycle_pipeline`（首圈拟合）和 `degradation_pipeline`（老化预测）的区别。虽然它们共享底层的仿真架构，但其科学目标、关注参数以及运行逻辑有着本质的不同。

## 1. 核心目标对比

| 特性 | **First Cycle Pipeline** (首圈) | **Degradation Pipeline** (老化) |
| :--- | :--- | :--- |
| **中文名称** | 首圈电压曲线拟合管线 | 电池老化/衰退预测管线 |
| **通俗比喻** | **“新电池体检”** | **“老电池算命”** |
| **核心任务** | 给定新电池的第 1 圈充放电数据，<br>反推内部的正负极物理化学属性。 | 给定电池循环数百圈后的衰退数据，<br>反推导致性能下降的副反应参数。 |
| **关键问题** | "这个电池是用什么材料做的？<br>颗粒多大？导电性如何？" | "这个电池能用多久？<br>它是怎么坏的（SEI 膜增厚还是锂析出）？" |
| **拟合目标** | **电压-容量曲线 (V-Q Curve)**<br>关注曲线的形状、平台区长度、拐点位置。 | **容量保持率曲线 (Capacity Retention)**<br>关注容量随循环次数下降的趋势（斜率）。 |

## 2. 详细技术差异

### 2.1 搜索参数空间 (Search Space)

这是两者最根本的区别。Agent 会被引导去调整完全不同类型的参数。

#### First Cycle (热力学与动力学参数)
主要调整影响电池**瞬态性能**（功率、电压平台）的参数：
*   **颗粒半径 (Particle Radius)**: $R_s$ (影响锂离子扩散路径长度)
*   **扩散系数 (Diffusion Coefficient)**: $D_s$ (影响倍率性能)
*   **反应速率常数 (Reaction Rate)**: $k$ (影响电化学极化)
*   **初始锂浓度 (Initial Concentration)**: $c_s^0$ (影响开路电压 OCV)

#### Degradation (老化/副反应参数)
主要调整影响电池**长期寿命**的参数：
*   **SEI 反应速率 (SEI Kinetic Rate)**: $k_{SEI}$ (决定 SEI 膜生长快慢)
*   **SEI 电阻率 (SEI Resistivity)**: $\rho_{SEI}$ (决定内阻增加速度)
*   **初始 SEI 厚度 (Initial SEI Thickness)**: $\delta_{SEI}^0$
*   **锂析出参数 (Plating Parameters)**: 涉及不可逆的锂损失。

### 2.2 仿真与数据特性

| 维度 | First Cycle | Degradation |
| :--- | :--- | :--- |
| **仿真时长** | **极短**。通常只算 1-3 圈。<br>单次仿真约 1-10 秒。 | **较长**。通常需计算 100-500+ 圈。<br>单次仿真可能需 1-5 分钟。 |
| **数据采样** | **高频采样**。<br>详细记录单圈内每秒的电压电流变化。 | **稀疏采样 (Cycle-level)**。<br>通常只关注第 1, 50, 100 圈的“快照”数据。 |
| **Loss 计算** | **RMSE (均方根误差)**。<br>计算全时域电压曲线的偏差。 | **Error at Cycle**。<br>计算特定循环圈数下的容量偏差。 |

## 3. 代码实现逻辑差异

虽然两者在 `pipeline/` 目录下看起来结构相似，但在实际执行中存在隐性区别：

1.  **Prompt Engineering (提示词)**:
    *   在 `first_cycle` 模式下，Agent 接收到的 Prompt 会强调观察“电压平台的高度”和“曲线末端的过电势”。
    *   在 `degradation` 模式下（未来完善方向），Agent 接收到的 Prompt 会强调观察“容量衰减的拐点”和“库伦效率”。

2.  **初始设置 (Initialization)**:
    *   `first_cycle` 通常从标准文献参数（如 Chen2020）开始微调。
    *   `degradation` 需要先有一个较好的 `first_cycle` 参数作为基准，在此基础上开启副反应模型（Loss of Lithium Inventory, LLI）。

## 4. 何时使用哪个？

*   **场景 A**：你拿到了厂商的一款新电池，想建立它的仿真模型（Digital Twin），以便后续做 BMS 算法开发。
    *   👉 使用 **First Cycle Pipeline**。
*   **场景 B**：你的电池在跑了 500 圈后容量突然跳水，你想搞清楚是温度太高导致 SEI 膜破裂，还是充电太快导致析锂。
    *   👉 使用 **Degradation Pipeline**。

---
*注：当前代码库中，Degradation Pipeline 的部分逻辑复用了 First Cycle 的接口，在使用时请确保加载了正确的老化参数配置文件（如 `simulated_data_setting_SEI.yaml`）。*
