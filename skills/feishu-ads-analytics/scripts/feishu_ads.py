"""Build an advertising reporting template and import verified daily metrics."""

from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
import json
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

MARKET = "国家|地区"
FILTER_DATE = "看板筛选日期"
RECENT = "录入日期范围"
CTR = "Meta点击率（%）"
KEYS = {"日表": "日期", "周表": "周开始", "月表": "月份"}
LABELS = {"日表": "日度", "周表": "周度", "月表": "月度"}
GROUPS = {
    "安装对比（次）": ("Meta安装", "苹果后台安装", "AppsFlyer安装"),
    "订阅对比（次）": ("Meta订阅", "苹果后台订阅", "AppsFlyer订阅"),
    "收入对比（USD）": ("Meta订阅归因收入(USD)", "苹果后台订阅收入(USD)", "AppsFlyer收入(USD)"),
    "花费对比（USD）": ("Meta花费(USD)", "AppsFlyer花费(USD)"),
    "Meta点击率（%）": (CTR,),
}
CLICKS = "Meta点击数"
IMPRESSIONS = "Meta展示数"
MEASURES = tuple(field for group in GROUPS.values() for field in group if field != CTR) + (CLICKS, IMPRESSIONS)
MONTH_IMPORTS = {
    "AppsFlyer安装": "AppsFlyer月度安装",
    "AppsFlyer花费(USD)": "AppsFlyer月度花费(USD)",
    "AppsFlyer收入(USD)": "AppsFlyer月度LTV收入(USD)",
}


