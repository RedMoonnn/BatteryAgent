# 朴素脚本
#!/bin/bash

# error=(65 98 224 226 231 233)
# EXP_SETTING_INDEX=(4 6 9 15 19 22 28 32 34 37 43 49 51 55 60 62 65 71 75 82 86 91 97 103 106 109 111 115 116 117 119 122 125 130 132 133 134 137 142 146 147 150 155 156 159 162 167 170 175 179 184 188 193 196 201 205 210 214 219 238 239 241 246 248 253 255 260 261 263 268 270 275 277 280 285 289 293 297 302 309 310 315 318 322 326 331 338 339 344 347 351 355 360 365 372)
EXP_SETTING_INDEX=()
# EXP_SETTING_INDEX=(86 91 97 98 103 106 109 111 115 116 117 119 122 125 130 132 133 134 137 142 146 147 150 155 156 159 162 167 170 175 179 184 188 193 196 201 205 210 214 219)
# EXP_SETTING_INDEX=(137 142 146 147 150 155 156 159 162 167 170 175 179 184 188 193 196 201 205 210 214 219)
# EXP_SETTING_INDEX=(132 133 134)

# 循环从1到890
# for EXP_INDEX in {1..100}; do

for EXP_INDEX in ${EXP_SETTING_INDEX[@]}; do
    echo "Running experiment for EXP_INDEX=[$EXP_INDEX]"  # 可选：打印当前索引，便于调试
    
    # 更新配置
    python scripts/update_configs_sim_sim.py --index $EXP_INDEX --setting_file "../../generate_simulated_data/output/simulated_data_setting_multi_new_filtered.yaml"
    echo "python scripts/update_configs_sim_sim.py --index $EXP_INDEX --setting_file "
    
    # 运行实验
    bash scripts/run_sim_vs_sim_experiment.sh
    
    # 可选：添加延迟或检查，避免资源过载
    # sleep 1  # 例如，暂停1秒
done

echo "All experiments completed! 🎉"

# 时限脚本
# #!/usr/bin/env bash
# set -euo pipefail

# # 壁钟时间上限
# TIME_LIMIT="30m"   # 30 分钟
# # 当 TIME_LIMIT 到时先发 SIGTERM，再等 30s 若仍未退出则发 SIGKILL
# GRACE_PERIOD="30s" # 可按需调整

# for EXP_INDEX in {1..100}; do
#     echo "Running experiment for EXP_INDEX=[$EXP_INDEX]"

#     # 更新配置
#     python scripts/update_configs_sim_sim.py --index "$EXP_INDEX"

#     # 给实验脚本加 30 分钟的执行上限
#     #   -k $GRACE_PERIOD  : 超时后先发 SIGTERM，若 $GRACE_PERIOD 后还存活则 SIGKILL
#     #   --preserve-status : 若脚本在时限内正常结束，则保留其退出码
#     timeout --preserve-status -k "$GRACE_PERIOD" "$TIME_LIMIT" \
#             bash scripts/run_sim_vs_sim_experiment.sh

#     # 如需防止资源过载可再加 sleep
#     # sleep 1
# done

# echo "All experiments completed! 🎉"

# batch脚本
# #!/usr/bin/env bash
# set -euo pipefail
# set -m                        # 开启 job control，使脚本成为自己的进程组组长

# ########################################################
# # 参数
# ########################################################
# TIME_LIMIT="60m"              # 每个实验的墙钟时间
# GRACE_PERIOD="30s"            # 超时后再等多少秒发 SIGKILL
# BATCH_SIZE=5                 # 同时并行的实验数
# SLEEP_GAP=5                   # 同一批中相邻任务的启动间隔

# ########################################################
# # 捕获中断信号并清理整组进程
# ########################################################
# cleanup() {
#     echo ">>> Caught interrupt, terminating the whole batch ..."

#     # 取消后续同类 trap，避免递归
#     trap - INT TERM

#     # 给整个进程组（负号 $$ 即 pgid）发 SIGTERM
#     kill -TERM -$$ 2>/dev/null || true
#     sleep 5                  # 给子进程一点优雅退出时间(可调)

#     # 若仍有遗留，发 SIGKILL
#     kill -KILL -$$ 2>/dev/null || true
# }
# trap cleanup INT TERM         # Ctrl-C(SIGIN​T) 或 kill -TERM 时触发

# ########################################################
# # 单个实验：更新配置 + timeout 限时运行
# ########################################################
# run_one() {
#     local EXP_INDEX="$1"

#     echo "Running experiment for EXP_INDEX=[${EXP_INDEX}]"

#     # 1. 生成或更新配置
#     python scripts/update_configs_sim_sim.py --index "${EXP_INDEX}"

#     # 2. 带时间限制地运行实验脚本
#     timeout --preserve-status -k "${GRACE_PERIOD}" "${TIME_LIMIT}" \
#             bash scripts/run_sim_vs_sim_experiment.sh
# }

# export -f run_one
# export TIME_LIMIT GRACE_PERIOD   # 让子 shell 也能读到

# ########################################################
# # 主循环：分批并发
# ########################################################
# for EXP_INDEX in {1..100}; do
#     run_one "${EXP_INDEX}" &     # 后台启动
#     sleep "${SLEEP_GAP}"

#     # 若并行任务数达到 BATCH_SIZE，则等待这一批全部结束
#     if (( $(jobs -r | wc -l) >= BATCH_SIZE )); then
#         wait                     # 阻塞直至当前批次全部完成
#     fi
# done

# wait                             # 收尾，等待最后一批

# echo "All experiments completed! 🎉"
