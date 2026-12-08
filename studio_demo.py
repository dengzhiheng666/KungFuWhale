# -*- coding: utf-8 -*-
"""Insurance sales demo for Data Studio.

Generates a deterministic SQLite dataset plus a ready-to-load Studio workspace
(queries, pivots, charts, dashboard, analysis and automation). The demo is
temporary: the client keeps it in memory and never writes it over the user's
workspace.
"""
from __future__ import annotations

import json
import math
import os
import random
import sqlite3
import textwrap
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEMO_VERSION = 3
DEMO_DIR = "demo"
DB_NAME = "insurance_sales_2025_{lang}.db"
DB_NAMES = {
    "sales": DB_NAME,
    "customer": "customer_360_{lang}.db",
    "distribution": "distribution_master_{lang}.db",
    "service": "service_operations_{lang}.db",
}

PRODUCTS = [
    {
        "en": "Life", "zh": "寿险", "base": 18000, "volume": 0.9,
        "claims": 0.42, "retention": 0.93, "new_share": 0.46,
        "attainment": 1.03, "growth": 0.09,
        "owner_en": "Retail Life", "owner_zh": "个险寿险",
    },
    {
        "en": "Health", "zh": "健康险", "base": 6200, "volume": 1.35,
        "claims": 0.61, "retention": 0.88, "new_share": 0.55,
        "attainment": 0.97, "growth": 0.14,
        "owner_en": "Health & Protection", "owner_zh": "健康险事业部",
    },
    {
        "en": "Critical illness", "zh": "重疾险", "base": 9800, "volume": 0.85,
        "claims": 0.37, "retention": 0.91, "new_share": 0.42,
        "attainment": 0.93, "growth": 0.05,
        "owner_en": "Health & Protection", "owner_zh": "健康险事业部",
    },
    {
        "en": "Annuity", "zh": "年金险", "base": 32000, "volume": 0.55,
        "claims": 0.24, "retention": 0.96, "new_share": 0.38,
        "attainment": 1.08, "growth": 0.18,
        "owner_en": "Wealth", "owner_zh": "财富管理部",
    },
    {
        "en": "Accident", "zh": "意外险", "base": 1200, "volume": 1.8,
        "claims": 0.27, "retention": 0.84, "new_share": 0.72,
        "attainment": 1.01, "growth": 0.04,
        "owner_en": "Retail Life", "owner_zh": "个险寿险",
    },
    {
        "en": "Investment-linked", "zh": "投连险", "base": 24000, "volume": 0.42,
        "claims": 0.17, "retention": 0.9, "new_share": 0.5,
        "attainment": 0.88, "growth": 0.21,
        "owner_en": "Wealth", "owner_zh": "财富管理部",
    },
]

REGIONS = [
    {"en": "East", "zh": "华东", "volume": 1.35, "premium": 1.12},
    {"en": "South", "zh": "华南", "volume": 1.15, "premium": 1.05},
    {"en": "North", "zh": "华北", "volume": 1.0, "premium": 1.0},
    {"en": "Southwest", "zh": "西南", "volume": 0.78, "premium": 0.9},
    {"en": "Central", "zh": "华中", "volume": 0.9, "premium": 0.94},
]

CHANNELS = [
    {"en": "Agency", "zh": "代理人", "volume": 0.9, "premium": 1.0, "new": 0.02, "commission": 0.16},
    {"en": "Broker", "zh": "经纪渠道", "volume": 0.65, "premium": 1.12, "new": -0.04, "commission": 0.12},
    {"en": "Bancassurance", "zh": "银保渠道", "volume": 0.8, "premium": 1.2, "new": -0.06, "commission": 0.09},
    {"en": "Digital", "zh": "数字渠道", "volume": 1.4, "premium": 0.72, "new": 0.1, "commission": 0.07},
]

SEASONALITY = [1.38, 0.74, 1.12, 1.0, 0.96, 1.05, 0.98, 0.94, 1.02, 0.95, 1.16, 1.32]
MONTHS = ["2025-%02d" % m for m in range(1, 13)]

L = {
    "en": {
        "source": "Insurance sales 2025 (demo)",
        "source_customer": "Customer 360 (demo)",
        "source_distribution": "Distribution master (demo)",
        "source_service": "Service operations (demo)",
        "q0": "01 · Sales detail",
        "q1": "02 · Monthly performance",
        "q2": "03 · Product profitability",
        "q3": "04 · Region & channel",
        "q4": "05 · Retention watchlist",
        "q5": "06 · Target gap",
        "q6": "07 · Channel efficiency",
        "p1": "Premium by product × month",
        "p2": "Loss ratio by region × channel",
        "p3": "New vs renewal premium by channel",
        "c1": "Monthly premium trend",
        "c2": "Premium mix by product",
        "c3": "Loss ratio by region",
        "c4": "Target attainment by product",
        "c5": "Premium by channel",
        "dash": "2025 Insurance Sales Review",
        "dash_desc": "Executive cockpit for monthly premium, profitability, retention and target attainment.",
        "kpi_premium": "YTD premium (¥M)",
        "kpi_loss": "Loss ratio",
        "kpi_target": "Target attainment",
        "kpi_customers": "New customers",
        "kpi_cap_premium": "FY2025 · 12 months",
        "kpi_cap_loss": "Group average",
        "kpi_cap_target": "Versus annual plan",
        "kpi_cap_customers": "Acquisition across channels",
        "note_title": "Executive summary",
        "note": "Premium reached **¥{total:.1f}M**, {yoy:+.1f}% year over year, at **{att:.1f}%** of the annual target. "
                "The loss ratio is **{loss:.1f}%** and retention is **{ret:.1f}%**. "
                "**{top_product}** leads premium; **{worst_product}** carries the highest loss ratio.",
        "analysis": "2025 Insurance Sales & Profitability Review",
        "analysis_goal": "Explain 2025 premium growth, product mix, claims and retention, then recommend where to focus next quarter.",
        "sec_summary": "Executive summary",
        "sec_growth": "Premium and growth",
        "sec_product": "Product profitability",
        "sec_region": "Regional and channel performance",
        "sec_risk": "Claims and lapse risk",
        "sec_actions": "Recommendations",
        "auto": "Monthly executive pack",
        "auto_desc": "Refresh the demo assets, export the executive dashboard and report, then notify the finance team.",
        "auto_log": "Refreshed 1 query, 1 pivot and 1 chart · exported dashboard and analysis (HTML).",
        "auto_notify": "2025 monthly close pack is ready for review.",
        "demo_copy": "Insurance demo — explore freely. Changes stay in this demo and are not saved to your workspace.",
        "banner_ask": "Ask AI",
        "banner_exit": "Exit demo",
        "ai_prompt": "Summarize the 2025 insurance sales demo: what drove premium growth, which products carry loss-ratio risk, and what should we focus on next quarter?",
    },
    "zh": {
        "source": "保险销售 2025（演示）",
        "source_customer": "客户 360（演示）",
        "source_distribution": "渠道与产品主数据（演示）",
        "source_service": "服务运营（演示）",
        "q0": "01 · 销售明细",
        "q1": "02 · 月度经营表现",
        "q2": "03 · 产品盈利分析",
        "q3": "04 · 区域与渠道",
        "q4": "05 · 续保与流失观察",
        "q5": "06 · 目标达成缺口",
        "q6": "07 · 渠道效率",
        "p1": "产品 × 月份保费",
        "p2": "区域 × 渠道赔付率",
        "p3": "各渠道新单与续期保费",
        "c1": "月度保费趋势",
        "c2": "产品保费结构",
        "c3": "各区域赔付率",
        "c4": "各产品目标达成率",
        "c5": "各渠道保费",
        "dash": "2025 年保险销售经营分析",
        "dash_desc": "面向月度保费、盈利、续保与目标达成的经营驾驶舱。",
        "kpi_premium": "累计保费（百万元）",
        "kpi_loss": "赔付率",
        "kpi_target": "目标达成率",
        "kpi_customers": "新客户数",
        "kpi_cap_premium": "2025 全年 · 12 个月",
        "kpi_cap_loss": "组合平均",
        "kpi_cap_target": "对比年度计划",
        "kpi_cap_customers": "全渠道获客",
        "note_title": "管理摘要",
        "note": "全年保费达到 **¥{total:.1f}M**，同比增长 **{yoy:+.1f}%**，完成年度目标的 **{att:.1f}%**。"
                "赔付率为 **{loss:.1f}%**，续保率为 **{ret:.1f}%**。**{top_product}** 保费贡献最高；"
                "**{worst_product}** 的赔付率最高。",
        "analysis": "2025 年保险销售与盈利分析",
        "analysis_goal": "解释 2025 年保费增长、产品结构、赔付与续保情况，并给出下一季度的经营重点。",
        "sec_summary": "执行摘要",
        "sec_growth": "保费与增长",
        "sec_product": "产品盈利",
        "sec_region": "区域与渠道表现",
        "sec_risk": "赔付与流失风险",
        "sec_actions": "行动建议",
        "auto": "月度经营分析包",
        "auto_desc": "刷新演示资产，导出经营仪表板和报告，然后通知财务团队。",
        "auto_log": "已刷新 1 个查询、1 个透视表和 1 个图表 · 已导出仪表板和分析报告（HTML）。",
        "auto_notify": "2025 年月度结账分析包已就绪，请审阅。",
        "demo_copy": "保险销售演示 — 可自由体验。更改仅保留在演示中，不会保存到你的工作区。",
        "banner_ask": "询问 AI",
        "banner_exit": "退出演示",
        "ai_prompt": "请总结 2025 年保险销售演示：保费增长由什么驱动？哪些产品存在赔付率风险？下一季度应重点关注什么？",
    },
}


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _q(text):
    """Keep saved demo SQL readable while removing the Python indentation."""
    return textwrap.dedent(str(text)).strip()