def as_json(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def metric_def(name):
    return {"name": name, "type": "number",
            "style": {"type": "plain", "precision": 2 if "(USD)" in name else 0, "thousands_separator": True}}


def formula(name, expression):
    return {"name": name, "type": "formula", "expression": expression}


def date_expr(field):
    return f'DATE(VALUE(LEFT([{field}],4)),VALUE(MID([{field}],6,2)),VALUE(RIGHT([{field}],2)))'


def day_number(ref):
    return f'VALUE(SUBSTITUTE(LEFT({ref},10),"-",""))'


def rollup(field, table):
    same_market = f'(CurrentValue.[{MARKET}]&"")=([{MARKET}]&"")'
    current_date = "CurrentValue.[日期]"
    if table == "周表":
        day = day_number(current_date)
        within = f'{day}>={day_number("[周开始]")}&&{day}<={day_number("[周结束]")}'
    else:
        within = f'LEFT({current_date},7)=LEFT([月份],7)'
    samples = f'[日表].FILTER({same_market}&&{within}&&ISNUMBER(CurrentValue.[{field}])).[{field}]'
    fallback = '""'
    imported = MONTH_IMPORTS.get(field) if table == "月表" else None
    if imported and field != "AppsFlyer收入(USD)":
        fallback = f'IF(ISNUMBER([{imported}]),[{imported}],"")'
    expression = f'IF({samples}.COUNTA()>0,{samples}.SUM(),{fallback})'
    if imported and field == "AppsFlyer收入(USD)":
        # A historical full-month import remains visible if daily coverage is partial.
        expression = f'IF(ISNUMBER([{imported}]),[{imported}],{expression})'
    return formula(f"{field}（自动）", expression)


def template(markets):
    result = {}
    for table, key in KEYS.items():
        is_daily = table == "日表"
        text_fields = [{"name": key, "type": "text"},
                       {"name": MARKET, "type": "select", "multiple": False,
                        "options": [{"name": market} for market in markets]}]
        fields = list(text_fields)
        view_conditions = []
        if is_daily:
            fields.extend(metric_def(name) for name in MEASURES)
            fields.extend([
                formula(FILTER_DATE, f'IF([{key}]="","",{date_expr(key)})'),
                formula(RECENT, f'IF([{key}]="","",IF(AND([{FILTER_DATE}]>=TODAY()-6,[{FILTER_DATE}]<TODAY()+1),"最近7天",""))'),
            ])
        else:
            if table == "周表":
                fields.append({"name": "周结束", "type": "text"})
            fields.append({"name": FILTER_DATE, "type": "datetime", "style": {"format": "yyyy-MM-dd"}})
            if table == "月表":
                fields.extend(metric_def(name) for name in MONTH_IMPORTS.values())
            fields.extend(rollup(name, table) for name in MEASURES)
            view_conditions = [[FILTER_DATE, "<", "Tomorrow"]]
        suffix = "" if is_daily else "（自动）"
        clicks, impressions = f"[{CLICKS}{suffix}]", f"[{IMPRESSIONS}{suffix}]"
        fields.append(formula(CTR, f'IF(AND(ISNUMBER({clicks}),ISNUMBER({impressions}),{impressions}>0),ROUND({clicks}/{impressions}*100,2),"")'))
        charts = []
        views = []
        axis = {"日表": "图表日期", "周表": "图表周开始", "月表": "图表月份"}[table]
        label = f"LEFT([{key}],7)" if table == "月表" else f"[{key}]"
        data_present = ",".join(f'ISNUMBER([{name}{suffix}])' for name in MEASURES)
        fields.append(formula(axis, f'IF([{key}]="","",IF(AND([{FILTER_DATE}]<TODAY()+1,OR({data_present})),{label},""))'))
        for market in markets:
            market_filter = [MARKET, "==", [market]]
            views.append({"name": market, "filter": {"logic": "and", "conditions": [market_filter, *view_conditions]}})
            if is_daily:
                views.append({"name": f"{market} · 最近7天",
                              "filter": {"logic": "and", "conditions": [market_filter, [RECENT, "==", "最近7天"]]}})
            for title, measures in GROUPS.items():
                series = [{"field_name": CTR, "rollup": "AVERAGE"} if field == CTR else
                          {"field_name": f"{field}{suffix}", "rollup": "SUM"} for field in measures]
                charts.append({"name": f"{market} · {LABELS[table]}{title}", "data": {
                    "table_name": table,
                    "filter": {"conjunction": "and", "conditions": [
                        {"field_name": MARKET, "operator": "is", "value": market},
                        {"field_name": axis, "operator": "isNotEmpty"},
                    ]},
                    "group_by": [{"field_name": axis, "mode": "integrated", "sort": {"order": "asc", "type": "group"}}],
                    "series": series,
                }})
        result[table] = {"fields": fields, "views": views, "charts": charts, "axes": axis}
    return result


def period_start(day, table):
    if table == "周表":
        return day - timedelta(days=day.weekday())
    return day.replace(day=1)


def scaffold(table, start, market):
    row = {KEYS[table]: start.isoformat(), MARKET: [market], FILTER_DATE: f"{start} 00:00"}
    if table == "周表":
        row["周结束"] = (start + timedelta(days=6)).isoformat()
    return row


def normalize_rows(rows, markets):
    source, seen = {}, set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("每日明细须为对象")
        unknown = set(row) - {KEYS["日表"], MARKET, *MEASURES}
        if unknown:
            raise ValueError(f"无法识别的日表字段 {sorted(unknown)}")
        day, market = row.get("日期"), row.get(MARKET)
        if not isinstance(day, str) or date.fromisoformat(day).isoformat() != day:
            raise ValueError("日期请用 YYYY-MM-DD")
        if market not in markets:
            raise ValueError(f"日表没有对应市场选项 {market}")
        key = (day, market)
        if key in seen:
            raise ValueError(f"请先汇总重复的日期和市场 {key}")
        seen.add(key)
        values = {}
        for name in MEASURES:
            raw = row.get(name)
            if raw is None or str(raw).strip().casefold() in ("", "n/a"):
                continue
            try:
                value = Decimal(str(raw))
            except InvalidOperation as error:
                raise ValueError(f"{key} {name} 无法识别为数字") from error
            amount = "(USD)" in name
            if not value.is_finite() or (not amount and (value < 0 or value != int(value))):
                raise ValueError(f"{key} {name} 数值不符合指标口径")
            values[name] = float(value) if amount else int(value)
        if values:
            source[key] = values
    return source


def equal(a, b):
    return a not in (None, "") and abs(Decimal(str(a)) - Decimal(str(b))) < Decimal("0.00000001")


def plan_updates(live, source):
    creates, updates, conflicts = [], [], []
    for (day, market), values in sorted(source.items()):
        record_id, existing = live.get((day, market), (None, {}))
        changes = {}
        for field, value in values.items():
            current = existing.get(field)
            if current in (None, ""):
                changes[field] = value
            elif not equal(current, value):
                conflicts.append((day, market, field))
        if changes and record_id:
            updates.append((record_id, changes))
        elif changes:
            creates.append({"日期": day, MARKET: [market], **changes})
    return creates, updates, conflicts


class Feishu:
    def __init__(self, base_token, profile, cli, identity):
        self.args = [cli, *(["--profile", profile] if profile else []), "base"]
        self.scope = ["--base-token", base_token, "--as", identity]

    def call(self, action, *argv, table=None):
        scope = self.scope + (["--table-id", table] if table else [])
        result = subprocess.run([*self.args, action, *scope, *argv],
                                text=True, capture_output=True, timeout=120)
        try:
            receipt = json.loads(result.stdout or result.stderr)
        except json.JSONDecodeError as error:
            raise RuntimeError(f"{action} 返回无效 JSON，退出码 {result.returncode}") from error
        if result.returncode or not receipt.get("ok"):
            problem = receipt.get("error", {})
            raise RuntimeError(f"{action} 失败 {problem.get('code', problem.get('subtype', result.returncode))}")
        return receipt.get("data") or {}

    def tables(self):
        return {item["table_name"]: item["table_id"] for item in self.call("+table-list")["items"]}

    def fields(self, table):
        return {item["name"]: item for item in self.call("+field-list", table=table)["fields"]}

    def records(self, table, key, fields=()):
        projection = [arg for name in (key, MARKET, *fields) for arg in ("--field-id", name)]
        index, offset = {}, 0
        while True:
            page = self.call("+record-list", "--format", "json", "--limit", "200", "--offset", str(offset),
                             *projection, table=table)
            if len(page["data"]) != len(page["record_id_list"]):
                raise RuntimeError("飞书记录和 ID 数量不一致")
            for record, raw in zip(page["record_id_list"], page["data"]):
                row = dict(zip(page["fields"], raw))
                if row.get(key) in ("", None) and row.get(MARKET) in ("", None, []):
                    continue
                market = row.get(MARKET)
                if not row.get(key) or not isinstance(market, list) or len(market) != 1:
                    raise ValueError(f"{key} 或市场缺失，检查记录 {record}")
                pair = (str(row[key])[:10], market[0])
                if pair in index:
                    raise ValueError(f"飞书有重复日期和市场 {pair}")
                index[pair] = (record, row)
            if not page.get("has_more"):
                return index
            if not page["data"]:
                raise RuntimeError("飞书分页未前进")
            offset += len(page["data"])

    def write(self, table, rows, create):
        key, action = ("create_records", "+record-batch-create") if create else ("update_records", "+record-batch-update")
        for offset in range(0, len(rows), 80):
            batch = rows[offset:offset+80]
            receipt = self.call(action, "--json", as_json({key: batch if create else dict(batch)}), table=table)
            if receipt.get("ignored_fields") or (create and len(receipt.get("record_id_list", [])) != len(batch)):
                raise RuntimeError(f"{action} 批次返回数量或字段异常")


def prepare_views(api, table, key, targets):
    names_by_id = {field["id"]: name for name, field in api.fields(table).items() if "id" in field}
    known = {view["name"]: view for view in api.call("+view-list", table=table)["views"]}
    for target in targets:
        name, desired = target["name"], target["filter"]
        if name not in known:
            api.call("+view-create", "--json", as_json({"name": name, "type": "grid"}), table=table)
            known = {v["name"]: v for v in api.call("+view-list", table=table)["views"]}
        view = known[name]
        if view["type"] != "grid":
            raise ValueError(f"已有同名且不同类型的视图 {name}")
        args = ("--view-id", view["id"])
        current = api.call("+view-get-filter", *args, table=table).get("filter") or {}
        if not current.get("conditions"):
            api.call("+view-set-filter", *args, "--json", as_json(desired), table=table)
        else:
            normalized = [[names_by_id.get(rule[0], rule[0]), *rule[1:]] for rule in current["conditions"]]
            if current.get("logic", "and") != "and" or sorted(map(as_json, normalized)) != sorted(map(as_json, desired["conditions"])):
                raise ValueError(f"已有视图筛选有差异 {name}，检查配置后再继续")
        sort = api.call("+view-get-sort", *args, table=table).get("sort") or []
        if not sort:
            api.call("+view-set-sort", *args, "--json", as_json({"sort_config": [{"field": key, "desc": True}]}), table=table)
        elif names_by_id.get(sort[0]["field"], sort[0]["field"]) != key or sort[0].get("desc") is not True:
            raise ValueError(f"已有视图排序有差异 {name}，检查配置后再继续")


def setup_tables(api, layout):
    tables = api.tables()
    for name, spec in layout.items():
        if name not in tables:
            fields = [field for field in spec["fields"] if field["type"] != "formula"]
            api.call("+table-create", "--name", name, "--fields", as_json(fields),
                     "--view", as_json({"name": spec["views"][0]["name"], "type": "grid"}))
            tables = api.tables()
        table = tables[name]
        live = api.fields(table)
        missing = []
        for expected in spec["fields"]:
            have = live.get(expected["name"])
            if not have:
                missing.append(expected)
            elif have["type"] != expected["type"]:
                raise ValueError(f"{name} 的 {expected['name']} 类型与模板不符")
            elif expected["type"] == "select":
                options = {item["name"] for item in have["options"]}
                if not {item["name"] for item in expected["options"]} <= options:
                    raise ValueError(f"{name} 的市场选项不全，请在飞书添加所需市场")
            elif expected["type"] == "formula" and have.get("expression") != expected["expression"]:
                raise ValueError(f"{name} 的 {expected['name']} 已有不同公式，请先核对")
        simple = [field for field in missing if field["type"] != "formula"]
        if simple:
            api.call("+field-create", "--json", as_json(simple), table=table)
        computed = [field for field in missing if field["type"] == "formula"]
        if computed:
            api.call("+field-create", "--i-have-read-guide", "--json", as_json(computed), table=table)
        if not set(field["name"] for field in spec["fields"]) <= api.fields(table).keys():
            raise RuntimeError(f"{name} 字段回读不完整")
        prepare_views(api, table, KEYS[name], spec["views"])
    return tables


def chart_signature(config):
    filters = config.get("filter") or {}
    conditions = []
    for condition in filters.get("conditions", []):
        field, value = condition["field_name"], condition.get("value")
        if field == MARKET and isinstance(value, list) and len(value) == 1:
            value = value[0]
        conditions.append(as_json([field, condition["operator"], value]))
    return (
        config.get("table_name"), filters.get("conjunction", "and"), sorted(conditions),
        [(item["field_name"], item["rollup"]) for item in config.get("series", [])],
        [(item["field_name"], item.get("sort", {}).get("order", "asc")) for item in config.get("group_by", [])],
    )


def create_charts(api, layout):
    boards = {item["name"]: item["dashboard_id"] for item in api.call("+dashboard-list")["items"]}
    for table, spec in layout.items():
        name = LABELS[table] + "数据看板"
        board = boards.get(name)
        if not board:
            board = api.call("+dashboard-create", "--name", name)["dashboard_id"]
        listing = api.call("+dashboard-block-list", "--dashboard-id", board, "--page-size", "100")
        if listing.get("has_more"):
            raise ValueError(f"{name} 图表超过一次读取上限，请先核对已有图表")
        known = {item["name"]: item for item in listing["items"]}
        for chart in spec["charts"]:
            name = chart["name"]
            if name in known:
                existing = api.call("+dashboard-block-get", "--dashboard-id", board,
                                    "--block-id", known[name]["block_id"])["block"]["data_config"]
                if chart_signature(existing) != chart_signature(chart["data"]):
                    raise ValueError(f"已有同名图表配置有差异 {name}")
                continue
            api.call("+dashboard-block-create", "--dashboard-id", board, "--name", name,
                     "--type", "line", "--data-config", as_json(chart["data"]))


def seed(api, tables, days_markets):
    pending = {}
    markets = {market for _, market in days_markets}
    for table in ("周表", "月表"):
        key = KEYS[table]
        allowed = {item["name"] for item in api.fields(tables[table])[MARKET]["options"]}
        if missing := markets - allowed:
            raise ValueError(f"{table} 缺少市场选项 {sorted(missing)}")
        existing = api.records(tables[table], key)
        pairs = {(period_start(day, table), market) for day, market in days_markets}
        pending[table] = [scaffold(table, day, market) for day, market in sorted(pairs)
                          if (day.isoformat(), market) not in existing]
    for table, rows in pending.items():
        api.write(tables[table], rows, True)


def read_ndjson(path):
    if path == "-":
        return [json.loads(line) for line in sys.stdin if line.strip()]
    with open(path, encoding="utf-8-sig") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def sync(api, tables, raw, apply):
    table = tables["日表"]
    market = api.fields(table)[MARKET]
    data = normalize_rows(raw, {item["name"] for item in market["options"]})
    if not data:
        print(as_json({"source_rows": 0}))
        return
    fields = sorted(set().union(*data.values()))
    existing = api.records(table, KEYS["日表"], fields)
    create, update, conflicts = plan_updates(existing, data)
    print(as_json({"source_rows": len(data), "create": len(create), "update": len(update),
                   "kept_differences": conflicts, "applied": apply}), flush=True)
    if not apply:
        return
    seed(api, tables, {(date.fromisoformat(day), market) for day, market in data})
    api.write(table, create, True)
    api.write(table, update, False)
    preserved = set(conflicts)
    for delay in (0, 2, 5):
        if delay:
            time.sleep(delay)
        after = api.records(table, KEYS["日表"], fields)
        missing = [(*pair, field) for pair, metrics in data.items() for field, value in metrics.items()
                   if (*pair, field) not in preserved and not equal(after.get(pair, (None, {}))[1].get(field), value)]
        if not missing:
            print(as_json({"verified_rows": len(data), "kept_differences": len(preserved)}))
            return
    raise RuntimeError(f"日表回读不一致 {missing[:8]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "setup", "seed", "sync"))
    parser.add_argument("--base-token", help="使用者自己的 Base 标识")
    parser.add_argument("--market", action="append", help="可重复指定")
    parser.add_argument("--profile")
    parser.add_argument("--cli", default="lark-cli")
    parser.add_argument("--as", dest="identity", choices=("user", "bot"), default="user")
    parser.add_argument("--timezone", default="Asia/Shanghai")
    parser.add_argument("--from", dest="first", type=date.fromisoformat)
    parser.add_argument("--to", dest="last", type=date.fromisoformat)
    parser.add_argument("--input", default="-", help="规范化 NDJSON 的路径或 -")
    parser.add_argument("--apply", action="store_true", help="写入前先确认目标 Base")
    args = parser.parse_args()
    markets = args.market or ["台湾", "美国"]
    if len(markets) != len(set(markets)) or any(not name.strip() or name != name.strip() for name in markets):
        parser.error("市场名称需非空且不重复")
    if args.action == "plan" or (args.action == "setup" and not args.apply):
        print(json.dumps(template(markets), ensure_ascii=False, indent=2))
        return
    if not args.base_token:
        parser.error("指定 --base-token")
    api = Feishu(args.base_token, args.profile, args.cli, args.identity)
    try:
        if args.action == "sync":
            sync(api, api.tables(), read_ndjson(args.input), args.apply)
            return
        today = datetime.now(ZoneInfo(args.timezone)).date()
        first, last = args.first or today, args.last or today + timedelta(days=365)
        if first > last:
            parser.error("--from 不得晚于 --to")
        if args.action == "seed" and not args.apply:
            print(as_json({"markets": markets, "from": first.isoformat(), "to": last.isoformat()}))
            return
        days = {(first + timedelta(days=i), market) for i in range((last-first).days+1) for market in markets}
        layout = template(markets)
        tables = setup_tables(api, layout) if args.action == "setup" else api.tables()
        seed(api, tables, days)
        if args.action == "setup":
            create_charts(api, layout)
        print(as_json({"tables": sorted(KEYS), "seeded_from": first.isoformat(), "seeded_to": last.isoformat()}))
    except (ValueError, RuntimeError, KeyError, OSError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
