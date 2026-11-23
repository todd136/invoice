"""
数字处理工具
"""
import re
from typing import List, Optional, Tuple


def is_tax_id(s: str) -> bool:
    """
    检查是否是统一社会信用代码（18位）
    
    自2015年"三证合一"改革后，新注册的企业、社会团体等均使用18位的"统一社会信用代码"作为税号
    结构：
      - 第1位：登记管理部门代码（9-工商；5-民政；1-机构编制等，最常见的是9）
      - 第2位：机构类别代码（1-企业；2-个体工商户；3-事业单位等）
      - 第3-8位：登记管理机关行政区划码（6位数字，对应注册地的省、市、区）
      - 第9-17位：主体标识码（9位，由阿拉伯数字或大写英文字母组成，即原有的"组织机构代码"）
        注意：可以仅由数字组成，也可以包含字母，但并非必须包含字母
        同时，不使用字母I、O、Z、S、V，以避免与数字混淆
      - 第18位：校验码（数字或字母，通过特定算法生成）
    """
    # 1. 长度必须是18位
    if len(s) != 18:
        return False

    # 2. 检查是否只包含字母和数字
    if not s.isalnum():
        return False

    # 3. 第1位：登记管理部门代码，必须是数字
    if not s[0].isdigit():
        return False

    # 4. 第2位：机构类别代码，必须是数字
    if not s[1].isdigit():
        return False

    # 5. 第3-8位：登记管理机关行政区划码，必须是6位数字
    if not s[2:8].isdigit():
        return False

    # 6. 第9-17位：主体标识码（9位），由阿拉伯数字或大写英文字母组成
    # 不使用字母I、O、Z、S、V
    invalid_letters = {'I', 'O', 'Z', 'S', 'V', 'i', 'o', 'z', 's', 'v'}
    for i in range(8, 17):
        if s[i] in invalid_letters:
            return False

    # 7. 第18位：校验码，可以是数字或字母（已在第2步检查过字符类型）
    if s[17] in invalid_letters:
        return False

    # 8. 整体必须包含字母（确保不是纯数字）
    # 统一社会信用代码必须包含至少一个字母（可能在主体标识码或校验码中）
    if s.isdigit():
        return False  # 纯数字不是有效的统一社会信用代码

    return True


def score_candidate(s: str) -> int:
    """
    简单评分：税号优先，其次长度18，其次长度
    """
    if is_tax_id(s):
        return 100
    if len(s) == 18:
        return 90
    return len(s)

def extract_number(s: str) -> Optional[str]:
    """从字符串中提取数字（包括小数）"""
    # 匹配数字，包括小数
    match = re.search(r'\d+\.?\d*', s)
    if match:
        return match.group()
    return None


def split_quantity_prefix_from_price(
    price: str,
    amount: str = '',
    *,
    amount_tolerance: float = 0.02,
) -> Tuple[str, str]:
    """
    数量与单价被 PDF 提取拼成同一字符串时拆开。

    例如 ``1202.6194690265487`` 在数量为空、金额为 ``202.62`` 时
    拆为数量 ``1`` 与单价 ``202.6194690265487``。
    """
    compact = (price or '').replace(' ', '')
    if not compact or '.' not in compact:
        return '', price

    amount_f: Optional[float] = None
    if amount and amount.strip():
        try:
            amount_f = float(amount.replace(' ', ''))
        except ValueError:
            pass

    for qty_len in range(1, min(4, len(compact))):
        qty_part = compact[:qty_len]
        if not qty_part.isdigit():
            continue
        rest = compact[qty_len:]
        if not re.match(r'\d+\.\d+', rest):
            continue
        try:
            q = float(qty_part)
            p = float(rest)
        except ValueError:
            continue
        if q <= 0 or q > 9999:
            continue
        if amount_f is not None and amount_f > 0:
            rel_err = abs(q * p - amount_f) / amount_f
            if rel_err <= amount_tolerance:
                return qty_part, rest

    return '', price


def parse_money(value: str) -> Optional[float]:
    """解析金额字符串为 float；失败返回 None。"""
    if value is None:
        return None
    text = str(value).replace(',', '').replace(' ', '').replace('¥', '').replace('￥', '').strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def sum_line_items_total(items) -> Optional[float]:
    """
    汇总明细：Σ金额 + Σ税额。
    无有效金额行时返回 None。
    """
    if not items:
        return None
    total = 0.0
    has_value = False
    for item in items:
        amount = parse_money(getattr(item, 'amount', '') or '')
        tax = parse_money(getattr(item, 'tax_amount', '') or '')
        if amount is None and tax is None:
            continue
        has_value = True
        if amount is not None:
            total += amount
        if tax is not None:
            total += tax
    if not has_value:
        return None
    return round(total + 1e-9, 2)


def amount_matches_qty_price(
    quantity: str,
    price: str,
    amount: str,
    *,
    tolerance: float = 0.02,
) -> bool:
    """数量×单价是否与金额一致（允许相对误差）。"""
    try:
        q = float((quantity or '1').replace(' ', ''))
        p = float((price or '').replace(' ', ''))
        a = float((amount or '').replace(' ', ''))
    except ValueError:
        return False
    if a <= 0:
        return False
    return abs(q * p - a) / a <= tolerance


def pick_price_matching_amount(
    candidates: List[str],
    quantity: str,
    amount: str,
    *,
    tolerance: float = 0.02,
) -> str:
    """叠印混排行同列多个单价候选时，选取与金额最吻合的一项。"""
    if not candidates:
        return ''
    if not amount or not amount.strip():
        return candidates[0]

    try:
        q = float((quantity or '1').replace(' ', ''))
        amt = float(amount.replace(' ', ''))
    except ValueError:
        return candidates[0]

    if amt <= 0:
        return candidates[0]

    best = ''
    best_err = float('inf')
    for candidate in candidates:
        compact = candidate.replace(' ', '')
        if not compact or '%' in compact:
            continue
        try:
            p = float(compact)
        except ValueError:
            continue
        err = abs(q * p - amt) / amt
        if err < best_err:
            best_err = err
            best = candidate

    if best and best_err <= tolerance:
        return best
    return candidates[0]


