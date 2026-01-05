# BatteryAgent (电池智能体) 项目中文指南

本文件旨在帮助开发者（特别是软件工程背景）快速理解本项目的代码结构、运行流程及核心逻辑。

## 📂 项目代码结构解析

```
BatteryAgent-BF58/
├── battery_agent/                 # [核心] Agent 的主要代码逻辑
│   ├── configs/                   # 配置文件目录
│   │   └── exp.yaml               # 实验运行的全局配置（如结果输出路径、搜索轮数等）
│   ├── pipeline/                  # 业务流程控制
│   │   ├── first_cycle_pipeline.py # "首圈拟合"任务的流程逻辑
│   │   └── degradation_pipeline.py # "老化/寿命"任务的流程逻辑
│   ├── utils/                     # 工具模块
│   │   ├── llm.py                 # LLM 接口封装（生成 Prompt、调用 GPT/Claude 等）
│   │   ├── exp.py                 # 实验记录与文件操作工具
│   │   ├── data.py                # 数据处理工具
│   │   └── plot.py                # 绘图工具（画出电压/容量曲线供 Agent 观察）
│   ├── pipeline.py                # 单个任务的入口脚本（被 run_exp.py 调用）
│   ├── memory.py                  # Agent 的记忆模块（存储之前的尝试记录）
│   ├── params.py                  # 定义电池参数的物理意义和范围
│   ├── prompt.yaml                # [重要] 所有的 Prompt 模板都存在这里
│   └── pybamm_runner.py           # PyBaMM 仿真器的封装（Agent 的"执行手"）
│
├── generate_simulated_data/       # [造题] 用于生成测试数据的代码
│   ├── generate_params.py         # 随机生成不同的电池内部参数组合
│   └── output/                    # 存放生成好的“考题”（YAML 格式）
│
├── baseline/                      # 基准算法（用于对比效果，如随机搜索、贝叶斯优化）
├── script/                        # 辅助脚本
├── run_exp.py                     # [入口] 批量运行实验的主程序
└── requirements.txt               # Python 依赖列表
```

### 核心模块交互流程 (逻辑视图)

1.  **入口 (`run_exp.py`)**: 读取实验配置，根据并发数启动多个 `battery_agent/pipeline.py` 进程。
2.  **流程控制 (`pipeline.py`)**: 
    - 初始化环境。
    - 根据任务类型（首圈或老化）加载对应的 Pipeline 逻辑。
3.  **智能体循环 (`pipeline/xxx_pipeline.py`)**:
    - **Step 1 观察**: 调用 `pybamm_runner.py` 跑一次仿真，得到当前参数下的曲线。
    - **Step 2 感知**: 调用 `utils/plot.py` 画图，对比“真实数据”和“当前仿真数据”，计算误差。
    - **Step 3 思考**: 将曲线差异、历史记录填入 `prompt.yaml` 的模板，发送给 LLM (`utils/llm.py`)。
    - **Step 4 决策**: LLM 返回建议修改的参数（如“减小颗粒半径”）。
    - **Step 5 执行**: 更新参数，进入下一轮循环。

---

## 🚀 快速开始 (Quick Start)

### 1. 环境安装
你已经创建了名为 `battery_agent` 的 conda 环境。接下来请安装依赖：

```bash
# 激活环境
conda activate battery_agent

# 安装基本依赖
pip install -r requirements.txt

# [注意] 原项目中 requirements.txt 注释了 openai，需手动安装
pip install openai
```

### 2. 这个项目怎么跑？

由于代码中的配置文件默认使用绝对路径（适用于原作者的服务器），在本地运行前通常需要修改配置。

**关键修改点**:
打开 `battery_agent/configs/exp.yaml`，将 `RESULTS_DIR` 修改为你的通过路径：
```yaml
# 修改前
RESULTS_DIR: "/data/Blob_WestJP/..."
# 修改后
RESULTS_DIR: "./exp_results/single/{id}/{time_stamp}"
```

**运行命令示例**:
```bash
# 进入项目根目录
cd /home/chy/dev/dp/BatteryAgent-BF58

# 运行一个单例测试 (Test ID: 1)
# 这里的 yaml_path 是“考题”文件，test_id 是考题中的第1题
python battery_agent/pipeline.py \
  --pipeline_name first_cycle_pipeline \
  --test_id 1 \
  --yaml_path ./generate_simulated_data/output/simulated_data_setting_single_new_filtered.yaml
```

---

## 📖 论文核心内容与参数说明 (README 翻译)

### 1. 任务背景
本项目的目标是解决电池研发中的 **"反向参数估计" (Inverse Parameter Estimation)** 问题。
简单来说：**已知电池表现（电压曲线），反推电池内部长什么样（参数）**。

### 2. 实验数据生成 (Data Generation)
作者使用 DFN 模型生成了大量仿真数据作为“真实答案”，用来测试 Agent 能否猜对。

#### (A) 单参数变化测试集
只改变电池的一个属性，看 Agent 能否识别。
*   **测试范围**:
    *   **Particle radius (颗粒半径)**: 影响锂离子扩散速度。半径越大，倍率性能越差（充电慢）。
    *   **Electrode thickness (电极厚度)**: 影响总容量。越厚容量越大，但离子传输距离变长。
    *   **Porosity (孔隙率)**: 影响电解液的渗透。
*   **筛选**: 从大量组合中筛选出 100 个有效样本用于测试。

#### (B) 多参数组合测试集
同时改变多个参数，模拟真实的电池设计场景。
*   **典型场景**:
    *   **Max-power (高功率型)**: 小颗粒 + 薄电极（快充快放）。
    *   **Energy-leaning (高能量型)**: 大颗粒 + 厚电极（存得多，跑得慢）。
    *   **Ionic-bottleneck (离子传输瓶颈)**: 低孔隙率 + 高扭曲度（路不好走）。

#### (C) 老化参数测试集 (SEI)
专注于电池随着使用时间的推移，健康度下降的原因。
*   **LLI (Lithium Inventory Loss)**: 锂离子的库存被消耗了（SEI 膜生长）。
*   **Impedance Rise (阻抗增加)**: 电池内阻变大，发热增加。

### 3. Agent 工作流
1.  **Search (搜索)**: 类似于二分查找或梯度下降，Agent 在参数空间中寻找最优解。
2.  **Reasoning (推理)**: Agent 不仅仅是瞎猜，而是根据化学原理（Prompt 中的 Knowledge）来推断。例如：“电压下降过快 -> 说明内阻大 -> 可能是膜太厚或颗粒太大”。

---

## 📚 常见术语表 (给非化工专业)

| 术语 | 英文 | 解释 | 软件工程类比 |
| :--- | :--- | :--- | :--- |
| **PyBaMM** | Python Battery Mathematical Modelling | 电池仿真引擎 | 编译运行代码的 **编译器/解释器** |
| **DFN** | Doyle-Fuller-Newman Model | 经典的电化学模型 | 具体的 **核心算法** |
| **C-rate** | Charge/Discharge Rate | 充放电倍率 (1C=1小时充满) | 系统的 **负载压力 (Load)** |
| **OCV** | Open Circuit Voltage | 开路电压 (静置时的电压) | 系统的 **静态状态 (State)** |
| **SEI** | Solid Electrolyte Interphase | 固体电解质界面膜 | 系统长期运行产生的 **垃圾/日志文件**，会阻碍性能 |
| **Inverse Problem** | - | 反向问题 | **Debug/故障定位** (看现象猜Bug) |
