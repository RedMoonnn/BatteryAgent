from utils.base import ConfigManager


class BOConfigManager(ConfigManager):

    def __init__(self, config_dir: str = "configs"):
        super().__init__(config_dir=config_dir)

    def get_pbounds_range(self):
        pbounds_range = {}
        for param, bounds in self.get("BO.pbounds").items():
            pbounds_range[param] = (bounds["min"], bounds["max"])

        # TODO: use the set method to save the pbounds_range
        # self.set("BO.pbounds_range", pbounds_range)

        return pbounds_range


def pbounds_to_ax_parameters(pbounds, scale_factor=1e10):
    converted_bounds = []
    name_mapping = {}  # 存储原始名称 -> Ax 使用的名称

    for name, (lower, upper) in pbounds.items():
        # 替换空格为 "_"，去掉括号和方括号
        cleaned_name = (name.replace(" ", "_").replace("[", "").replace(
            "]", "").replace("(", "").replace(")", ""))

        # 存储映射关系
        name_mapping[cleaned_name] = name

        # 检查 lower 和 upper 是否过小，并设置为一个合理的浮点数
        if lower <= 0:
            lower = 1e-20  # 设置为一个很小的浮点数
        if upper <= 0:
            upper = 1e-20  # 设置为一个很小的浮点数

        # 缩放后的范围
        scaled_low = lower * scale_factor
        scaled_high = upper * scale_factor

        if scaled_high < scaled_low:
            raise ValueError(
                f"Upper bound {scaled_high} must be greater than lower bound {scaled_low}."
            )
        if scaled_high - scaled_low < 1e-15:  # 检查范围是否过小
            raise ValueError(
                f"Parameter range ({scaled_high - scaled_low}) is too small. Consider reparameterizing."
            )

        # 仅当原始范围跨越 >=10 倍数量级时启用对数尺度
        use_log_scale = False
        try:
            if upper / lower >= 10:
                use_log_scale = True
        except Exception:
            use_log_scale = False

        param = {
            "name": cleaned_name,  # Ax 需要使用的名称（无空格）
            "type": "range",
            "bounds": [scaled_low, scaled_high],
            "value_type": "float",
            "log_scale": use_log_scale,
        }
        converted_bounds.append(param)

    return converted_bounds, name_mapping
