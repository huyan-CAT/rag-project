"""生成合成保险文档(PDF + Markdown),作为本项目的测试数据(完全虚构,仅供学习)。

内容刻意与教程文章呼应:你在文章里读到的「核辐射除外条款」「等待期 90 天」
「现金价值公式」「犹豫期 15 天」,都能在这些文件里找到,从而用代码亲手复现
文章描述的每一个现象。

语料构成(8 份):
- 个人版主文档 3 份 PDF:保险条款 / 理赔指南 / 产品手册;
- 新增 3 份 PDF:健康告知与投保须知 / 费率与现金价值 / 团体意外险条款(干扰文档,
  数字与个人版刻意不同,用来检验检索会不会「串台」);
- 2 份 Markdown:常见问题 FAQ(交叉主题)/ 客户服务指南(长尾)。

中文渲染:用 reportlab 内置的 STSong-Light CID 字体,跨平台(macOS/Linux 通用),
无需任何外部字体文件;pypdf 也能正确抽取其中的中文。

用法:python3 scripts/generate_synthetic_data.py
"""

import sys
from pathlib import Path

# 让脚本无论从哪个目录运行,都能 import 到 src.config
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from src.config import DATA_DIR

# 注册中文字体(reportlab 自带,无需下载)
_CJK_FONT = "STSong-Light"
pdfmetrics.registerFont(UnicodeCIDFont(_CJK_FONT))


def _styles() -> tuple[ParagraphStyle, ParagraphStyle, ParagraphStyle]:
    """构造支持中文的标题 / 小标题 / 正文样式。"""
    base = getSampleStyleSheet()
    title = ParagraphStyle("CnTitle", parent=base["Title"], fontName=_CJK_FONT, fontSize=18, leading=24)
    heading = ParagraphStyle("CnHeading", parent=base["Heading2"], fontName=_CJK_FONT, fontSize=13, leading=20)
    body = ParagraphStyle("CnBody", parent=base["BodyText"], fontName=_CJK_FONT, fontSize=10.5, leading=18)
    return title, heading, body


def _build(filename: str, doc_title: str, sections: list[tuple[str, str]]) -> None:
    """通用构建:把 (小标题, 正文) 列表渲染成一份 PDF。"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DATA_DIR / filename
    title_style, heading_style, body_style = _styles()

    story: list = [Paragraph(doc_title, title_style), Spacer(1, 16)]
    for heading, text in sections:
        story.append(Paragraph(heading, heading_style))
        story.append(Paragraph(text, body_style))
        story.append(Spacer(1, 10))

    SimpleDocTemplate(str(out_path), pagesize=A4, title=doc_title).build(story)
    size_kb = out_path.stat().st_size / 1024
    print(f"✅ 生成 {filename}（{size_kb:.1f} KB，{len(sections)} 节）")


def _build_md(filename: str, doc_title: str, sections: list[tuple[str, str]]) -> None:
    """通用构建:把 (小标题, 正文) 列表写成 Markdown(供「多格式语料」用)。"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DATA_DIR / filename
    lines = [f"# {doc_title}", ""]
    for heading, text in sections:
        lines += [f"## {heading}", "", text, ""]
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"✅ 生成 {filename}（Markdown，{len(sections)} 节）")


