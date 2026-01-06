import argparse
import logging
import os
import sys

# Add project root to sys.path
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import shutil
import time
from utils.exp import get_configs
from pipeline.degradation_pipeline import degradation_pipeline
from pipeline.first_cycle_pipeline import first_cycle_pipeline


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pipeline_name",
                        type=str,
                        default="first_cycle_pipeline")
    parser.add_argument("--multi_modal", type=bool, default=False)
    parser.add_argument("--test_id", type=int, default=None)
    parser.add_argument("--yaml_path", type=str, default=os.path.join(os.path.dirname(os.path.dirname(__file__)), "generate_simulated_data/output/simulated_data_setting_single_new_filtered.yaml"))
    return parser.parse_args()

import yaml
def read_yaml(yaml_file_path):
    with open(yaml_file_path, 'r') as yaml_file:
        data = yaml.safe_load(yaml_file)
    return data

def main():
    args = parse_args()
    print(args.yaml_path)
    # 读取 YAML 文件并获取特定设置
    settings = read_yaml(args.yaml_path)
    ori_settings = None
    if args.test_id and isinstance(args.test_id, int):
        ori_settings = settings[args.test_id]
        print(ori_settings)

    # # 检查是否之前运行过
    # # result_dir_path = '/data/Blob_WestJP/XXXX-1/Battery/batteryFM/BatteryAgent/exp_results_gpto3'
    # result_dir_path = '/data/Blob_WestJP/XXXX-1/Battery/batteryFM/BatteryAgent/exp_results_oss'
    # if 'multi' in args.yaml_path:
    #     result_path = os.path.join(result_dir_path, 'multi')
    # else:
    #     result_path = os.path.join(result_dir_path, 'single')
    # if os.path.exists(os.path.join(result_path, str(args.test_id))):
    #     # 跳过运行
    #     print(f'id {args.test_id} Already runned before! So skip...')
    #     return

    time_stamp = time.strftime("%Y%m%d_%H%M%S", time.localtime())
    RESULTS_DIR = get_configs(
        config_type="exp", config_name="RESULTS_DIR").format(id=args.test_id, time_stamp=time_stamp)
    os.makedirs(RESULTS_DIR, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        filename=os.path.join(RESULTS_DIR, 'exp.log'),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)

    # 备份除了__pycache__的代码到时间戳文件夹
    code_backup_path = os.path.join(RESULTS_DIR, "code")
    shutil.copytree(os.path.dirname(__file__),
                    code_backup_path,
                    ignore=shutil.ignore_patterns('__pycache__'))
    logger.info(f"[Backup] Code backed up to: {code_backup_path}")

    if args.pipeline_name == "degradation_pipeline":
        degradation_pipeline(RESULTS_DIR, time_stamp, ori_settings=ori_settings, yaml_path=args.yaml_path, test_id=args.test_id)

    
    elif args.pipeline_name == "first_cycle_pipeline":
        first_cycle_pipeline(RESULTS_DIR, time_stamp, multi_modal=args.multi_modal, ori_settings=ori_settings, yaml_path=args.yaml_path, test_id=args.test_id)

    else:
        raise ValueError(f"Invalid pipeline name: {args.pipeline_name}")


if __name__ == "__main__":
    main()


# python battery_agent/pipeline.py --pipeline_name first_cycle_pipeline --test_id 2
# python battery_agent/pipeline.py --pipeline_name first_cycle_pipeline --test_id 4  --yaml_path ./generate_simulated_data/output/simulated_data_setting_multi_new_filtered.yaml
# python battery_agent/pipeline.py --pipeline_name degradation_pipeline --test_id 1  --yaml_path ./generate_simulated_data/output/simulated_data_setting_SEI.yaml
