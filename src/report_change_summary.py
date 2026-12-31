"""3レポート（東海・NS専門・オキニラブ）の追加・削除件数と高得点の追加分を要約する。

Git の HEAD と作業ツリーのデータファイルを比較し、LINE 通知用のテキストを標準出力へ出す。
"""
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[1]
MAX_HIGHLIGHTS = 10
PAGES_BASE = "https://daichoco.github.io/heaven/"
TOKAI_MIN_TOTAL = 80
NS_MIN_TOTAL = 80
NS_MIN_DIMENSION = 90
NS_MIN_REPEAT = 2
OKINILOVE_MIN_STARS = 4
OKINILOVE_MAX_AGE = 30
NS_TOTAL_KEY = "総合満足度（点数）"
NS_REPEAT_KEY = "姫のリピート"
NS_PERSON_PLAY_SCORE_KEYS = (
    ("姫の顔（点数）", "顔"),
    ("スタイル（点数）", "スタイル"),
    ("姫の性格・接客（点数）", "接客"),
    ("おっぱい（点数）", "おっぱい"),
    ("膣の具合（点数）", "膣"),
    ("姫の感度（点数）", "感度"),
    ("プレイ満足度（点数）", "プレイ"),
)


def tokai_key(r):
    return (r.get("url"), r.get("shop_name"), r.get("name"))


def ns_key(r):
    return (r.get("post_id"), r.get("name"))


def okinilove_key(r):
    return (r.get("report_url"), r.get("girl_name"))


def stars(r):
    match = re.search(r"[★☆]+", str(r.get("evaluations", "")))
    return match.group().count("★") if match else 0


def tokai_high(r):
    total = r.get("total_point")
    return (
        isinstance(total, (int, float))
        and total >= TOKAI_MIN_TOTAL
        and str(r.get("repeat", "")).startswith("返す")
    )


def tokai_highlight(r, report_urls):
    return tokai_high(r) and r.get("url") in report_urls


def ns_high(r):
    details = r.get("details")
    if not isinstance(details, dict):
        details = {}
    total = ns_score(details.get(NS_TOTAL_KEY))
    repeat = ns_repeat_count(details.get(NS_REPEAT_KEY))
    return (
        (total is not None and total >= NS_MIN_TOTAL)
        or any(
            (dimension := ns_score(details.get(key))) is not None
            and dimension >= NS_MIN_DIMENSION
            for key, _ in NS_PERSON_PLAY_SCORE_KEYS
        )
        or (repeat is not None and repeat >= NS_MIN_REPEAT)
    )


def ns_score(value):
    match = re.search(r"\d+", str(value or ""))
    return int(match.group()) if match else None


def ns_repeat_count(value):
    match = re.match(r"\s*(\d+)\s*回", str(value or ""))
    return int(match.group(1)) if match else None


def okinilove_high(r):
    age = r.get("age")
    if age is None or not re.fullmatch(r"[0-9]+", str(age).strip()):
        return False
    return int(age) <= OKINILOVE_MAX_AGE and stars(r) >= OKINILOVE_MIN_STARS


def person_link(page, record_url):
    """レポートページ内の該当記事を開くリンク。"""
    record_url = str(record_url or "").strip()
    try:
        parsed = urlsplit(record_url)
    except ValueError:
        return ""
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return ""
    return f"{PAGES_BASE}{page}?{urlencode({'record': record_url})}"


def with_link(label, page, record_url):
    link = person_link(page, record_url)
    return f"{label}\n  レポート: {link}" if link else label


def tokai_label(r):
    label = f"{r.get('shop_name', '')} {r.get('name', '')} 総合{r.get('total_point')}点"
    return with_link(label, "tokai_final_report.html", r.get("url"))


def ns_label(r):
    details = r.get("details")
    if not isinstance(details, dict):
        details = {}
    signals = []
    total = ns_score(details.get(NS_TOTAL_KEY))
    if total is not None:
        signals.append(f"総合{total}点")
    signals.extend(
        f"{label}{value}点"
        for key, label in NS_PERSON_PLAY_SCORE_KEYS
        if (value := ns_score(details.get(key))) is not None and value >= NS_MIN_DIMENSION
    )
    repeat = details.get(NS_REPEAT_KEY, "")
    count = ns_repeat_count(repeat)
    if count is not None and count >= NS_MIN_REPEAT:
        signals.append(f"リピート{repeat}")
    label = f"{r.get('shop_name', '')} {r.get('name', '')} {' / '.join(signals)}".rstrip()
    return with_link(label, "ns_senmon_report.html", r.get("url"))


def okinilove_label(r):
    label = f"{r.get('shop_name', '')} {r.get('girl_name', '')} ★{stars(r)}"
    return with_link(label, "okinilove_remove_unknown.html", r.get("report_url"))


REPORTS = [
    ("東海", "data/tokai_fuzoku_reports.jsonl", tokai_key, tokai_high, tokai_label),
    ("NS専門", "data/ns_senmon_reports.jsonl", ns_key, ns_high, ns_label),
    ("オキニラブ", "data/okinilove_reviews.jsonl", okinilove_key, okinilove_high, okinilove_label),
]


def parse(text):
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def read_head(path, root=ROOT):
    result = subprocess.run(
        ["git", "-C", str(root), "show", f"HEAD:{path}"],
        capture_output=True,
    )
    return parse(result.stdout.decode("utf-8")) if result.returncode == 0 else []


def read_work(path, root=ROOT):
    file = Path(root) / path
    return parse(file.read_text(encoding="utf-8")) if file.exists() else []


def compare(old, new, key, is_high):
    old_keys = {key(r) for r in old}
    new_keys = {key(r) for r in new}
    added = [r for r in new if key(r) not in old_keys]
    deleted = [r for r in old if key(r) not in new_keys]
    return added, deleted, [r for r in added if is_high(r)]


def summarize(results):
    lines = []
    highlights = []
    for name, (added, deleted, high, label) in results.items():
        lines.append(f"{name}: 追加{len(added)}件 / 削除{len(deleted)}件")
        highlights.extend(f"[{name}] {label(r)}" for r in high)
    if highlights:
        lines.append("")
        lines.append(f"高得点の追加 {len(highlights)}件")
        lines.extend(highlights[:MAX_HIGHLIGHTS])
        if len(highlights) > MAX_HIGHLIGHTS:
            lines.append(f"…ほか{len(highlights) - MAX_HIGHLIGHTS}件")
    return "\n".join(lines)


def main():
    from tokai_fuzoku.generate_report_final import load_input_data

    tokai_report_urls = set(load_input_data()["url"])
    results = {}
    for name, path, key, is_high, label in REPORTS:
        old = read_head(path)
        new = read_work(path)
        if name == "東海":
            high_check = lambda record: tokai_highlight(record, tokai_report_urls)
        else:
            high_check = is_high
        added, deleted, high = compare(old, new, key, high_check)
        results[name] = (added, deleted, high, label)
    sys.stdout.reconfigure(encoding="utf-8")
    print(summarize(results))


if __name__ == "__main__":
    main()
