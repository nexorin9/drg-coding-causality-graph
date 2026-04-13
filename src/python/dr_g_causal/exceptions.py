"""自定义异常类。"""


class CausalGraphError(Exception):
    """因果图谱引擎基础异常。"""

    pass


class DataNotFoundError(CausalGraphError):
    """数据文件未找到或无法加载。"""

    pass


class InvalidCodeError(CausalGraphError):
    """编码格式无效或不在有效范围内。"""

    pass


class InvalidInputError(CausalGraphError):
    """输入参数校验失败。"""

    pass


class NetworkError(CausalGraphError):
    """网络或进程调用异常（CLI/API调用时）。"""

    pass
