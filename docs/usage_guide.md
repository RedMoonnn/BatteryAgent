# 使用指南 / User Guide

本对应文档详细深入地说明了如何运行 **BatteryAgent (基于 LLM)** 和 **Baseline (基于贝叶斯优化)** 实验。文档包含了详细的命令格式、参数解释、场景示例以及结果分析。

---

## 1. 核心模式：BatteryAgent (AI Agent)

BatteryAgent 是本项目的核心创新点，它使用大语言模型（如 Claude, GPT-4）模拟人类科学家，通过“观察数据 -> 提出假设 -> 实验验证”的循环进行电池参数的反向推演。

### 1.1 命令格式

所有命令均建议在**项目根目录**下执行。

基本语法：
```bash
python battery_agent/pipeline.py [参数选项]
```

### 1.2 参数详表 (Arguments)

| 参数名 | 类型 | 默认值 | 必填 | 详细描述 |
| :--- | :--- | :--- | :--- | :--- |
| `--pipeline_name` | `str` | `first_cycle_pipeline` | 否 | **任务类型选择**。<br>`first_cycle_pipeline`: 首圈电压曲线拟合任务（反推正负极材料参数）。<br>`degradation_pipeline`: 电池老化/寿命预测任务（反推 SEI 膜生长等衰退参数）。 |
| `--test_id` | `int` | `None` | 是 | **测试用例 ID**。<br>对应 YAML 配置文件中的数字键（例如 `1`, `2`）。每个 ID 代表一个具有特定“真值参数”的虚拟电池。 |
| `--yaml_path` | `str` | *(见下文)* | 否 | **题目配置文件路径**。<br>指向包含测试用例参数真值的 YAML 文件。<br>默认值: `./generate_simulated_data/output/simulated_data_setting_single_new_filtered.yaml` |
| `--multi_modal` | `bool` | `False` | 否 | **多模态开关**。<br>`True`: Agent 会同时接收电压曲线的图片和文本描述（更强）。<br>`False`: Agent 仅接收文本描述的数据特征。 |

### 1.3 常用命令组合示例

#### 场景 A: 快速上手 (Running First Cycle)
运行默认数据集（单模态/文本模式）的第 1 个测试案例。这是最基础的验证命令。
```bash
python battery_agent/pipeline.py --test_id 1
```

#### 场景 B: 使用不同的数据集 (Custom Dataset)
如果你生成了新的模拟数据（例如 `simulated_data_setting_multi_new_filtered.yaml`），需要指定路径。
```bash
python battery_agent/pipeline.py \
  --pipeline_name first_cycle_pipeline \
  --test_id 4 \
  --yaml_path ./generate_simulated_data/output/simulated_data_setting_multi_new_filtered.yaml
```

#### 场景 C: 开启“视觉”能力 (Multi-modal Mode)
让 BatteryAgent 像人一样“看”电压曲线图来进行分析。（需确保大模型支持视觉功能，如 GPT-4o 或 Claude 3.5 Sonnet）。
```bash
python battery_agent/pipeline.py \
  --test_id 2 \
  --multi_modal True
```

#### 场景 D: 运行老化预测任务 (Degradation Task)
针对电池衰退（SEI 膜生长、锂析出等）进行的参数辨识。注意这里通常需要指定对应的老化数据集。
```bash
python battery_agent/pipeline.py \
  --pipeline_name degradation_pipeline \
  --test_id 1 \
  --yaml_path ./generate_simulated_data/output/simulated_data_setting_SEI.yaml
```

### 1.4 结果输出解析 (Outputs)

运行后，程序会在配置文件（`battery_agent/configs/exp.yaml`）中指定的 `RESULTS_DIR` 下生成结果。默认结构如下：

```text
exp_results/
└── <Test_ID>_<Date>_<Time>/          # 单次实验的主目录
    ├── exp.log                        # [核心] 运行日志，包含 Agent 的思考过程、搜索到的参数
    ├── memory.jsonl                   # [核心] 记忆文件，记录了所有的 Prompt 和 LLM 的回复
    ├── params.jsonl                   # 参数记录，每一行是 Agent 在某一轮尝试的参数数值
    ├── capacity.jsonl                 # 误差记录，每一轮的容量误差变化
    ├── code/                          # 代码备份，复现用
    └── plot/                          # [可视化] 过程图表
        ├── round_1_sub_0.png          # 第 1 轮仿真 vs 真实曲线对比图
        ├── round_2_sub_0.png          # 第 2 轮...
        └── ...
```

**如何判断效果？**
1.  **看图 (`plot/`)**: 也就是看 `round_X.png`。随着轮数增加，红线（仿真）应该逐渐与黑线（真实）重合。
2.  **看日志 (`exp.log`)**: 搜索 "Simulated capacity" 或 "Loss"，数值越小越好。

---

## 2. 基准对比：Baseline (贝叶斯优化)

Baseline 提供了传统的数学优化方法（Bayesian Optimization）作为对比。**注意：Baseline 的运行方式与 Agent 不同，它不通过命令行传参来选择题目，而是依赖修改配置文件。**

### 2.1 准备工作
Baseline 代码位于 `baseline/bayesian_optimization/`。在运行前，请确保你已经安装了 `ax-platform` 库。

### 2.2 运行步骤

#### 第一步：修改配置文件
打开 `baseline/bayesian_optimization/configs/exp.yaml`。
你需要修改 `SIM_VS_SIM` 字段来指定你想跑哪个题目：

