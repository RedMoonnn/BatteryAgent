#!/bin/bash

# CMA_ES实验脚本 - 支持多种实验类型
# 根据配置文件中的experiment_type自动选择实验类型

echo "Starting Covariance Matrix Adaptation Evolution Strategy Experiment..."

# 设置工作目录
cd "$(dirname "$0")/.."

# 创建结果目录
mkdir -p results

# 运行CMA_ES（会根据配置文件中的experiment_type自动选择实验类型）
python cma_es/pipeline.py --config_dir configs

echo "CMA_ES experiment completed!"
echo "Check the results directory for output files."
echo ""
echo "Note: The experiment type is automatically determined from the configuration file."
echo "To change the experiment type, modify the 'experiment_type' field in configs/cma_es.yaml:"
echo "  - 'real_vs_sim': Real data vs Simulation (default)"
echo "  - 'sim_vs_sim': Simulation vs Simulation"