def generate_insurance_policy() -> None:
    """主保险条款:含文章用到的全部关键案例。"""
    sections = [
        ("第一条 责任范围",
         "本保险承保被保险人在保险期间内因意外伤害导致的身故或残疾。意外伤害指外来的、"
         "突发的、非本意的、非疾病的客观事件。"),
        ("第二条 责任免除",
         "下列情形之一导致被保险人身故或残疾的，本公司不承担给付保险金的责任："
         "（一）战争、军事冲突、暴乱或武装叛乱；（二）核爆炸、核辐射或核污染；"
         "（三）被保险人酒后驾驶、无有效驾驶证驾驶；（四）从事潜水、攀岩、跳伞等高风险运动。"),
        ("第三条 等待期",
         "本产品等待期为 90 天，自本合同生效日起算。被保险人在等待期内因疾病出险的，"
         "本公司不承担给付保险金的责任，但意外伤害不受等待期限制。"),
        ("第四条 犹豫期",
         "本产品犹豫期为 15 天，自您签收本合同的次日 0 时起算。犹豫期内您可无理由解除合同，"
         "本公司全额退还已交保费，不收取任何费用。"),
        ("第五条 现金价值",
         "本合同的现金价值 = 累计已交保费 − 累计风险保费 − 累计管理费用。具体数值以合同附表"
         "「现金价值表」为准。退保时本公司按申请之日的现金价值给付。"),
        ("第六条 保险费交纳",
         "投保人应按合同约定的方式与期限交纳保险费。分期交费的，自首期保险费交纳之日起合同生效。"),
        ("第七条 宽限期",
         "分期交纳保险费的，自约定交费日的次日起 60 天为宽限期。宽限期内发生保险事故的，"
         "本公司仍承担保险责任，但应扣减欠交的保险费。"),
        ("第八条 理赔申请时效",
         "受益人或被保险人应在知道保险事故发生之日起 180 天内向本公司提出理赔申请，"
         "并提供本合同约定的证明与资料。"),
        ("第九条 受益人",
         "被保险人或投保人可指定一人或多人为身故保险金受益人。未指定的，保险金作为被保险人遗产，"
         "由本公司依法向继承人给付。"),
        ("第十条 合同解除",
         "投保人可随时书面申请解除本合同。犹豫期后解除的，本公司自收到解除申请之日起 30 日内"
         "退还本合同的现金价值。"),
    ]
    _build("insurance_policy_v1.pdf", "安心意外伤害保险条款（合成样例·仅供学习）", sections)


def generate_claim_guide() -> None:
    """理赔指南:把流程讲清楚,便于检索「怎么理赔」类问题。"""
    sections = [
        ("一、报案",
         "保险事故发生后，请在 48 小时内通过客服热线 400-000-0000 或官方 APP 报案，"
         "说明被保险人姓名、保单号、事故时间地点与经过。"),
        ("二、准备理赔资料",
         "需准备：理赔申请书、被保险人身份证件、事故证明（如意外事故的医院诊断书、交警责任认定书）、"
         "与保险金给付相关的费用票据原件、受益人银行账户信息。"),
        ("三、提交申请",
         "可通过官方 APP 上传影像件线上提交，或将纸质资料邮寄至理赔受理中心。资料齐全是加快理赔的关键。"),
        ("四、审核与给付",
         "本公司在收到齐全的理赔资料后 10 个工作日内完成审核；情形复杂的不超过 30 日。"
         "审核通过后 3 个工作日内将保险金划付至受益人账户。"),
        ("五、等待期与理赔的关系",
         "若属疾病责任，须确认出险时间已过 90 天等待期；意外伤害不受等待期限制，可直接申请。"),
        ("六、常见拒赔原因",
         "包括：属于责任免除范围（如核辐射、酒后驾驶）、未如实告知健康状况、超过 180 天申请时效、"
         "资料不全且经通知后仍未补齐。"),
    ]
    _build("claim_guide.pdf", "安心意外伤害保险 · 理赔指南（合成样例）", sections)


def generate_product_brochure() -> None:
    """产品手册:营销口吻的概览,与条款形成「同一事实、不同表述」,适合测试检索鲁棒性。"""
    sections = [
        ("产品亮点",
         "安心意外险，专为日常出行与运动场景设计。保额最高 100 万元，"
         "意外医疗 0 免赔、100% 报销社保内费用，一份保障全家可投。"),
        ("适合人群",
         "18 至 65 周岁、身体健康的自然人均可投保。尤其适合通勤族、经常出差人士与运动爱好者。"),
        ("保障期间与续保",
         "保障期间 1 年，到期可申请续保。续保无需重新审核健康状况，但等待期仅首次投保时计算。"),
        ("投保提示",
         "投保前请阅读完整条款，特别留意「责任免除」与「等待期」。犹豫期 15 天内不满意可全额退费，"
         "买得放心。"),
        ("价格示例",
         "30 岁标准体年缴约 366 元，平均每天约 1 元，即可获得最高 100 万元意外保障。"),
    ]
    _build("product_brochure.pdf", "安心意外伤害保险 · 产品手册（合成样例）", sections)