```yaml
# baseline/bayesian_optimization/configs/exp.yaml

EXPERIMENT_TYPE: sim_vs_sim  # 确保这里是 sim_vs_sim (仿真对仿真)

SIM_VS_SIM:
  # [重要] 这里填入包含题目的 yaml 文件的绝对路径！
  baseline_sim_config: /home/user/project/BatteryAgent/generate_simulated_data/output/simulated_data_setting_single_new_filtered.yaml
  
  # [重要] 这里填入你想测试的题目 ID (与 Agent 的 --test_id 对应)
  baseline_sim_id: 1 
```

**提示**：Baseline 对路径非常敏感，强烈建议在 `baseline_sim_config` 中填写**绝对路径**以避免“FileNotFound”错误。

#### 第二步：调整搜索力度 (可选)
打开 `baseline/bayesian_optimization/configs/BO.yaml`：
- `BO_search_trials`: 搜索多少轮。默认 50 轮。如果你想快速看结果，可以改为 5 或 10。

#### 第三步：执行命令
在该目录下运行：

```bash
# 1. 进入目录
cd baseline/bayesian_optimization

# 2. 运行优化管线
# 必须指定 --config_dir，通常就是当前目录下的 ./configs
python BO/pipeline.py --config_dir ./configs
```

### 2.3 结果输出解析

Baseline 的结果通常保存在 `baseline/bayesian_optimization/amlt_results/` (或 `exp.yaml` 中配置的其他路径) 下。

```text
amlt_results/
└── <Timestamp>/                       # 实验目录
    ├── bo_sim_vs_sim_records.jsonl    # [核心] 记录每一轮的 Loss、参数、耗时
    ├── best_parameters_sim_vs_sim.json # [结果] 最终找到的最优参数组合
    ├── ax_client_saved.json           # BO 优化器的状态文件
    └── exp.log                        # 运行日志
```

**如何对比 Agent 和 Baseline?**
1.  找到同一个 Test ID。
2.  查看 Agent 的 `params.jsonl` 中最后几轮的 Loss (或 RMSE)。
3.  查看 Baseline 的 `best_parameters_sim_vs_sim.json` 中的 `best_total_loss`。
4.  比较两者达到相同 Loss 所需的**轮数 (Search Rounds)**。Agent 通常能用更少的轮数达到相近的效果。

---

## 3. 实战案例详解：案例 ID 4

本节将手把手带你以 **ID 4** 为例，分别运行 **BatteryAgent** 和 **Baseline**，并观察它们能否成功推导出该电池的真实参数。

**案例 ID 4 的背景信息 (真值)**:
> 这是一组基于 Chen2020 体系的电池，在 0.2C 充放电倍率下运行。你需要反推以下参数：
> *   负极孔隙率: 0.31
> *   负极厚度: 93.72 µm
> *   正极孔隙率: 0.395
> *   ... (详见 yaml 文件)

### 3.1 方法一：使用 BatteryAgent (AI)

**命令**:
```bash
# 1. 确保在项目根目录
cd /home/chy/dev/dp/BatteryAgent-BF58

# 2. 运行命令 (指定 test_id 为 4)
python battery_agent/pipeline.py \
  --pipeline_name first_cycle_pipeline \
  --test_id 4 \
  --yaml_path ./generate_simulated_data/output/simulated_data_setting_multi_new_filtered.yaml
```

**预期结果**:
运行开始后，你会在终端看到 Agent 开始思考：
1.  它会先用默认参数跑一次仿真。
2.  它会发现：“电压偏低，可能是电极太厚了”。
3.  它会尝试修改 `Negative electrode porosity` 和 `thickness`。
4.  大概运行 5-10 轮后，你可以去 `exp_results/` 下查看 `plot/` 里的图片，红线应该已经和黑线重合了。

### 3.2 方法二：使用 Baseline (贝叶斯优化)

**步骤 1: 修改配置文件**
编辑 `baseline/bayesian_optimization/configs/exp.yaml`，将其中的 `baseline_sim_id` 改为 `4`。

```yaml
EXPERIMENT_TYPE: sim_vs_sim
SIM_VS_SIM:
  # 确保路径指向同一份考题文件
  baseline_sim_config: /home/chy/dev/dp/BatteryAgent-BF58/generate_simulated_data/output/simulated_data_setting_multi_new_filtered.yaml
  # 修改这里为 4！
  baseline_sim_id: 4
```

**步骤 2: 运行优化**
```bash
cd baseline/bayesian_optimization
python BO/pipeline.py --config_dir ./configs
```

**预期结果**:
Baseline 也是一个“黑盒优化器”。它不会像 Agent 那样“思考”，而是会不知疲倦地尝试几十组成百上千组参数。
*   你需要等待大约 20-50 轮（取决于 `BO.yaml` 里的设置）。
*   最后去 `amlt_results` 里查看 `best_parameters_sim_vs_sim.json`，看看它找到的最优参数是不是接近 0.31 和 93.72 µm。

### 3.3 谁更强？
当你跑完这两个实验后，你可以做如下对比：
*   **精度**：谁猜出的数字更接近 0.31？
*   **效率**：Agent 可能在第 5 轮就猜到了 0.30，而 Baseline 可能在第 30 轮才摸索到 0.28。这体现了 AI “有知识”的优势。
