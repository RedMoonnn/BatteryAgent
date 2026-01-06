import time
import logging
import signal
import multiprocessing

import pybamm

logger = logging.getLogger(__name__)

_CASADI_SOLVER_ALLOWED_KWARGS = {
    "mode",
    "rtol",
    "atol",
    "root_method",
    "root_tol",
    "max_step_decrease_count",
    "dt_max",
    "extrap_tol",
    "on_extrapolation",
    "extra_options_setup",
    "extra_options_call",
    "return_solution_if_failed_early",
    "perturb_algebraic_initial_conditions",
    "integrators_maxcount",
}


def _build_solver_from_pybamm_configs(pybamm_configs):
    """
    Build a CasadiSolver from pybamm config dict.
    Accepts either:
    - SOLVER: {mode: ..., dt_max: ..., extra_options_setup: {...}, ...}
    - SOLVER: {kwargs: {...}}
    """
    solver_cfg = None
    if isinstance(pybamm_configs, dict):
        solver_cfg = pybamm_configs.get("SOLVER")

    if isinstance(solver_cfg, dict) and isinstance(solver_cfg.get("kwargs"), dict):
        solver_cfg = solver_cfg["kwargs"]

    if isinstance(solver_cfg, dict):
        kwargs = {k: v for k, v in solver_cfg.items() if k in _CASADI_SOLVER_ALLOWED_KWARGS and v is not None}
        return pybamm.CasadiSolver(**kwargs)

    return pybamm.CasadiSolver(mode="safe", dt_max=60)


def build_simulation(
    configs,
    parameters: dict = None,
    fixed_parameters: dict = None,
):
    """构建一个新的Simulation对象"""
    pybamm_configs = configs.get("pybamm")
    # NOTE(配置字段用法说明)
    # - 上层消费/加工：SINGLE_CYCLE + exp.EXP_CYCLES -> EXPERIMENT
    # - 透传到 solver：SOLVER -> CasadiSolver(**kwargs)（见 _build_solver_from_pybamm_configs）
    # - 透传到模型：MODEL_NAME / MODEL_OPTIONS / DEFAULT_PARAMS_SET

    SINGLE_CYCLE = tuple(pybamm_configs["SINGLE_CYCLE"])
    EXPERIMENT = [SINGLE_CYCLE] * configs.get("exp.EXP_CYCLES")

    model_type = pybamm_configs["MODEL_NAME"]
    MODEL_OPTIONS = pybamm_configs["MODEL_OPTIONS"]

    # 1.选择模型
    if model_type.upper() == "DFN":
        model = pybamm.lithium_ion.DFN(options=MODEL_OPTIONS)
    else:
        model = pybamm.lithium_ion.SPMe(options=MODEL_OPTIONS)
    logger.info("Battery model selected successfully.")

    # 2.基础参数集
    param = pybamm.ParameterValues(pybamm_configs["DEFAULT_PARAMS_SET"])
    logger.info("Battery default parameters initialized successfully.")

    if fixed_parameters is not None:
        param.update(fixed_parameters, check_already_exists=False)

    # 3.更新参数
    param.update(parameters, check_already_exists=False)
    logger.info("Battery parameters updated successfully.")

    # 特殊情况
    params_Chen2020 = pybamm.ParameterValues('Chen2020')
    if pybamm_configs["DEFAULT_PARAMS_SET"] in ['Prada2013', 'ORegan2022']:
        append_params = {}
        for i in params_Chen2020:
            if i not in param:
                append_params[i] = params_Chen2020[i]
        param.update(append_params, check_already_exists=False)

    # 4.求解器
    solver = _build_solver_from_pybamm_configs(pybamm_configs)
    logger.info("Solver initialized successfully.")

    # 5.创建Simulation
    logger.info("Creating simulation...")
    logger.info(f"Model: {model}")
    logger.info(f"Parameter values: {param}")
    logger.info(f"Experiment: {EXPERIMENT}")
    logger.info(f"Solver: {solver}")
    sim = pybamm.Simulation(model=model,
                            parameter_values=param,
                            experiment=EXPERIMENT,
                            solver=solver)
    sim.track_cycles = True
    logger.info("Simulation created successfully.")

    return sim, param


# def solve_simulation(sim):
#     logger.info("Simulation solved successfully.")
#     try:
#         start_time = time.time()
#         sim.solve()
#         end_time = time.time()
#         return sim.solution, end_time - start_time
#     except Exception as e:
#         print(f"[Error] Solve failed: {e}")
#         return None, None


# def solve_simulation(sim, timeout=60):  # 默认1分钟超时

#     def timeout_handler(signum, frame):
#         raise TimeoutError(f"仿真执行超时（{timeout}秒）")

#     # 设置超时信号处理器
#     old_handler = signal.signal(signal.SIGALRM, timeout_handler)
#     signal.alarm(timeout)

#     try:
#         logger.info("Simulation solved successfully.")
#         start_time = time.time()
#         sim.solve()  # 这个调用会受到超时控制
#         end_time = time.time()
#         return sim.solution, end_time - start_time
#     except TimeoutError as e:
#         logger.error(f"[Timeout] {e}")
#         return None, None
#     except Exception as e:
#         logger.error(f"[Error] Solve failed: {e}")
#         return None, None
#     finally:
#         # 重要：取消超时并恢复原来的信号处理器
#         signal.alarm(0)
#         signal.signal(signal.SIGALRM, old_handler)


def _solve_worker(sim, result_queue):
    """子进程执行的任务"""
    try:
        start_time = time.time()
        sim.solve()
        end_time = time.time()
        result_queue.put((sim.solution, end_time - start_time, None))
    except Exception as e:
        result_queue.put((None, None, e))


def solve_simulation(sim, timeout=180):
    """
    执行 sim.solve()，超时则强制终止。
    :param sim: 模拟对象
    :param timeout: 超时时间（秒）
    :return: (solution, elapsed_time) 或 (None, None) 如果失败或超时
    """
    logger.info("Starting simulation...")

    result_queue = multiprocessing.Queue()
    process = multiprocessing.Process(target=_solve_worker,
                                      args=(sim, result_queue))
    process.start()

    process.join(timeout)  # 等待指定时间

    if process.is_alive():
        logger.warning(
            f"Simulation exceeded {timeout} seconds. Terminating...")
        process.terminate()
        process.join()
        return None, None

    # 从队列获取结果
    if not result_queue.empty():
        solution, elapsed_time, error = result_queue.get()
        if error:
            logger.error(f"[Error] Solve failed: {error}")
            return None, None
        logger.info("Simulation solved successfully.")
        return solution, elapsed_time
    else:
        logger.error("No result returned from simulation process.")
        return None, None
