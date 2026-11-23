"""
正则表达式工具类
统一的正则常量，避免重复编译
"""
import re


# 发票号码正则
INVOICE_CODE_REGEX = re.compile(r'发票(?:号码|编码)?[：:\s]*(\d{12,20})')
INVOICE_CODE_REGEX_LOOSE = re.compile(r'(?s)发票(?:号码|编码)?[^0-9]*(\d{12,20})')

# 日期正则
DATE_REGEX = re.compile(r'开票日期[：:\s]*(\d{4}年\d{1,2}月\d{1,2}日)')
DATE_REGEX_LOOSE = re.compile(r'\d{4}\s*年\s*\d{1,2}\s*[月⽉]\s*\d{1,2}\s*[日⽇]')

_AMOUNT_NUM = r'(\d{1,3}(?:,\d{3})*\.\d{2}|\d+\.\d{2})'

# 价税合计小写金额（「小写」后必须带货币符号，避免备注「2026.11.14…」被当成金额）
TOTAL_AMOUNT_REGEX = re.compile(
    r'价税合计.{0,160}?(?:（小写）|\(小写\)|小写).{0,20}?[¥￥·]\s*'
    + _AMOUNT_NUM,
    re.DOTALL,
)
TOTAL_AMOUNT_REGEX_LOOSE = re.compile(
    r'价税合计.{0,160}?[¥￥·]\s*' + _AMOUNT_NUM,
    re.DOTALL,
)
# 部分版式金额在「价税合计」标签左侧/上一行：¥45900.00 … 价税合计（小写）
TOTAL_AMOUNT_REGEX_BEFORE = re.compile(
    r'[¥￥·]\s*' + _AMOUNT_NUM + r'.{0,80}?价税合计',
    re.DOTALL,
)

# 项目名称模式：*项目名称*费用名称
PROJECT_NAME_REGEX = re.compile(r'\*([^*]+)\*[^*]+')

# 项目名称须出现在文本开头（避免规格如 18mm*5y*2.5mm 误匹配）
PROJECT_NAME_AT_START_REGEX = re.compile(r'^\*([^*]+)\*[^*]+')


def _category_has_chinese(category: str) -> bool:
    return bool(re.search(r'[\u4e00-\u9fa5]', category or ''))


def is_valid_project_name_match(match: re.Match) -> bool:
    """
    *类别*商品 是否为真实税收分类编码名。
    类别须含中文且不以数字开头，排除规格串误匹配：
    100mm*45米骑行反… / 18mm*5y*2.5mm
    """
    category = (match.group(1) or '').strip()
    if not category or not _category_has_chinese(category):
        return False
    # *45米…* / *18mm* 等规格
    if re.match(r'^[\d.a-zA-Z]', category):
        return False
    if re.search(r'\d+\s*(?:mm|cm|ml|m)\b', category, re.I):
        return False
    # 税收分类简称通常较短
    if len(re.sub(r'\s+', '', category)) > 20:
        return False
    return True


def iter_valid_project_name_matches(text: str):
    """遍历文本中的有效 *类别*商品 匹配（类别含中文）"""
    for m in PROJECT_NAME_REGEX.finditer(text or ''):
        if is_valid_project_name_match(m):
            yield m


def has_project_name_at_start(text: str) -> bool:
    """判断 *类别*商品名 是否出现在文本开头（类别须含中文，排除 18mm*5y*2.5mm 等规格）"""
    compact = (text or '').strip().replace(' ', '')
    m = PROJECT_NAME_AT_START_REGEX.match(compact)
    if not m:
        return False
    return _category_has_chinese(m.group(1))

# 税号模式（包含允许空格的版本，便于从原始文本提取）
TAX_ID_PATTERNS = [
    re.compile(r'统一社会信用代码[：:\s]*([A-Za-z0-9]{15,20})'),
    re.compile(r'纳税人识别号[：:\s]*([A-Za-z0-9]{15,20})'),
    re.compile(r'(?:统一社会信用代码|纳税人识别号)[：:\s]*([A-Za-z0-9]{15,20})'),
    re.compile(r'统一社会信用代码/纳税人识别号[：:\s]*([A-Za-z0-9]{15,20})'),
    re.compile(r'统一社会信用代码[：:\s]*([A-Za-z0-9\s]{15,25})'),
    re.compile(r'纳税人识别号[：:\s]*([A-Za-z0-9\s]{15,25})'),
]

# 通用全局匹配
TAX_ID_GLOBAL_REGEX = re.compile(r'[A-Za-z0-9]{15,20}')
LONG_NUMBER_REGEX = re.compile(r'\d{12,20}')
ROOM_NUMBER_REGEX = re.compile(r'\b\d+-\d+(?:-\d+)?\b')
ROOM_ALPHA_REGEX = re.compile(r'\b[A-Za-z]?\d{3,6}\b')
# 可选组织后缀（…有限责任公司工会 / …公司分公司）
_COMPANY_ORG_SUFFIX = r'(?:工会|分公司|支公司|营业部|经营部|服务部|办事处|代表处)?'
COMPANY_NAME_REGEX = re.compile(
    r'([\u4e00-\u9fa5]+(?:（[^）]+）)?[\u4e00-\u9fa5]*'
    r'(?:公司|企业|有限|股份|集团|个体工商户)'
    + _COMPANY_ORG_SUFFIX
    + r')'
)


def normalize_alpha_num(s: str) -> str:
    """
    去除空白和常见分隔符，仅保留字母数字
    """
    if not s:
        return s
    s = s.replace(' ', '').replace('　', '').replace('-', '').replace(':', '').replace('：', '')
    return ''.join(c for c in s if c.isalnum())


