"""分组路径枚举探测引擎。

给定原始编码对 (original_codes, modified_codes)，遍历因果图谱找出分组路径差异，
提供 ExplanationGenerator 类生成人类可读的解释文本。
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from dr_g_causal.causal_graph_engine import (
    CausalGraphEngine,
    GroupingPath,
)

# Optional tqdm import for progress bar
try:
    from tqdm import tqdm
    HAS_TQDM = True
except ImportError:
    HAS_TQDM = False


# ============== 缓存管理器 ==============

class CacheManager:
    """查询结果缓存管理器。

    使用字典存储缓存，支持 TTL 过期和 LRU 淘汰。
    线程安全，支持并发访问。
    """

    def __init__(self, max_size: int = 10000, ttl_seconds: int = 3600):
        """初始化缓存管理器。

        Args:
            max_size: 最大缓存条目数
            ttl_seconds: 缓存过期时间（秒），默认 1 小时
        """
        self._cache: dict[str, tuple[Any, float]] = {}  # key -> (value, expire_time)
        self._max_size = max_size
        self._ttl_seconds = ttl_seconds
        self._lock = threading.RLock()
        self._hits = 0
        self._misses = 0
        self._evictions = 0

    def _make_key(self, original_codes: str, modified_codes: str, age: int, gender: str) -> str:
        """生成缓存键。

        Args:
            original_codes: 原始编码
            modified_codes: 修改后编码
            age: 年龄
            gender: 性别

        Returns:
            缓存键字符串
        """
        return f"{original_codes}|{modified_codes}|{age}|{gender}"

    def get(self, original_codes: str, modified_codes: str, age: int, gender: str) -> Any | None:
        """获取缓存值。

        Args:
            original_codes: 原始编码
            modified_codes: 修改后编码
            age: 年龄
            gender: 性别

        Returns:
            缓存值，如果不存在或已过期则返回 None
        """
        key = self._make_key(original_codes, modified_codes, age, gender)
        with self._lock:
            if key in self._cache:
                value, expire_time = self._cache[key]
                if time.time() < expire_time:
                    self._hits += 1
                    return value
                else:
                    # 已过期，删除
                    del self._cache[key]
            self._misses += 1
            return None

    def set(self, original_codes: str, modified_codes: str, age: int, gender: str, value: Any) -> None:
        """设置缓存值。

        Args:
            original_codes: 原始编码
            modified_codes: 修改后编码
            age: 年龄
            gender: 性别
            value: 缓存值
        """
        key = self._make_key(original_codes, modified_codes, age, gender)
        with self._lock:
            # 如果缓存已满，执行 LRU 淘汰
            if len(self._cache) >= self._max_size and key not in self._cache:
                # 删除最老的条目（任意一个）
                oldest_key = next(iter(self._cache))
                del self._cache[oldest_key]
                self._evictions += 1

            expire_time = time.time() + self._ttl_seconds
            self._cache[key] = (value, expire_time)

    def clear(self) -> int:
        """清空所有缓存。

        Returns:
            清空的缓存条目数量
        """
        with self._lock:
            count = len(self._cache)
            self._cache.clear()
            return count

    def size(self) -> int:
        """获取当前缓存大小。

        Returns:
            当前缓存条目数
        """
        with self._lock:
            return len(self._cache)

    def get_stats(self) -> dict[str, Any]:
        """获取缓存统计信息。

        Returns:
            包含 hits, misses, hit_rate, size, max_size, evictions 的字典
        """
        with self._lock:
            total = self._hits + self._misses
            hit_rate = self._hits / total if total > 0 else 0.0
            return {
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate": round(hit_rate, 4),
                "size": len(self._cache),
                "max_size": self._max_size,
                "evictions": self._evictions,
                "ttl_seconds": self._ttl_seconds,
            }

    def reset_stats(self) -> None:
        """重置命中/未命中统计（不清空缓存）。"""
        with self._lock:
            self._hits = 0
            self._misses = 0
            self._evictions = 0


# 全局缓存管理器实例
_global_cache: CacheManager | None = None


def get_cache_manager() -> CacheManager:
    """获取全局缓存管理器实例（单例）。"""
    global _global_cache
    if _global_cache is None:
        _global_cache = CacheManager(max_size=10000, ttl_seconds=3600)
    return _global_cache


def set_cache_manager(cache: CacheManager) -> None:
    """设置全局缓存管理器实例（用于测试）。"""
    global _global_cache
    _global_cache = cache


class ChangeType(Enum):
    """变更类型枚举。"""
    DRG_CHANGED = "drg_changed"      # DRG 分组结果发生变化
    ADRG_CHANGED = "adrg_changed"    # ADRG 发生变化
    PATH_CHANGED = "path_changed"    # 分组路径发生变化
    NO_CHANGE = "no_change"          # 无变化


class RiskLevel(Enum):
    """风险等级。"""
    HIGH = "high"     # 高风险
    MEDIUM = "medium" # 中风险
    LOW = "low"       # 低风险


@dataclass
class CodePair:
    """编码对。

    Attributes:
        original_codes: 原始编码（格式：主诊断,其他诊断;手术1,手术2）
        modified_codes: 修改后编码（格式：主诊断,其他诊断;手术1,手术2）
        change_type: 变更类型
    """
    original_codes: str
    modified_codes: str
    change_type: ChangeType = ChangeType.NO_CHANGE

    def to_dict(self) -> dict[str, Any]:
        return {
            "original_codes": self.original_codes,
            "modified_codes": self.modified_codes,
            "change_type": self.change_type.value,
        }


@dataclass
class LeverageCode:
    """高杠杆编码。

    Attributes:
        code: 编码
        code_type: 编码类型（diagnosis/procedure）
        change_type: 变更类型（added/removed/modified）
        impact_score: 影响分数（0.0 - 1.0）
        description: 描述
    """
    code: str
    code_type: str  # "diagnosis" or "procedure"
    change_type: str  # "added", "removed", "modified"
    impact_score: float  # 0.0 - 1.0
    description: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "code_type": self.code_type,
            "change_type": self.change_type,
            "impact_score": self.impact_score,
            "description": self.description,
        }


@dataclass
class PathDiff:
    """路径差异。

    Attributes:
        drg_changed: DRG 是否变化
        mdc_changed: MDC 是否变化
        adrg_changed: ADRG 是否变化
        condition_changes: 条件变化列表
    """
    drg_changed: bool = False
    mdc_changed: bool = False
    adrg_changed: bool = False
    condition_changes: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "drg_changed": self.drg_changed,
            "mdc_changed": self.mdc_changed,
            "adrg_changed": self.adrg_changed,
            "condition_changes": self.condition_changes,
        }


@dataclass
class ChangeDetectionResult:
    """编码变更检测结果。

    Attributes:
        original_path: 原始分组路径
        modified_path: 修改后分组路径
        path_diff: 路径差异
        leverage_codes: 高杠杆编码列表
        change_type: 变更类型
        changed: 是否发生变化
    """
    original_path: GroupingPath | None
    modified_path: GroupingPath | None
    path_diff: PathDiff | None
    leverage_codes: list[LeverageCode] = field(default_factory=list)
    change_type: ChangeType = ChangeType.NO_CHANGE
    changed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "original_path": self.original_path.to_dict() if self.original_path else None,
            "modified_path": self.modified_path.to_dict() if self.modified_path else None,
            "path_diff": self.path_diff.to_dict() if self.path_diff else None,
            "leverage_codes": [lc.to_dict() for lc in self.leverage_codes],
            "change_type": self.change_type.value,
            "changed": self.changed,
        }


class EnumerationEngine:
    """分组路径枚举探测引擎。

    给定原始编码对 (original_codes, modified_codes)，遍历因果图谱找出分组路径差异。
    支持查询结果缓存，提高批量处理性能。
    """

    def __init__(self, causal_engine: CausalGraphEngine, use_cache: bool = True):
        """初始化枚举引擎。

        Args:
            causal_engine: 因果图谱引擎实例
            use_cache: 是否启用缓存（默认 True）
        """
        self.causal_engine = causal_engine
        self.use_cache = use_cache
        self._cache = get_cache_manager()

    def detect_change(
        self,
        original_codes: str,
        modified_codes: str,
        age: int = 0,
        gender: str = "",
    ) -> ChangeDetectionResult:
        """检测编码变更对分组结果的影响。

        Args:
            original_codes: 原始编码（格式：主诊断,其他诊断;手术1,手术2）
            modified_codes: 修改后编码（格式：主诊断,其他诊断;手术1,手术2）
            age: 年龄
            gender: 性别

        Returns:
            ChangeDetectionResult: 变更检测结果
        """
        # 先检查缓存
        if self.use_cache:
            cached_result = self._cache.get(original_codes, modified_codes, age, gender)
            if cached_result is not None:
                return cached_result

        # 执行检测
        result = self._detect_change_impl(original_codes, modified_codes, age, gender)

        # 存入缓存
        if self.use_cache:
            self._cache.set(original_codes, modified_codes, age, gender, result)

        return result

    def _detect_change_impl(
        self,
        original_codes: str,
        modified_codes: str,
        age: int = 0,
        gender: str = "",
    ) -> ChangeDetectionResult:
        """检测编码变更对分组结果的影响（无缓存版本）。

        Args:
            original_codes: 原始编码（格式：主诊断,其他诊断;手术1,手术2）
            modified_codes: 修改后编码（格式：主诊断,其他诊断;手术1,手术2）
            age: 年龄
            gender: 性别

        Returns:
            ChangeDetectionResult: 变更检测结果
        """
        # 解析编码
        orig_diag, orig_proc = self._parse_codes(original_codes)
        mod_diag, mod_proc = self._parse_codes(modified_codes)

        # 枚举路径
        orig_paths = self.enumerate_paths(orig_diag, orig_proc, age, gender)
        mod_paths = self.enumerate_paths(mod_diag, mod_proc, age, gender)

        # 比较路径
        path_diff = self.compare_paths(orig_paths, mod_paths)

        # 获取原始路径和修改后路径
        original_path = orig_paths[0] if orig_paths else None
        modified_path = mod_paths[0] if mod_paths else None

        # 检查是否发生变化
        changed = False
        if original_path and modified_path:
            changed = original_path.final_drg != modified_path.final_drg
        elif original_path or modified_path:
            changed = True

        # 识别高杠杆编码
        leverage_codes = self._identify_leverage_codes(
            orig_diag, orig_proc, mod_diag, mod_proc,
            original_path, modified_path
        )

        # 确定变更类型
        change_type = self._determine_change_type(path_diff, changed)

        return ChangeDetectionResult(
            original_path=original_path,
            modified_path=modified_path,
            path_diff=path_diff,
            leverage_codes=leverage_codes,
            change_type=change_type,
            changed=changed,
        )

    def enumerate_paths(
        self,
        diagnosis_codes: list[str],
        procedure_codes: list[str],
        age: int = 0,
        gender: str = "",
    ) -> list[GroupingPath]:
        """枚举所有可能的分组路径。

        Args:
            diagnosis_codes: 诊断编码列表
            procedure_codes: 手术操作编码列表
            age: 年龄
            gender: 性别

        Returns:
            分组路径列表
        """
        return self.causal_engine.find_grouping_path(
            diagnosis_codes, procedure_codes, age, gender
        )

    def detect_change_batch(
        self,
        code_pairs: list[tuple[str, str]],
        ages: list[int] | None = None,
        genders: list[str] | None = None,
        progress_callback=None,
    ) -> list[ChangeDetectionResult]:
        """批量检测编码变更对分组结果的影响。

        Args:
            code_pairs: 编码对列表，每个元素为 (original_codes, modified_codes)
            ages: 年龄列表（可选，与 code_pairs 长度一致）
            genders: 性别列表（可选，与 code_pairs 长度一致）
            progress_callback: 进度回调函数，签名为 (current: int, total: int) -> None

        Returns:
            变更检测结果列表
        """
        results = []
        total = len(code_pairs)
        ages = ages or [0] * total
        genders = genders or [""] * total

        iterator = range(total)
        if HAS_TQDM and progress_callback is None:
            iterator = tqdm(iterator, total=total, desc="批量处理")

        for i in iterator:
            original_codes, modified_codes = code_pairs[i]
            age = ages[i] if i < len(ages) else 0
            gender = genders[i] if i < len(genders) else ""

            result = self.detect_change(original_codes, modified_codes, age, gender)
            results.append(result)

            if progress_callback:
                progress_callback(i + 1, total)

        return results

    def compare_paths(
        self,
        paths1: list[GroupingPath],
        paths2: list[GroupingPath],
    ) -> PathDiff | None:
        """比较两条分组路径的差异。

        Args:
            paths1: 第一组路径（通常是原始路径）
            paths2: 第二组路径（通常是修改后路径）

        Returns:
            PathDiff，如果无法比较则返回 None
        """
        if not paths1 and not paths2:
            return None

        path1 = paths1[0] if paths1 else None
        path2 = paths2[0] if paths2 else None

        if path1 is None and path2 is None:
            return None

        drg_changed = (
            (path1.final_drg if path1 else "") !=
            (path2.final_drg if path2 else "")
        )
        mdc_changed = False
        adrg_changed = False
        condition_changes = []

        if path1 and path2:
            # 检查 MDC 是否变化
            if path1.segments and path2.segments:
                mdc1 = path1.segments[0].from_node.code if path1.segments else ""
                mdc2 = path2.segments[0].from_node.code if path2.segments else ""
                mdc_changed = mdc1 != mdc2

                # 检查 ADRG 是否变化
                adrg1 = path1.segments[0].to_node.code if path1.segments else ""
                adrg2 = path2.segments[0].to_node.code if path2.segments else ""
                adrg_changed = adrg1 != adrg2

            # 检查条件变化
            min_len = min(len(path1.segments), len(path2.segments))
            for i in range(min_len):
                seg1 = path1.segments[i]
                seg2 = path2.segments[i]
                if seg1.edge.condition != seg2.edge.condition:
                    condition_changes.append({
                        "segment_from": seg1.from_node.code,
                        "segment_to": seg1.to_node.code,
                        "original_condition": seg1.edge.condition,
                        "modified_condition": seg2.edge.condition,
                    })

        return PathDiff(
            drg_changed=drg_changed,
            mdc_changed=mdc_changed,
            adrg_changed=adrg_changed,
            condition_changes=condition_changes,
        )

    def _parse_codes(self, codes_str: str) -> tuple[list[str], list[str]]:
        """解析编码字符串。

        Args:
            codes_str: 编码字符串（格式：主诊断,其他诊断;手术1,手术2）

        Returns:
            (诊断编码列表, 手术编码列表)
        """
        if not codes_str or not codes_str.strip():
            return [], []

        parts = codes_str.split(";")
        diagnosis_part = parts[0] if parts else ""
        procedure_part = parts[1] if len(parts) > 1 else ""

        diagnoses = [d.strip() for d in diagnosis_part.split(",") if d.strip()]
        procedures = [p.strip() for p in procedure_part.split(",") if p.strip()]

        return diagnoses, procedures

    def _identify_leverage_codes(
        self,
        orig_diag: list[str],
        orig_proc: list[str],
        mod_diag: list[str],
        mod_proc: list[str],
        orig_path: GroupingPath | None,
        mod_path: GroupingPath | None,
    ) -> list[LeverageCode]:
        """识别高杠杆编码。

        Args:
            orig_diag: 原始诊断编码列表
            orig_proc: 原始手术操作编码列表
            mod_diag: 修改后诊断编码列表
            mod_proc: 修改后手术操作编码列表
            orig_path: 原始分组路径
            mod_path: 修改后分组路径

        Returns:
            高杠杆编码列表
        """
        leverage_codes = []

        orig_diag_set = set(orig_diag)
        mod_diag_set = set(mod_diag)
        orig_proc_set = set(orig_proc)
        mod_proc_set = set(mod_proc)

        # 诊断编码变更
        added_diag = mod_diag_set - orig_diag_set
        removed_diag = orig_diag_set - mod_diag_set

        for code in added_diag:
            leverage_codes.append(LeverageCode(
                code=code,
                code_type="diagnosis",
                change_type="added",
                impact_score=0.8,
                description=f"新增诊断编码 {code}，可能导致分组路径变化",
            ))

        for code in removed_diag:
            leverage_codes.append(LeverageCode(
                code=code,
                code_type="diagnosis",
                change_type="removed",
                impact_score=0.8,
                description=f"删除诊断编码 {code}，可能导致分组路径变化",
            ))

        # 手术操作编码变更
        added_proc = mod_proc_set - orig_proc_set
        removed_proc = orig_proc_set - mod_proc_set

        for code in added_proc:
            leverage_codes.append(LeverageCode(
                code=code,
                code_type="procedure",
                change_type="added",
                impact_score=0.9,
                description=f"新增手术操作编码 {code}，可能导致分组路径显著变化",
            ))

        for code in removed_proc:
            leverage_codes.append(LeverageCode(
                code=code,
                code_type="procedure",
                change_type="removed",
                impact_score=0.9,
                description=f"删除手术操作编码 {code}，可能导致分组路径显著变化",
            ))

        return leverage_codes

    def _determine_change_type(
        self,
        path_diff: PathDiff | None,
        changed: bool,
    ) -> ChangeType:
        """确定变更类型。

        Args:
            path_diff: 路径差异
            changed: 是否发生变化

        Returns:
            变更类型
        """
        if not changed:
            return ChangeType.NO_CHANGE

        if path_diff is None:
            return ChangeType.PATH_CHANGED

        if path_diff.drg_changed:
            return ChangeType.DRG_CHANGED
        elif path_diff.adrg_changed:
            return ChangeType.ADRG_CHANGED
        else:
            return ChangeType.PATH_CHANGED


class ExplanationGenerator:
    """人类可读解释生成器。

    根据变更检测结果生成可读的解释文本。
    """

    def __init__(self, causal_engine: CausalGraphEngine | None = None):
        """初始化解释生成器。

        Args:
            causal_engine: 因果图谱引擎实例（用于获取更详细的描述）
        """
        self.causal_engine = causal_engine

    def generate(self, result: ChangeDetectionResult) -> str:
        """生成人类可读的解释文本。

        Args:
            result: 变更检测结果

        Returns:
            解释文本
        """
        if not result.changed:
            return self._generate_no_change_text(result)

        return self._generate_change_text(result)

    def _generate_no_change_text(self, result: ChangeDetectionResult) -> str:
        """生成无变更的解释文本。

        Args:
            result: 变更检测结果

        Returns:
            解释文本
        """
        lines = ["【分组结果无变化】", ""]
        lines.append("修改后的编码组合未导致 DRG 分组结果发生变化。")
        lines.append("")

        if result.original_path:
            lines.append(f"当前分组路径：{result.original_path.final_drg}")
            if result.original_path.segments:
                seg = result.original_path.segments[0]
                lines.append(
                    f"  {seg.from_node.description} -> {seg.to_node.description}"
                )

        lines.append("")
        lines.append("注：尽管编码有所调整，但这些变更不影响最终的 DRG 分组结果。")

        return "\n".join(lines)

    def _generate_change_text(self, result: ChangeDetectionResult) -> str:
        """生成有变更的解释文本。

        Args:
            result: 变更检测结果

        Returns:
            解释文本
        """
        lines = ["【分组结果发生变化】", ""]

        if result.path_diff:
            if result.path_diff.drg_changed:
                orig_drg = (
                    result.original_path.final_drg
                    if result.original_path else "N/A"
                )
                mod_drg = (
                    result.modified_path.final_drg
                    if result.modified_path else "N/A"
                )
                lines.append(
                    f"DRG 分组已变更：{orig_drg} -> {mod_drg}"
                )
            elif result.path_diff.adrg_changed:
                lines.append("ADRG 分组发生变化。")

            if result.path_diff.mdc_changed:
                lines.append("主要诊断大类（MDC）发生变化。")

        if result.leverage_codes:
            lines.append("")
            lines.append("高杠杆编码（导致分组变化的编码）：")
            for lc in result.leverage_codes:
                type_str = "诊断" if lc.code_type == "diagnosis" else "手术"
                change_str = {
                    "added": "新增",
                    "removed": "删除",
                    "modified": "修改",
                }.get(lc.change_type, lc.change_type)
                lines.append(
                    f"  - [{type_str}] {lc.code} ({change_str}): {lc.description}"
                )

        lines.append("")
        lines.append("建议：请仔细核对高杠杆编码，确保修改符合临床实际。")

        return "\n".join(lines)

    def get_leverage_codes(
        self,
        result: ChangeDetectionResult,
    ) -> list[LeverageCode]:
        """获取高杠杆编码列表。

        Args:
            result: 变更检测结果

        Returns:
            高杠杆编码列表
        """
        return result.leverage_codes
