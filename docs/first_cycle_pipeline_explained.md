# BatteryAgent 首圈拟合任务运行详解

本文档详细解释 `first_cycle_pipeline` 的运行过程，涵盖初始化、LLM 推理、PyBaMM 仿真及参数反演逻辑。

## 1. 启动命令解析

```bash
python battery_agent/pipeline.py \
  --pipeline_name first_cycle_pipeline \
  --test_id 1 \
  --yaml_path ./generate_simulated_data/output/simulated_data_setting_single_new_filtered.yaml
```

*   **入口程序**: `battery_agent/pipeline.py` (Controller)
*   **任务类型**: `first_cycle_pipeline` (针对电池第一圈充放电数据进行参数反演)
*   **测试ID**: `1` (对应 YAML 文件中的第 1 组“考题”)
*   **考题库**: 指定 YAML 文件路径，包含真实的电池参数（这是 Agent 需要猜的答案`y_true`）。

---

## 2. 运行日志逐行解析

### (1) 初始化与环境准备
```text
./generate_simulated_data/output/simulated_data_setting_single_new_filtered.yaml
{'charge_c_rate': 0.2, ... 'parameter_change': {'Negative particle radius [m]': 1.172e-05}}
```
*   **动作**: 程序读取 YAML，提取 Test ID 1 的配置。
*   **含义**: 这是**真实电池(Real Battery)**的参数。Agent 并不知道这个值，Agent 的初始参数是混乱的或默认的。Agent 的目标是通过多轮尝试，把参数调整得无限接近这个值 `1.172e-05`。

### (2) 仿真器警告
```text
/home/chy/.local/.../pybamm/simulation.py:120: UserWarning: The default solver...
```
*   **含义**: PyBaMM 提示默认求解器已变更。这是一个**无害警告**，不影响计算精度。

### (3) Round 1: 初始仿真与评估
```text
round_index 1
Means for each key:
Q_rmse: 0.0629...
Q_mape: 1.259...
```
*   **动作**: Agent 使用默认参数跑了一次仿真。
*   **结果**:
    *   **Q_mape (Capacity MAPE)**: 1.25%。说明初始猜测的容量和真实值差了 1.25%。
    *   **V_mape (Voltage MAPE)**: 1.23%。电压曲线也不太重合。
*   **目的**: 建立基准线 (Baseline)。将这些误差数据喂给 LLM，告诉它“你看，现在的参数跑出来的效果不太行”。

### (4) LLM 思考与建议 (The Brain)
```text
[{'role': 'user', 'content': "I want to simulate a real battery... Please first describe the difference..."}]
```
*   **动作**: 构造 Prompt，包含：
    1.  **任务描述**: “我是个虚拟电池，参数如下...”
    2.  **当前误差**: “我的容量比真实值大，电压掉得慢...”
    3.  **化学知识**: “通常减小颗粒半径会...增大电极厚度会...”
*   **LLM 回复**: (你在日志里看到的 JSON)
    *   *Analysis*: 分析曲线差异（如“充电恒流阶段太长了，说明内阻偏小”）。
    *   *Strategy*: 制定调参策略（如“减小电极厚度”）。
    *   *Suggestion*: 生成 **20 组** 不同的参数组合供 Agent 尝试。
    ```json
    [
      {"Negative electrode thickness [m]": 8.42e-05, ...},
      {"Negative electrode porosity": 0.26, ...},
      ...
    ]
    ```
    *   **为什么是 20 组？**: 类似于“粒子群优化”或“随机搜索”，一次性生成多个候选解并行尝试，提高命中率。

### (5) 批量仿真验证 (The Experiment)
```text
2%|▊ | 1/50 [00:23<19:22, 23.73s/it]
```
*   **动作**: 进度条开始走动。Agent 正在依次运行 LLM 建议的那 20 组参数。
*   **实时反馈**:
    ```text
    Means for each key:
    Q_rmse: 0.0030... (这里误差很小！)
    Q_mape: 0.060...  (容量误差只有 0.06%！)
    ```
    
    ```text
    Means for each key:
    Q_rmse: 0.0387... (这里误差较大)
    Q_mape: 0.775...
    ```
*   **过程**:
    *   Agent 就像一个不知疲倦的实验员，挨个测试 LLM 的建议。
    *   有些建议效果极好（MAPE < 0.1%），说明猜对了方向。
    *   有些建议效果一般。

---

## 3. 下一步去向

1.  **选优**: 一旦这 20 组跑完，Agent 会找出**误差最小**的那一组参数。
2.  **迭代**: 
    *   如果误差已经足够小，任务结束，输出最终参数。
    *   如果还不够好，将这组最优参数作为新的起点，进入 **Round 2**，再次询问 LLM：“我现在调整到这里了，还有点差距，下一步怎么办？”。

## 4. 核心文件对应关系

*   **输入**: `simulated_data_setting_single_new_filtered.yaml` (考题)
*   **大脑**: `utils/llm.py` (负责把这里看到的误差变成 Prompt 发给 Gemini)
*   **手脚**: `pybamm_runner.py` (负责运行仿真、计算 RMSE/MAPE 误差)
*   **输出**: 
    *   **`exp.log`**: 你在屏幕上看到的这些。
    *   **`plot/`**: 每一轮测试的电压/电流对比图。