def generate_health_disclosure() -> None:
    """健康告知与投保须知:覆盖投保条件、如实告知、职业类别、限购份数。"""
    sections = [
        ("一、投保条件",
         "投保人须对被保险人具有保险利益（本人、配偶、父母、子女）。被保险人须为 18 至 65 周岁、"
         "身体健康、能正常工作或生活的自然人。"),
        ("二、健康告知事项",
         "投保时被保险人应如实告知下列健康状况：是否曾患恶性肿瘤、心脑血管疾病、肝硬化、"
         "慢性肾脏疾病或精神疾病；是否长期服用药物或住院治疗。未如实告知的，"
         "本公司有权解除合同，并依法不承担给付保险金的责任。"),
        ("三、可投保职业类别",
         "本产品仅接受职业类别为 1 至 3 类的被保险人投保。4 类及以上职业（如高空作业、矿井作业、"
         "爆破作业、潜水作业）不在本产品的承保范围内。"),
        ("四、投保份数与保额限制",
         "同一被保险人限投保 1 份，保额上限 100 万元；超出部分不产生保险责任。"),
        ("五、未成年人投保",
         "本产品仅限 18 周岁及以上自然人投保，未成年人不在投保范围之内。"),
        ("六、合同成立与生效",
         "在线提交投保信息并支付首期保险费后，本合同于次日 0 时生效，生效日即等待期起算日。"),
    ]
    _build("health_disclosure.pdf", "安心意外伤害保险 · 健康告知与投保须知（合成样例）", sections)


def generate_premium_and_cash_value() -> None:
    """费率与现金价值:数字类问答的主要依据(用文字/列表呈现,不做真表格)。"""
    sections = [
        ("一、年缴保险费标准（标准体、1 类职业）",
         "30 周岁：366 元／年；40 周岁：498 元／年；50 周岁：726 元／年。"
         "以上为 1 类职业、标准体的年缴保费。"),
        ("二、费率调整系数",
         "职业类别为 2 至 3 类的，保费乘以 1.2；女性被保险人保费乘以 0.85。两项系数同时适用时相乘。"),
        ("三、现金价值示例",
         "按主条款第五条的公式（现金价值 = 累计已交保费 − 累计风险保费 − 累计管理费用）计算："
         "第 1 个保单年度末的现金价值约为已交保费的 40%，第 3 年末约为 70%，第 5 年末约为 85%。"
         "示例数值仅供参考，实际以合同附表「现金价值表」为准。"),
        ("四、退保损失提示",
         "犹豫期后解除合同的，本公司按申请之日的现金价值退还，退还金额可能低于已交保险费。"),
        ("五、缴费方式",
         "可选择年缴、半年缴或月缴。选择月缴的，全年总保费比年缴高约 5%。"),
    ]
    _build("premium_and_cash_value.pdf", "安心意外伤害保险 · 费率与现金价值（合成样例）", sections)


