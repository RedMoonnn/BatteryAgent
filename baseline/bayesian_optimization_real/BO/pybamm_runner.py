import time
import logging
import signal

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
    param.update(
        {
            "Nominal cell capacity [A.h]":
            configs.get("BO.battery.nominal_capacity")
        },
        check_already_exists=False)
    logger.info("Battery nominal capacity updated successfully.")

    # 特殊情况
    params_Chen2020 = pybamm.ParameterValues('Chen2020')
    if pybamm_configs["DEFAULT_PARAMS_SET"] in ['Prada2013', 'ORegan2022']:
        append_params = {}
        for i in params_Chen2020:
            if i not in param:
                append_params[i] = params_Chen2020[i]
        param.update(append_params, check_already_exists=False)

    # 4.求解器（更保守的步长上限以避免 mxstep 问题）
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

import pickle
from multiprocessing import Process, Queue
from concurrent.futures import ThreadPoolExecutor, TimeoutError


def _worker(sim, q):
    """子进程执行任务"""
    try:
        start_time = time.time()
        sim.solve()
        end_time = time.time()
        q.put((sim.solution, end_time - start_time))
    except Exception as e:
        logger.error(f"[Error] Solve failed in worker: {e}")
        q.put((None, None))


def _can_pickle(obj):
    """检测对象是否可序列化"""
    try:
        pickle.dumps(obj)
        return True
    except Exception:
        return False


def solve_simulation(sim, timeout=300):
    """
    在任意进程中运行，提前完成立即返回，超时返回 (None, None)
    如果 sim 可序列化 -> 用进程（可强制终止）
    否则 -> 用线程（不能强制终止）
    """
    if _can_pickle(sim):
        # 用进程方式，可强制终止
        q = Queue()
        p = Process(target=_worker, args=(sim, q))
        p.start()
        p.join(timeout)

        if p.is_alive():
            logger.warning(f"Simulation timed out after {timeout} seconds.")
            p.terminate()
            p.join()
            return None, None

        if not q.empty():
            return q.get()
        else:
            return None, None
    else:
        # 用线程方式，不能强制终止
        def task():
            start_time = time.time()
            sim.solve()
            end_time = time.time()
            return sim.solution, end_time - start_time

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(task)
            try:
                return future.result(timeout=timeout)
            except TimeoutError:
                logger.warning(
                    f"Simulation timed out after {timeout} seconds.")
                return None, None
            except Exception as e:
                logger.error(f"[Error] Solve failed: {e}")
                return None, None