def _lang(value):
    return "en" if str(value or "").strip().lower().startswith("en") else "zh"


def _product_name(product, lang):
    return product[lang]


def _region_name(region, lang):
    return region[lang]


def _channel_name(channel, lang):
    return channel[lang]


def _generate_rows(lang):
    rng = random.Random(20251206)
    rows = []
    for mi, month in enumerate(MONTHS):
        season = SEASONALITY[mi]
        for product in PRODUCTS:
            for region in REGIONS:
                for channel in CHANNELS:
                    base_volume = 95 * product["volume"] * region["volume"] * channel["volume"] * season
                    base_volume *= 1 + 0.035 * (mi / 11.0)
                    base_volume *= rng.uniform(0.88, 1.12)
                    new_share = min(0.82, max(0.25, product["new_share"] + channel["new"] + rng.uniform(-0.04, 0.04)))
                    policies_new = max(4, int(round(base_volume * new_share)))
                    policies_renewal = max(4, int(round(base_volume * (1 - new_share))))
                    avg_premium = product["base"] * region["premium"] * channel["premium"] * rng.uniform(0.92, 1.08)
                    new_premium = policies_new * avg_premium * rng.uniform(0.96, 1.04)
                    renewal_premium = policies_renewal * avg_premium * 0.88 * rng.uniform(0.96, 1.04)
                    total_premium = new_premium + renewal_premium
                    claims_paid = total_premium * product["claims"] * rng.uniform(0.88, 1.14)
                    commission = total_premium * (channel["commission"] + rng.uniform(-0.01, 0.015))
                    expenses = total_premium * rng.uniform(0.07, 0.11)
                    retention = min(0.985, max(0.7, product["retention"] * rng.uniform(0.97, 1.03)
                                             + (0.01 if channel["en"] == "Bancassurance" else 0)))
                    lapsed = int(round(policies_renewal * max(0.01, 1 - retention) * rng.uniform(0.7, 1.3)))
                    new_customers = int(round(policies_new * rng.uniform(0.62, 0.78)))
                    target_premium = total_premium / product["attainment"] * rng.uniform(0.97, 1.03)
                    prior_year_premium = total_premium / (1 + product["growth"] + rng.uniform(-0.03, 0.03))
                    rows.append({
                        "month": month,
                        "month_num": mi + 1,
                        "quarter": "Q%d" % ((mi // 3) + 1),
                        "product_line": _product_name(product, lang),
                        "region": _region_name(region, lang),
                        "channel": _channel_name(channel, lang),
                        "policies_new": policies_new,
                        "policies_renewal": policies_renewal,
                        "lapsed_policies": lapsed,
                        "new_premium": round(new_premium, 2),
                        "renewal_premium": round(renewal_premium, 2),
                        "total_premium": round(total_premium, 2),
                        "premium_m": round(total_premium / 1_000_000.0, 6),
                        "new_premium_m": round(new_premium / 1_000_000.0, 6),
                        "renewal_premium_m": round(renewal_premium / 1_000_000.0, 6),
                        "claims_paid": round(claims_paid, 2),
                        "claims_m": round(claims_paid / 1_000_000.0, 6),
                        "commission": round(commission, 2),
                        "expenses": round(expenses, 2),
                        "new_customers": new_customers,
                        "target_premium": round(target_premium, 2),
                        "target_m": round(target_premium / 1_000_000.0, 6),
                        "prior_year_premium": round(prior_year_premium, 2),
                        "prior_m": round(prior_year_premium / 1_000_000.0, 6),
                        "retention_rate": round(retention, 5),
                        "retention_pct": round(retention * 100, 2),
                        "loss_ratio": round(claims_paid / total_premium if total_premium else 0, 5),
                        "loss_ratio_pct": round(claims_paid * 100.0 / total_premium if total_premium else 0, 2),
                    })
    return rows


def _targets(rows, lang):
    totals = {}
    for row in rows:
        totals[row["product_line"]] = totals.get(row["product_line"], 0) + row["target_premium"]
    owners = {}
    for product in PRODUCTS:
        owners[_product_name(product, lang)] = product["owner_" + lang]
    return [
        {"product_line": name, "annual_target": round(total, 2), "owner": owners.get(name, "")}
        for name, total in totals.items()
    ]


def _write_database(db_path, rows, lang):
    tmp = db_path.with_suffix(".db.tmp")
    if tmp.exists():
        tmp.unlink()
    conn = sqlite3.connect(str(tmp))
    try:
        conn.execute(
            """CREATE TABLE insurance_sales (
                month TEXT NOT NULL,
                month_num INTEGER NOT NULL,
                quarter TEXT NOT NULL,
                product_line TEXT NOT NULL,
                region TEXT NOT NULL,
                channel TEXT NOT NULL,
                policies_new INTEGER NOT NULL,
                policies_renewal INTEGER NOT NULL,
                lapsed_policies INTEGER NOT NULL,
                new_premium REAL NOT NULL,
                renewal_premium REAL NOT NULL,
                total_premium REAL NOT NULL,
                premium_m REAL NOT NULL,
                new_premium_m REAL NOT NULL,
                renewal_premium_m REAL NOT NULL,
                claims_paid REAL NOT NULL,
                claims_m REAL NOT NULL,
                commission REAL NOT NULL,
                expenses REAL NOT NULL,
                new_customers INTEGER NOT NULL,
                target_premium REAL NOT NULL,
                target_m REAL NOT NULL,
                prior_year_premium REAL NOT NULL,
                prior_m REAL NOT NULL,
                retention_rate REAL NOT NULL,
                retention_pct REAL NOT NULL,
                loss_ratio REAL NOT NULL,
                loss_ratio_pct REAL NOT NULL
            )"""
        )
        conn.execute(
            """CREATE TABLE product_targets (
                product_line TEXT PRIMARY KEY,
                annual_target REAL NOT NULL,
                owner TEXT NOT NULL
            )"""
        )
        columns = list(rows[0].keys())
        placeholders = ",".join(["?"] * len(columns))
        conn.executemany(
            "INSERT INTO insurance_sales (%s) VALUES (%s)" % (",".join(columns), placeholders),
            [[row[col] for col in columns] for row in rows],
        )
        conn.executemany(
            "INSERT INTO product_targets (product_line, annual_target, owner) VALUES (?,?,?)",
            [[t["product_line"], t["annual_target"], t["owner"]] for t in _targets(rows, lang)],
        )
        conn.commit()
    finally:
        conn.close()
    os.replace(tmp, db_path)


def _write_tables(db_path, ddl, tables):
    """Create one demo SQLite file from DDL plus (table, columns, rows) blocks."""
    tmp = db_path.with_name(db_path.name + ".tmp")
    if tmp.exists():
        tmp.unlink()
    conn = sqlite3.connect(str(tmp))
    try:
        conn.executescript(ddl)
        for table_name, columns, records in tables:
            if not records:
                continue
            placeholders = ",".join(["?"] * len(columns))
            conn.executemany(
                "INSERT INTO %s (%s) VALUES (%s)" % (table_name, ",".join(columns), placeholders),
                [[row.get(column) for column in columns] for row in records],
            )
        conn.commit()
    finally:
        conn.close()
    os.replace(tmp, db_path)


def _catalog_products(lang):
    category = {
        "Life": "Protection", "Health": "Health", "Critical illness": "Health",
        "Annuity": "Savings", "Accident": "Protection", "Investment-linked": "Wealth",
    }
    commission = {
        "Life": 0.18, "Health": 0.22, "Critical illness": 0.24,
        "Annuity": 0.10, "Accident": 0.15, "Investment-linked": 0.08,
    }
    years = {
        "Life": 2016, "Health": 2018, "Critical illness": 2017,
        "Annuity": 2015, "Accident": 2019, "Investment-linked": 2021,
    }
    output = []
    for product in PRODUCTS:
        name = _product_name(product, lang)
        risk = "High" if product["claims"] >= 0.45 else ("Medium" if product["claims"] >= 0.3 else "Low")
        output.append({
            "product_line": name,
            "category": category.get(product["en"], "Protection"),
            "owner": product["owner_" + lang],
            "risk_tier": risk,
            "commission_rate": commission.get(product["en"], 0.15),
            "launch_year": years.get(product["en"], 2020),
            "base_premium": product["base"],
        })
    return output


def _catalog_regions(lang):
    meta = {
        "East": ("Coastal East", "M. Chen", 42.5, 8.4),
        "South": ("Greater Bay", "L. Wang", 36.2, 7.1),
        "North": ("Northern Belt", "S. Zhao", 31.8, 5.2),
        "Southwest": ("Western Growth", "Q. Liu", 18.4, 10.6),
        "Central": ("Central Corridor", "H. Zhou", 27.6, 6.3),
    }
    output = []
    for region in REGIONS:
        territory, manager, population, growth = meta.get(region["en"], ("Region", "—", 10.0, 3.0))
        output.append({
            "region": _region_name(region, lang),
            "territory": territory,
            "manager": manager,
            "population_m": population,
            "growth_pct": growth,
        })
    return output


def _catalog_channels(lang):
    meta = {
        "Agency": ("Intermediated", 0.05, 0.21),
        "Broker": ("Intermediated", 0.18, 0.16),
        "Bancassurance": ("Intermediated", 0.24, 0.12),
        "Digital": ("Direct", 0.96, 0.08),
    }
    output = []
    for channel in CHANNELS:
        channel_type, digital, cost = meta.get(channel["en"], ("Intermediated", 0.1, 0.15))
        output.append({
            "channel": _channel_name(channel, lang),
            "channel_type": channel_type,
            "digital_share": digital,
            "avg_cost_ratio": cost,
        })
    return output


_FIRST_NAMES = [
    "Ava", "Noah", "Mia", "Ethan", "Chloe", "Liam", "Zoe", "Lucas", "Grace", "Owen",
    "Ivy", "Leo", "Nora", "Adam", "Ella", "Ryan", "Ruby", "Mason", "Sofia", "Dylan",
    "Lily", "Jason", "Aria", "Eric", "Tina", "Aaron", "Wendy", "Peter", "Vera", "Simon",
]
_LAST_NAMES = [
    "Chen", "Wang", "Li", "Zhao", "Liu", "Huang", "Wu", "Zhou", "Xu", "Sun",
    "Ma", "Zhu", "Guo", "He", "Lin", "Gao", "Luo", "Song",
]
_SEGMENTS = ["Retail", "Young professional", "Family", "High net worth", "SME owner"]


def _person_name(rng, index):
    first = _FIRST_NAMES[index % len(_FIRST_NAMES)]
    last = _LAST_NAMES[(index * 7 + rng.randrange(len(_LAST_NAMES))) % len(_LAST_NAMES)]
    return first + " " + last


def _date_in_year(rng, year):
    month = rng.randint(1, 12)
    day = rng.randint(1, 28)
    return "%04d-%02d-%02d" % (year, month, day)


def _generate_customer_graph(lang, rng):
    regions = [_region_name(region, lang) for region in REGIONS]
    channels = [_channel_name(channel, lang) for channel in CHANNELS]
    products = _catalog_products(lang)

    customers = []
    for i in range(480):
        first = _FIRST_NAMES[i % len(_FIRST_NAMES)]
        last = _LAST_NAMES[(i * 5 + 3) % len(_LAST_NAMES)]
        customers.append({
            "customer_id": "CUST-%04d" % (i + 1),
            "full_name": first + " " + last,
            "email": ("%s.%s%d@example.com" % (first, last, i + 1)).lower(),
            "segment": _SEGMENTS[i % len(_SEGMENTS)],
            "region": regions[i % len(regions)],
            "channel": channels[(i * 3) % len(channels)],
            "signup_date": _date_in_year(rng, 2022 + (i % 4)),
            "lifetime_value": round(rng.uniform(1200, 86000), 2),
            "risk_score": 1 + (i * 3) % 5,
        })

    agents = []
    for i in range(36):
        agents.append({
            "agent_id": "AGT-%02d" % (i + 1),
            "full_name": _person_name(rng, i * 3 + 1),
            "region": regions[i % len(regions)],
            "channel": channels[(i * 2) % len(channels)],
            "tenure_years": round(1.5 + (i % 12) * 1.25, 1),
            "active": 0 if i % 11 == 10 else 1,
        })

    policies = []
    for i in range(720):
        customer = customers[i % len(customers)]
        agent = agents[(i * 5 + 2) % len(agents)]
        product = products[(i * 7 + 1) % len(products)]
        start_year = 2024 + (i % 2)
        start = _date_in_year(rng, start_year)
        start_dt = datetime.fromisoformat(start)
        status = rng.choices(
            ["Active", "Renewed", "Lapsed", "Surrendered"],
            weights=[58, 22, 14, 6], k=1,
        )[0]
        policies.append({
            "policy_id": "POL-%s-%04d" % (start_year, i + 1),
            "customer_id": customer["customer_id"],
            "agent_id": agent["agent_id"],
            "product_line": product["product_line"],
            "status": status,
            "annual_premium": round(product["base_premium"] * rng.uniform(0.65, 1.6), 2),
            "start_date": start,
            "renewal_date": (start_dt + timedelta(days=365)).strftime("%Y-%m-%d"),
        })

    claims = []
    for i in range(240):
        policy = policies[(i * 11 + 5) % len(policies)]
        claims.append({
            "claim_id": "CLM-2025-%04d" % (i + 1),
            "policy_id": policy["policy_id"],
            "filed_at": _date_in_year(rng, 2025),
            "paid_amount": round(policy["annual_premium"] * rng.uniform(0.01, 0.55), 2),
            "status": rng.choices(["Paid", "Under review", "Declined"], weights=[82, 13, 5], k=1)[0],
            "cause": rng.choice(["Hospitalisation", "Accident", "Critical illness", "Outpatient", "Diagnosis"]),
        })

    return customers, agents, policies, claims


def _generate_service_events(lang, rng, customers, policies):
    channels = [_channel_name(channel, lang) for channel in CHANNELS]
    tickets = []
    for i in range(360):
        policy = policies[(i * 13 + 7) % len(policies)]
        tickets.append({
            "ticket_id": "TKT-2025-%04d" % (i + 1),
            "customer_id": policy["customer_id"],
            "policy_id": policy["policy_id"],
            "opened_at": _date_in_year(rng, 2025),
            "category": rng.choice(["Billing", "Claims status", "Policy change", "Renewal", "Onboarding", "Complaint"]),
            "priority": rng.choices(["Low", "Normal", "High", "Urgent"], weights=[24, 48, 21, 7], k=1)[0],
            "resolved_hours": round(rng.uniform(0.4, 96), 1),
            "satisfaction": rng.randint(1, 5),
        })

    interactions = []
    for i in range(900):
        customer = customers[(i * 17 + 9) % len(customers)]
        interactions.append({
            "interaction_id": "INT-2025-%05d" % (i + 1),
            "customer_id": customer["customer_id"],
            "channel": channels[(i * 5) % len(channels)],
            "occurred_at": _date_in_year(rng, 2025) + " %02d:%02d" % (8 + (i % 10), (i * 7) % 60),
            "minutes": round(rng.uniform(1, 42), 1),
            "outcome": rng.choice(["Resolved", "Follow-up", "Escalated", "No answer", "Enrolled"]),
        })
    return tickets, interactions


def _write_related_databases(demo_dir, rows, lang):
    """Write the four linked demo databases used by the relationship map."""
    rng = random.Random(20251207)
    products = _catalog_products(lang)
    regions = _catalog_regions(lang)
    channels = _catalog_channels(lang)
    product_channels = [
        {
            "product_line": product["product_line"],
            "channel": channel["channel"],
            "priority": (product_index * 3 + channel_index * 5) % 10 + 1,
        }
        for product_index, product in enumerate(products)
        for channel_index, channel in enumerate(channels)
    ]
    customers, agents, policies, claims = _generate_customer_graph(lang, rng)
    tickets, interactions = _generate_service_events(lang, rng, customers, policies)

    distribution_path = demo_dir / DB_NAMES["distribution"].format(lang=lang)
    _write_tables(
        distribution_path,
        """
        PRAGMA foreign_keys = ON;
        CREATE TABLE product_catalog (
            product_line TEXT PRIMARY KEY,
            category TEXT NOT NULL,
            owner TEXT NOT NULL,
            risk_tier TEXT NOT NULL,
            commission_rate REAL NOT NULL,
            launch_year INTEGER NOT NULL
        );
        CREATE TABLE regions (
            region TEXT PRIMARY KEY,
            territory TEXT NOT NULL,
            manager TEXT NOT NULL,
            population_m REAL NOT NULL,
            growth_pct REAL NOT NULL
        );
        CREATE TABLE channels (
            channel TEXT PRIMARY KEY,
            channel_type TEXT NOT NULL,
            digital_share REAL NOT NULL,
            avg_cost_ratio REAL NOT NULL
        );
        CREATE TABLE product_channels (
            product_line TEXT NOT NULL REFERENCES product_catalog(product_line),
            channel TEXT NOT NULL REFERENCES channels(channel),
            priority INTEGER NOT NULL,
            PRIMARY KEY (product_line, channel)
        );
        """,
        [
            ("product_catalog", ["product_line", "category", "owner", "risk_tier", "commission_rate", "launch_year"], products),
            ("regions", ["region", "territory", "manager", "population_m", "growth_pct"], regions),
            ("channels", ["channel", "channel_type", "digital_share", "avg_cost_ratio"], channels),
            ("product_channels", ["product_line", "channel", "priority"], product_channels),
        ],
    )

    customer_path = demo_dir / DB_NAMES["customer"].format(lang=lang)
    _write_tables(
        customer_path,
        """
        PRAGMA foreign_keys = ON;
        CREATE TABLE customers (
            customer_id TEXT PRIMARY KEY,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL,
            segment TEXT NOT NULL,
            region TEXT NOT NULL,
            channel TEXT NOT NULL,
            signup_date TEXT NOT NULL,
            lifetime_value REAL NOT NULL,
            risk_score INTEGER NOT NULL
        );
        CREATE TABLE agents (
            agent_id TEXT PRIMARY KEY,
            full_name TEXT NOT NULL,
            region TEXT NOT NULL,
            channel TEXT NOT NULL,
            tenure_years REAL NOT NULL,
            active INTEGER NOT NULL
        );
        CREATE TABLE policies (
            policy_id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL REFERENCES customers(customer_id),
            agent_id TEXT NOT NULL REFERENCES agents(agent_id),
            product_line TEXT NOT NULL,
            status TEXT NOT NULL,
            annual_premium REAL NOT NULL,
            start_date TEXT NOT NULL,
            renewal_date TEXT NOT NULL
        );
        CREATE TABLE claims (
            claim_id TEXT PRIMARY KEY,
            policy_id TEXT NOT NULL REFERENCES policies(policy_id),
            filed_at TEXT NOT NULL,
            paid_amount REAL NOT NULL,
            status TEXT NOT NULL,
            cause TEXT NOT NULL
        );
        CREATE INDEX idx_policies_customer ON policies(customer_id);
        CREATE INDEX idx_claims_policy ON claims(policy_id);
        """,
        [
            ("customers", ["customer_id", "full_name", "email", "segment", "region", "channel", "signup_date", "lifetime_value", "risk_score"], customers),
            ("agents", ["agent_id", "full_name", "region", "channel", "tenure_years", "active"], agents),
            ("policies", ["policy_id", "customer_id", "agent_id", "product_line", "status", "annual_premium", "start_date", "renewal_date"], policies),
            ("claims", ["claim_id", "policy_id", "filed_at", "paid_amount", "status", "cause"], claims),
        ],
    )

    service_path = demo_dir / DB_NAMES["service"].format(lang=lang)
    _write_tables(
        service_path,
        """
        PRAGMA foreign_keys = ON;
        CREATE TABLE tickets (
            ticket_id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL,
            policy_id TEXT NOT NULL,
            opened_at TEXT NOT NULL,
            category TEXT NOT NULL,
            priority TEXT NOT NULL,
            resolved_hours REAL NOT NULL,
            satisfaction INTEGER NOT NULL
        );
        CREATE TABLE interactions (
            interaction_id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL,
            channel TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            minutes REAL NOT NULL,
            outcome TEXT NOT NULL
        );
        CREATE INDEX idx_tickets_customer ON tickets(customer_id);
        CREATE INDEX idx_interactions_customer ON interactions(customer_id);
        """,
        [
            ("tickets", ["ticket_id", "customer_id", "policy_id", "opened_at", "category", "priority", "resolved_hours", "satisfaction"], tickets),
            ("interactions", ["interaction_id", "customer_id", "channel", "occurred_at", "minutes", "outcome"], interactions),
        ],
    )


def _query_rows(db_path, sql):
    conn = sqlite3.connect(str(db_path))
    try:
        conn.row_factory = sqlite3.Row
        return [dict(row) for row in conn.execute(sql).fetchall()]
    finally:
        conn.close()


def _collect_stats(db_path):
    total = _query_rows(db_path, "SELECT SUM(premium_m) AS premium_m, SUM(claims_m) AS claims_m, SUM(prior_m) AS prior_m, SUM(target_m) AS target_m, SUM(new_customers) AS new_customers, AVG(retention_pct) AS retention_pct FROM insurance_sales")[0]
    by_product = _query_rows(db_path, "SELECT product_line, SUM(premium_m) AS premium_m, SUM(claims_m) AS claims_m, AVG(loss_ratio_pct) AS loss_ratio_pct FROM insurance_sales GROUP BY product_line ORDER BY premium_m DESC")
    by_region = _query_rows(db_path, "SELECT region, SUM(premium_m) AS premium_m FROM insurance_sales GROUP BY region ORDER BY premium_m DESC")
    by_channel = _query_rows(db_path, "SELECT channel, SUM(premium_m) AS premium_m FROM insurance_sales GROUP BY channel ORDER BY premium_m DESC")
    by_month = _query_rows(db_path, "SELECT month, SUM(premium_m) AS premium_m FROM insurance_sales GROUP BY month ORDER BY month")
    return {
        "total": total,
        "by_product": by_product,
        "by_region": by_region,
        "by_channel": by_channel,
        "by_month": by_month,
        "worst_product": max(by_product, key=lambda r: r["claims_m"] / r["premium_m"]) if by_product else None,
    }


def _table_count(db_path):
    try:
        return _query_rows(
            db_path,
            "SELECT COUNT(*) AS n FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'",
        )[0]["n"]
    except Exception:
        return 0


def _build_state(db_path, lang, stats, paths=None):
    t = L[lang]
    paths = paths or {"sales": db_path}
    db_paths = {key: Path(value) for key, value in paths.items()}
    now = _now()
    total = stats["total"]["premium_m"] or 0
    claims = stats["total"]["claims_m"] or 0
    prior = stats["total"]["prior_m"] or 0
    target = stats["total"]["target_m"] or 0
    retention = stats["total"]["retention_pct"] or 0
    yoy = (total - prior) * 100.0 / prior if prior else 0
    attainment = total * 100.0 / target if target else 0
    loss_ratio = claims * 100.0 / total if total else 0
    top_product = stats["by_product"][0]["product_line"] if stats["by_product"] else ""
    worst = stats["worst_product"] or {}
    worst_product = worst.get("product_line", "")
    top_region = stats["by_region"][0]["region"] if stats["by_region"] else ""
    top_channel = stats["by_channel"][0]["channel"] if stats["by_channel"] else ""
    best_month = max(stats["by_month"], key=lambda r: r["premium_m"]) if stats["by_month"] else {"month": "", "premium_m": 0}
    low_month = min(stats["by_month"], key=lambda r: r["premium_m"]) if stats["by_month"] else {"month": "", "premium_m": 0}

    queries = [
        {"id": "demo-q0", "name": t["q0"], "sourceId": "demo-src", "sql": _q("SELECT * FROM insurance_sales ORDER BY month_num, product_line, region, channel"), "history": []},
        {"id": "demo-q1", "name": t["q1"], "sourceId": "demo-src", "sql": _q("""
            SELECT month,
                   ROUND(SUM(premium_m), 1) AS premium_m,
                   ROUND(SUM(claims_m), 1) AS claims_m,
                   ROUND(SUM(claims_paid) * 100.0 / SUM(total_premium), 1) AS loss_ratio_pct,
                   ROUND(SUM(total_premium) * 100.0 / SUM(target_premium), 1) AS target_attainment_pct,
                   ROUND((SUM(total_premium) - SUM(prior_year_premium)) * 100.0 / SUM(prior_year_premium), 1) AS yoy_growth_pct,
                   SUM(policies_new + policies_renewal) AS policies
            FROM insurance_sales GROUP BY month ORDER BY month
        """), "history": []},
        {"id": "demo-q2", "name": t["q2"], "sourceId": "demo-src", "sql": _q("""
            SELECT product_line,
                   ROUND(SUM(premium_m), 1) AS premium_m,
                   ROUND(SUM(claims_m), 1) AS claims_m,
                   ROUND(SUM(claims_paid) * 100.0 / SUM(total_premium), 1) AS loss_ratio_pct,
                   ROUND(SUM(commission) * 100.0 / SUM(total_premium), 1) AS commission_ratio_pct,
                   ROUND(SUM(expenses) * 100.0 / SUM(total_premium), 1) AS expense_ratio_pct,
                   ROUND(AVG(retention_pct), 1) AS retention_pct,
                   SUM(lapsed_policies) AS lapsed_policies
            FROM insurance_sales GROUP BY product_line ORDER BY premium_m DESC
        """), "history": []},
        {"id": "demo-q3", "name": t["q3"], "sourceId": "demo-src", "sql": _q("""
            SELECT region, channel,
                   ROUND(SUM(premium_m), 1) AS premium_m,
                   SUM(policies_new) AS new_policies,
                   ROUND(SUM(claims_paid) * 100.0 / SUM(total_premium), 1) AS loss_ratio_pct,
                   ROUND(AVG(retention_pct), 1) AS retention_pct
            FROM insurance_sales GROUP BY region, channel ORDER BY premium_m DESC
        """), "history": []},
        {"id": "demo-q4", "name": t["q4"], "sourceId": "demo-src", "sql": _q("""
            SELECT product_line, region,
                   SUM(lapsed_policies) AS lapsed_policies,
                   ROUND(AVG(retention_pct), 1) AS retention_pct,
                   ROUND(SUM(renewal_premium_m), 1) AS renewal_premium_m,
                   ROUND(SUM(renewal_premium) * 100.0 / SUM(total_premium), 1) AS renewal_share_pct
            FROM insurance_sales GROUP BY product_line, region
            ORDER BY retention_pct ASC, lapsed_policies DESC LIMIT 20
        """), "history": []},
        {"id": "demo-q5", "name": t["q5"], "sourceId": "demo-src", "sql": _q("""
            SELECT s.product_line, t.owner,
                   ROUND(t.annual_target / 1000000.0, 1) AS annual_target_m,
                   ROUND(SUM(s.total_premium) / 1000000.0, 1) AS premium_m,
                   ROUND(SUM(s.total_premium) * 100.0 / t.annual_target, 1) AS attainment_pct,
                   ROUND((SUM(s.total_premium) - t.annual_target) / 1000000.0, 1) AS gap_m
            FROM insurance_sales s JOIN product_targets t ON t.product_line = s.product_line
            GROUP BY s.product_line, t.owner, t.annual_target ORDER BY attainment_pct ASC
        """), "history": []},
        {"id": "demo-q6", "name": t["q6"], "sourceId": "demo-src", "sql": _q("""
            SELECT channel,
                   ROUND(SUM(premium_m), 1) AS premium_m,
                   SUM(new_customers) AS new_customers,
                   SUM(policies_new + policies_renewal) AS policies,
                   ROUND(SUM(commission + expenses) * 100.0 / SUM(total_premium), 1) AS cost_ratio_pct,
                   ROUND(SUM(total_premium) / SUM(policies_new + policies_renewal), 0) AS avg_premium
            FROM insurance_sales GROUP BY channel ORDER BY premium_m DESC
        """), "history": []},
    ]
    for query in queries:
        query["createdAt"] = now
        query["updatedAt"] = now

    pivots = [
        {"id": "demo-pivot-product-month", "name": t["p1"], "queryId": "demo-q0", "rows": ["product_line"], "columns": ["month"], "values": [{"field": "premium_m", "agg": "sum"}], "filters": [], "numberFormat": "compact", "showHeatmap": True, "showTotals": True, "sort": {"by": "row", "index": 0, "dir": "asc"}, "createdAt": now},
        {"id": "demo-pivot-loss", "name": t["p2"], "queryId": "demo-q0", "rows": ["region"], "columns": ["channel"], "values": [{"field": "loss_ratio", "agg": "avg"}], "filters": [], "numberFormat": "percent", "showHeatmap": True, "showTotals": True, "sort": {"by": "row", "index": 0, "dir": "asc"}, "createdAt": now},
        {"id": "demo-pivot-channel", "name": t["p3"], "queryId": "demo-q0", "rows": ["channel"], "values": [{"field": "new_premium_m", "agg": "sum"}, {"field": "renewal_premium_m", "agg": "sum"}], "filters": [], "numberFormat": "compact", "showHeatmap": False, "showTotals": True, "sort": {"by": "row", "index": 0, "dir": "asc"}, "createdAt": now},
    ]

    charts = [
        {"id": "demo-chart-trend", "name": t["c1"], "type": "line", "pivotId": "", "queryId": "demo-q1", "measure": "", "x": "month", "value": "premium_m", "agg": "sum", "series": "", "title": t["c1"], "showLegend": False, "showLabels": False, "stacked": False, "createdAt": now},
        {"id": "demo-chart-mix", "name": t["c2"], "type": "donut", "pivotId": "", "queryId": "demo-q2", "measure": "", "x": "product_line", "value": "premium_m", "agg": "sum", "series": "", "title": t["c2"], "showLegend": True, "showLabels": True, "stacked": False, "createdAt": now},
        {"id": "demo-chart-loss", "name": t["c3"], "type": "bar", "pivotId": "", "queryId": "demo-q3", "measure": "", "x": "region", "value": "loss_ratio_pct", "agg": "avg", "series": "", "title": t["c3"], "showLegend": False, "showLabels": True, "stacked": False, "createdAt": now},
        {"id": "demo-chart-target", "name": t["c4"], "type": "bar", "pivotId": "", "queryId": "demo-q5", "measure": "", "x": "product_line", "value": "attainment_pct", "agg": "avg", "series": "", "title": t["c4"], "showLegend": False, "showLabels": True, "stacked": False, "createdAt": now},
        {"id": "demo-chart-channel", "name": t["c5"], "type": "area", "pivotId": "", "queryId": "demo-q6", "measure": "", "x": "channel", "value": "premium_m", "agg": "sum", "series": "", "title": t["c5"], "showLegend": False, "showLabels": False, "stacked": True, "createdAt": now},
    ]

    widgets = [
        {"id": "demo-w-premium", "type": "kpi", "title": t["kpi_premium"], "queryId": "demo-q1", "kpi": {"field": "premium_m", "agg": "sum", "label": t["kpi_premium"], "caption": t["kpi_cap_premium"]}, "layout": {"x": 0, "y": 0, "w": 3, "h": 2}},
        {"id": "demo-w-loss", "type": "kpi", "title": t["kpi_loss"], "queryId": "demo-q2", "kpi": {"field": "loss_ratio_pct", "agg": "avg", "label": t["kpi_loss"], "caption": t["kpi_cap_loss"]}, "layout": {"x": 3, "y": 0, "w": 3, "h": 2}},
        {"id": "demo-w-target", "type": "kpi", "title": t["kpi_target"], "queryId": "demo-q5", "kpi": {"field": "attainment_pct", "agg": "avg", "label": t["kpi_target"], "caption": t["kpi_cap_target"]}, "layout": {"x": 6, "y": 0, "w": 3, "h": 2}},
        {"id": "demo-w-customers", "type": "kpi", "title": t["kpi_customers"], "queryId": "demo-q6", "kpi": {"field": "new_customers", "agg": "sum", "label": t["kpi_customers"], "caption": t["kpi_cap_customers"]}, "layout": {"x": 9, "y": 0, "w": 3, "h": 2}},
        {"id": "demo-w-trend", "type": "chart", "title": t["c1"], "refId": "demo-chart-trend", "layout": {"x": 0, "y": 2, "w": 6, "h": 5}},
        {"id": "demo-w-mix", "type": "chart", "title": t["c2"], "refId": "demo-chart-mix", "layout": {"x": 6, "y": 2, "w": 6, "h": 5}},
        {"id": "demo-w-pivot", "type": "pivot", "title": t["p1"], "refId": "demo-pivot-product-month", "layout": {"x": 0, "y": 7, "w": 12, "h": 6}},
        {"id": "demo-w-note", "type": "text", "title": t["note_title"], "text": t["note"].format(total=total, yoy=yoy, att=attainment, loss=loss_ratio, ret=retention, top_product=top_product, worst_product=worst_product), "layout": {"x": 0, "y": 13, "w": 12, "h": 2}},
        {"id": "demo-w-loss-chart", "type": "chart", "title": t["c3"], "refId": "demo-chart-loss", "layout": {"x": 0, "y": 15, "w": 4, "h": 5}},
        {"id": "demo-w-target-chart", "type": "chart", "title": t["c4"], "refId": "demo-chart-target", "layout": {"x": 4, "y": 15, "w": 4, "h": 5}},
        {"id": "demo-w-loss-pivot", "type": "pivot", "title": t["p2"], "refId": "demo-pivot-loss", "layout": {"x": 8, "y": 15, "w": 4, "h": 5}},
    ]

    dashboard = {
        "id": "demo-dashboard",
        "name": t["dash"],
        "description": t["dash_desc"],
        "widgets": widgets,
        "createdAt": now,
        "updatedAt": now,
    }

    if lang == "zh":
        sections = [
            {
                "title": t["sec_summary"],
                "prompt": "总结核心结果，以及对管理层最重要的含义。",
                "content": (
                    "**2025 年概览：** 保费达到 **¥{total:.1f}M**，同比增长 **{yoy:+.1f}%**，完成年度目标的 **{att:.1f}%**。"
                    "赔付率为 **{loss:.1f}%**，续保率为 **{ret:.1f}%**。**{top_product}** 是最大产品线；"
                    "**{worst_product}** 需要做赔付复盘。"
                ).format(total=total, yoy=yoy, att=attainment, loss=loss_ratio, ret=retention, top_product=top_product, worst_product=worst_product),
            },
            {
                "title": t["sec_growth"],
                "prompt": "量化全年保费增长，并指出最强和最弱的月份。",
                "content": (
                    "- {best} 是保费最高的月份，达到 **¥{best_m:.1f}M**；{low} 最低，为 **¥{low_m:.1f}M**。\n"
                    "- 一季度与四季度贡献了年末冲刺；二月的回落与春节假期一致。\n"
                    "- 增长主要由 {top_channel} 驱动，其保费占比最高。"
                ).format(best=best_month["month"], best_m=best_month["premium_m"], low=low_month["month"], low_m=low_month["premium_m"], top_channel=top_channel),
            },
            {
                "title": t["sec_product"],
                "prompt": "按保费、赔付率和成本率对比各产品。",
                "content": (
                    "- **{top_product}** 保费贡献最高；**{worst_product}** 赔付率最高，为 **{worst_loss:.1f}%**。\n"
                    "- 健康险与重疾险的赔付结构较高；年金险和投连险盈利性更好，但对市场更敏感。\n"
                    "- 佣金与费用率在代理人和银保渠道最高。"
                ).format(top_product=top_product, worst_product=worst_product, worst_loss=(worst.get("loss_ratio_pct") or 0)),
            },
            {
                "title": t["sec_region"],
                "prompt": "对区域和渠道排序，并识别集中度。",
                "content": (
                    "- **{top_region}** 是最大区域；**{top_channel}** 是最大渠道。\n"
                    "- 区域表现与人口和代理人密度相关；西南地区渗透率较低但增长潜力较大。\n"
                    "- 数字渠道的新客户获取效率最高，代理人和银保渠道贡献的保费最大。"
                ).format(top_region=top_region, top_channel=top_channel),
            },
            {
                "title": t["sec_risk"],
                "prompt": "揭示赔付、流失和集中度风险。",
                "content": (
                    "- 组合赔付率为 **{loss:.1f}%**；风险最高的产品是 **{worst_product}**。健康险和重疾险对赔付通胀更敏感。\n"
                    "- 续保率为 **{ret:.1f}%**；续保观察清单列出了低于组合平均的产品和区域。\n"
                    "- 保费集中度较高：最大产品和最大区域合计占比较高。"
                ).format(loss=loss_ratio, worst_product=worst_product, ret=retention),
            },
            {
                "title": t["sec_actions"],
                "prompt": "给出三到五条按优先级排序、可衡量影响的具体行动。",
                "content": (
                    "1. **对 {worst_product} 重新定价或核保** — 目标赔付率下降 2–3 个百分点；按月监控。\n"
                    "2. **在财富渠道增长年金险和投连险** — 利润率最高且目标缺口最大。\n"
                    "3. **在续保率最低的区域启动续保活动** — 目标提升 1–2 个百分点。\n"
                    "4. **将数字渠道获客转向健康险和意外险组合** — 降低获客成本，提升新客户数。\n"
                    "5. **复盘代理人和银保渠道成本率** — 在当前保费规模下，1 个百分点的佣金效率约等于 ¥{saving:.1f}M。"
                ).format(worst_product=worst_product, saving=total * 0.01),
            },
        ]
    else:
        sections = [
            {
                "title": t["sec_summary"],
                "prompt": "Summarize the headline result and the most important implication for leadership.",
                "content": (
                    "**2025 headline:** premium reached **¥{total:.1f}M**, {yoy:+.1f}% year over year, at **{att:.1f}%** of target. "
                    "The loss ratio was **{loss:.1f}%** and retention **{ret:.1f}%**. "
                    "**{top_product}** is the largest line; **{worst_product}** needs a claims review."
                ).format(total=total, yoy=yoy, att=attainment, loss=loss_ratio, ret=retention, top_product=top_product, worst_product=worst_product),
            },
            {
                "title": t["sec_growth"],
                "prompt": "Quantify premium growth over the year and identify the strongest and weakest months.",
                "content": (
                    "- {best} was the strongest month at **¥{best_m:.1f}M**; {low} was the weakest at **¥{low_m:.1f}M**.\n"
                    "- Q1 and Q4 carried the year-end push; the February dip is consistent with the Chinese New Year break.\n"
                    "- Growth was driven by {top_channel}, which contributed the largest share of premium."
                ).format(best=best_month["month"], best_m=best_month["premium_m"], low=low_month["month"], low_m=low_month["premium_m"], top_channel=top_channel),
            },
            {
                "title": t["sec_product"],
                "prompt": "Compare products by premium, loss ratio and cost ratios.",
                "content": (
                    "- **{top_product}** leads premium; **{worst_product}** has the highest loss ratio at **{worst_loss:.1f}%**.\n"
                    "- Health and critical-illness products carry structurally higher claims; annuity and investment-linked products are more profitable but more sensitive to market conditions.\n"
                    "- Commission and expense ratios are highest in agency and bancassurance."
                ).format(top_product=top_product, worst_product=worst_product, worst_loss=(worst.get("loss_ratio_pct") or 0)),
            },
            {
                "title": t["sec_region"],
                "prompt": "Rank regions and channels and identify concentration.",
                "content": (
                    "- **{top_region}** is the largest region; **{top_channel}** is the largest channel.\n"
                    "- Regional performance follows population and agency density; the southwest is under-penetrated but growing.\n"
                    "- Digital has the highest new-customer count per policy, while agency and bancassurance carry the largest premium."
                ).format(top_region=top_region, top_channel=top_channel),
            },
            {
                "title": t["sec_risk"],
                "prompt": "Surface claims, lapse and concentration risks.",
                "content": (
                    "- The group loss ratio is **{loss:.1f}%**; the highest-risk product is **{worst_product}**. "
                    "Claims inflation would hit margin faster in health and critical illness.\n"
                    "- Retention is **{ret:.1f}%**; the renewal watchlist highlights products and regions below the group average.\n"
                    "- Premium concentration is meaningful: the top product and top region together account for a large share of the book."
                ).format(loss=loss_ratio, worst_product=worst_product, ret=retention),
            },
            {
                "title": t["sec_actions"],
                "prompt": "Give three to five specific, prioritized actions with expected impact.",
                "content": (
                    "1. **Reprice or re-underwrite {worst_product}** — target loss ratio −2 to −3 pts; monitor monthly.\n"
                    "2. **Grow annuity and investment-linked** in the wealth channel — highest margin and target headroom.\n"
                    "3. **Launch a renewal campaign** in the lowest-retention region — recover 1–2 pts of retention.\n"
                    "4. **Shift digital acquisition** toward health and accident bundles — lower acquisition cost, higher new-customer count.\n"
                    "5. **Review agency and bancassurance cost ratios** — 1 pt of commission efficiency is worth ~¥{saving:.1f}M at current premium."
                ).format(worst_product=worst_product, saving=total * 0.01),
            },
        ]

    analysis = {
        "id": "demo-analysis",
        "name": t["analysis"],
        "goal": t["analysis_goal"],
        "subtitle": t["dash_desc"],
        "queryId": "demo-q0",
        "sourceId": "demo-src",
        "templateId": "",
        "model": "deepseek",
        "sections": sections,
        "attachments": [
            {"type": "pivot", "id": "demo-pivot-product-month"},
            {"type": "chart", "id": "demo-chart-trend"},
            {"type": "dashboard", "id": "demo-dashboard"},
        ],
        "createdAt": now,
        "updatedAt": now,
    }

    automation = {
        "id": "demo-automation",
        "name": t["auto"],
        "description": t["auto_desc"],
        "trigger": {"type": "monthly", "day": 1, "time": "08:00"},
        "steps": [
            {"type": "refresh_source", "assetId": "demo-q0"},
            {"type": "refresh_pivot", "assetId": "demo-pivot-product-month"},
            {"type": "refresh_chart", "assetId": "demo-chart-trend"},
            {"type": "export_dashboard", "assetId": "demo-dashboard", "format": "html"},
            {"type": "export_analysis", "assetId": "demo-analysis", "format": "html"},
            {"type": "notify"},
        ],
        "enabled": False,
        "lastRun": {"at": "2025-12-01T08:00:00Z", "status": "ok", "message": t["auto_log"]},
        "nextRun": None,
        "logs": [
            {"at": "2025-12-01T08:00:00Z", "status": "ok", "message": t["auto_log"]},
            {"at": "2025-11-01T08:00:00Z", "status": "ok", "message": t["auto_notify"]},
        ],
        "createdAt": now,
    }

    sources = [
        ("demo-src", t["source"], db_paths.get("sales", db_path)),
        ("demo-customer", t["source_customer"], db_paths.get("customer")),
        ("demo-distribution", t["source_distribution"], db_paths.get("distribution")),
        ("demo-service", t["source_service"], db_paths.get("service")),
    ]
    source_list = []
    for source_id, source_name, source_path in sources:
        if not source_path:
            continue
        source_list.append({
            "id": source_id,
            "name": source_name,
            "kind": "sqlite",
            "path": str(source_path),
            "dialect": "SQLite",
            "status": "connected",
            "tableCount": _table_count(source_path),
            "createdAt": now,
        })

    return {
        "version": 1,
        "savedAt": now,
        "sources": source_list,
        "queries": queries,
        "pivots": pivots,
        "charts": charts,
        "dashboards": [dashboard],
        "analyses": [analysis],
        "analysesTemplates": [],
        "automations": [automation],
        "settings": {
            "activeTab": "sql",
            "aiOpen": False,
            "aiModel": "deepseek",
            "sidebarWidth": 258,
            "numberFormat": "auto",
            "activeSourceId": "demo-src",
            "activeQueryId": "demo-q1",
            "activePivotId": "demo-pivot-product-month",
            "activeChartId": "demo-chart-trend",
            "activeDashboardId": "demo-dashboard",
            "activeAnalysisId": "demo-analysis",
            "activeAutomationId": "demo-automation",
        },
        "ui": {"demo": True, "lang": lang},
    }


def _ensure_demo(folder, lang="zh"):
    lang = _lang(lang)
    root = Path(folder or ".").expanduser().resolve()
    if not root.is_dir():
        raise ValueError("Workspace folder not found: %s" % root)
    demo_dir = root / ".kungfu-studio" / DEMO_DIR
    demo_dir.mkdir(parents=True, exist_ok=True)
    paths = {key: demo_dir / template.format(lang=lang) for key, template in DB_NAMES.items()}
    db_path = paths["sales"]
    marker = demo_dir / ("insurance_sales_2025_%s.v%d.json" % (lang, DEMO_VERSION))
    if not all(path.is_file() for path in paths.values()) or not marker.is_file():
        rows = _generate_rows(lang)
        _write_database(db_path, rows, lang)
        _write_related_databases(demo_dir, rows, lang)
        marker.write_text(
            json.dumps(
                {"version": DEMO_VERSION, "lang": lang, "rows": len(rows), "databases": sorted(paths)},
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    stats = _collect_stats(db_path)
    state = _build_state(db_path, lang, stats, paths)
    row_count = _query_rows(db_path, "SELECT COUNT(*) AS n FROM insurance_sales")[0]["n"]
    return {
        "state": state,
        "lang": lang,
        "root": str(demo_dir),
        "dbPath": str(db_path),
        "dbPaths": {key: str(value) for key, value in paths.items()},
        "rowCount": row_count,
        "generatedAt": _now(),
    }


# Serialise demo generation: two concurrent requests could otherwise race on the same
# .kungfu-studio/demo temp files and marker.
_DEMO_LOCK = threading.Lock()


def ensure_demo(folder, lang="zh"):
    with _DEMO_LOCK:
        return _ensure_demo(folder, lang)