def generate_group_accident_policy() -> None:
    """干扰文档:团体意外险条款。数字与个人版刻意不同,用来检验检索是否「串台」。"""
    sections = [
        ("适用说明",
         "本文件是「团体意外伤害保险」的条款，与个人版「安心意外伤害保险」相互独立，"
         "两者的保险责任与理赔规则互不适用。"),
        ("第一条 责任范围",
         "本保险承保团体成员在保险期间内 24 小时因意外伤害导致的身故或残疾，每份保额 50 万元。"),
        ("第二条 责任免除",
         "下列情形之一导致被保险人身故或残疾的，本公司不承担给付保险金的责任："
         "（一）战争、军事冲突、暴乱或武装叛乱；（二）核爆炸、核辐射或核污染；"
         "（三）被保险人酒后驾驶、无有效驾驶证驾驶；（四）从事潜水、攀岩、跳伞等高风险运动；"
         "（五）被保险人醉酒、吸食毒品。"),
        ("第三条 等待期",
         "本产品不设等待期，自团体保单生效之日起即承担保险责任。"),
        ("第四条 理赔申请时效",
         "投保单位应在知道保险事故发生之日起 90 天内向本公司提出理赔申请。"),
        ("第五条 犹豫期",
         "团体保险不设犹豫期，退保按团体保单约定办理。"),
        ("第六条 被保险人变更",
         "团体成员离职或新增的，投保单位可书面申请变更被保险人，"
         "变更自本公司批注之日的次日 0 时生效。"),
    ]
    _build("group_accident_policy.pdf", "团体意外伤害保险条款（合成样例·仅供学习）", sections)


def generate_faq_md() -> None:
    """常见问题(FAQ):用口语化的问答复述同一批事实,和条款形成「同一事实、不同说法」。"""
    sections = [
        ("等待期怎么算？",
         "等待期 90 天，从合同生效日起算。意外伤害不受等待期限制，可以直接申请理赔；"
         "续保时不再重新计算等待期。"),
        ("犹豫期可以退保吗？",
         "可以。自签收合同次日 0 时起 15 天内申请退保，全额退还已交保费，不收取任何费用。"),
        ("忘记交费怎么办？",
         "分期交费的，从约定交费日次日起有 60 天宽限期。宽限期内发生保险事故，"
         "本公司仍承担保险责任，但会扣减欠交的保险费。"),
        ("续保需要重新体检吗？",
         "不需要。续保不再审核健康状况，也不需要重新提交健康告知。"),
        ("意外医疗怎么报销？",
         "意外医疗 0 免赔，社保范围内费用按 100% 比例报销，需要提供费用票据原件。"),
        ("理赔多久能到账？",
         "资料齐全后 10 个工作日内完成审核，审核通过后 3 个工作日内将保险金划付至受益人账户。"),
    ]
    _build_md("faq.md", "安心意外伤害保险 · 常见问题（FAQ）", sections)


def generate_service_guide_md() -> None:
    """客户服务指南:长尾/低相关语料(报案渠道、邮寄地址、服务时间)。"""
    sections = [
        ("服务时间",
         "客服热线 400-000-0000，每日 8:00 至 22:00 人工接听；官方 APP 7×24 小时受理报案。"),
        ("理赔资料邮寄地址",
         "理赔受理中心：安心市安心区安心路 88 号 安心保险理赔中心（收件电话 400-000-0000）。"),
        ("保单查询与电子保单",
         "在官方 APP 的「我的保单」中可查询保单状态、下载电子保单与电子发票。"),
        ("理赔进度查询",
         "在官方 APP 的「理赔服务」中输入报案号即可查询当前理赔进度。"),
        ("投诉与建议",
         "投诉专线 400-000-0001；也可通过官方 APP 在线客服提交投诉与建议，本公司 3 个工作日内答复。"),
    ]
    _build_md("service_guide.md", "安心意外伤害保险 · 客户服务指南（合成样例）", sections)


def main() -> None:
    print(f"📂 输出目录：{DATA_DIR}\n")
    generate_insurance_policy()
    generate_claim_guide()
    generate_product_brochure()
    generate_health_disclosure()
    generate_premium_and_cash_value()
    generate_group_accident_policy()
    generate_faq_md()
    generate_service_guide_md()
    print("\n🎉 合成数据生成完成！下一步：python3 scripts/ask.py \"等待期是多少天?\"")


if __name__ == "__main__":
    main()
