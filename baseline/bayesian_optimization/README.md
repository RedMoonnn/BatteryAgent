# Bayesian Optimization

## 概述

本模块实现了统一的贝叶斯优化框架，支持两种主要的实验类型：

1. **真实数据 vs 仿真数据** (`real_vs_sim`): 使用真实世界数据作为基准来标定仿真参数
2. **仿真数据 vs 仿真数据** (`sim_vs_sim`): 使用仿真数据作为基准来优化其他仿真参数

## 使用方法

```bash
# step 1
cd baseline/bayesian_optimization
# step 2
修改 baseline/bayesian_optimization/scripts/run_all_exp_simple.sh 中的相关配置设置，
主要有：
`python python scripts/update_configs_sim_sim.py --index $EXP_INDEX` 添加实验setting yaml文件的路径，或者统一修改需要执行的实验setting yaml文件名为`simulated_data_setting_single.yaml`
# step 3
bash scripts/run_all_exp_simple.sh
```
