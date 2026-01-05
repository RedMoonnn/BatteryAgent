# 使用指南 / User Guide

本对应文档详细说明了如何运行 **BatteryAgent (基于 LLM)** 和 **Baseline (基于贝叶斯优化)** 实验。

---

## 1. 运行 BatteryAgent (LLM Agent)

BatteryAgent 是本项目的核心，使用大语言模型（如 Claude, GPT-4）进行电池参数的反向推演。

### 1.1 准备工作
- 确保已安装依赖环境 (`pip install -r requirements.txt`).
- 确保已配置 OpenAI/Claude API Key。
- 确认 `battery_agent/configs/exp.yaml` 中的 `RESULTS_DIR` 设置为你想要保存结果的路径。

### 1.2 运行单个实验 (Debugging)
使用 `first_cycle_pipeline` 运行单个测试用例。

```bash
# 在项目根目录下执行
# 示例：运行 "generate_simulated_data" 生成的第 1 个测试题
python battery_agent/pipeline.py \
  --pipeline_name first_cycle_pipeline \
  --test_id 1 \
  --yaml_path ./generate_simulated_data/output/simulated_data_setting_single_new_filtered.yaml
```

**参数说明**:
- `--pipeline_name`: 选择任务类型。
    - `first_cycle_pipeline`: 首圈拟合任务（主要任务）。
    - `degradation_pipeline`: 老化/寿命预测任务。
- `--test_id`: 测试用例的 ID（对应 yaml 文件中的 key，如 `1`）。
- `--yaml_path`: 测试用例配置文件路径（包含生成的“考题”）。

### 1.3 批量运行实验
使用 `run_exp.py` 可以并发运行多个实验。

```bash
# 同时运行 ID 为 1 到 10 的实验（自动调度）
python run_exp.py \
  --config ./generate_simulated_data/output/simulated_data_setting_single_new_filtered.yaml \
  --worker ./battery_agent/pipeline.py \
  --max-proc 4
```

---

## 2. 运行 Baseline (Bayesian Optimization)

Baseline 提供了传统的贝叶斯优化算法作为对比基准。Baseline 现在与 BatteryAgent 共享完全相同的物理仿真引擎 (PyBaMM)，以确保对比的公平性。

### 2.1 目录结构说明
Baseline 代码位于 `baseline/bayesian_optimization/`。
- `BO/`: 核心代码。
- `configs/`: 配置文件 (BO.yaml, exp.yaml, pybamm.yaml)。
- `scripts/`: 运行脚本。

### 2.2 运行方式

**Step 1: 进入 Baseline 目录**
```bash
cd baseline/bayesian_optimization
```

**Step 2: 运行贝叶斯优化**
直接运行 `BO/pipeline.py`。请确保 `PYTHONPATH` 包含项目根目录，或者依赖脚本中已有的路径处理。

```bash
# 推荐：使用模块方式运行，确保路径解析正确（假设在 baseline/bayesian_optimization 目录下）
python BO/pipeline.py --config_dir ./configs
```

或者使用提供的脚本（需赋予执行权限）：
```bash
# 简单的运行脚本
./scripts/run_bo.sh
```

### 2.3 配置说明
修改 `baseline/bayesian_optimization/configs/exp.yaml` 可以调整实验类型：

- `EXPERIMENT_TYPE`:
    - `real_vs_sim`: 使用真实数据（或预生成的 ground truth）作为目标。
    - `sim_vs_sim`: 使用另一组仿真参数作为目标（用于造题测试）。

修改 `baseline/bayesian_optimization/configs/BO.yaml` 可以调整优化参数：
- `BO_search_trials`: 搜索多少轮（例如 20-50 轮）。

---

## 3. 结果查看

### 3.1 目录位置
所有实验结果（无论是 Agent 还是 Baseline）主要存放在 `configs/exp.yaml` 中指定的 `RESULTS_DIR`。

### 3.2 关键文件
每个实验 ID 下会生成一个以时间戳命名的文件夹，包含：

- **`plot/`**: 包含每次迭代的电压/电流对比图。查看这些图片是判断 Agent 效果最直观的方法。
- **`exp.log`**: 详细的运行日志。
- **`memory.jsonl`** (仅 Agent): 记录了 Agent 的思考过程和与 LLM 的对话历史。
- **`params.jsonl`**: 记录了每一轮搜索尝试的参数值。
- **`capacity.jsonl`**: 记录了容量误差的变化曲线。

### 3.3 结果分析
项目根目录下的 `exp_results/` (假设默认配置) 通常用于存放最终汇总数据。可以使用 `script/` 目录下的辅助脚本来收集和绘图。
