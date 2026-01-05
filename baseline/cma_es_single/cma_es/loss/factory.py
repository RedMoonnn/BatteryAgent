from .total import TotalLoss
from .capacity import CapacityLoss
from .voltage import VoltageLoss
from .current import CurrentLoss


class LossFactory:
    """损失计算的工厂类"""

    @staticmethod
    def get_loss(loss_name: str):
        """根据损失名称获取损失计算类"""
        if loss_name == "total":
            return TotalLoss()
        if loss_name == "capacity":
            return CapacityLoss()
        if loss_name == "voltage":
            return VoltageLoss()
        if loss_name == "current":
            return CurrentLoss()
