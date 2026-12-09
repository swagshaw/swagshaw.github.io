from scholarly import scholarly, ProxyGenerator
import json
from datetime import datetime
import os
import sys


def fetch_author(scholar_id):
    """Try a direct connection first, then fall back to free rotating proxies."""
    strategies = [("direct", None), ("free proxies", "free")]
    for name, mode in strategies:
        try:
            print(f"正在查找作者信息 ({name})...")
            if mode == "free":
                pg = ProxyGenerator()
                pg.FreeProxies()
                scholarly.use_proxy(pg)
            author = scholarly.search_author_id(scholar_id)
            print("正在填充作者详细信息...")
            scholarly.fill(author, sections=["basics", "indices", "counts", "publications"])
            return author
        except Exception as e:
            print(f"[{name}] 失败: {type(e).__name__}: {e}")
    return None


author = fetch_author(os.environ["GOOGLE_SCHOLAR_ID"])
if author is None:
    print("所有方式均失败，保留上一次的引用数据。")
    sys.exit(1)

author["updated"] = str(datetime.now())
author["publications"] = {v["author_pub_id"]: v for v in author["publications"]}
print(json.dumps(author, indent=2))

print("正在创建结果目录...")
os.makedirs("results", exist_ok=True)

print("正在保存作者数据...")
with open("results/gs_data.json", "w") as outfile:
    json.dump(author, outfile, ensure_ascii=False)

print("正在生成 Shields.io 数据...")
shieldio_data = {
    "schemaVersion": 1,
    "label": "citations",
    "message": f"{author.get('citedby', 0)}",
}

print("正在保存 Shields.io 数据...")
with open("results/gs_data_shieldsio.json", "w") as outfile:
    json.dump(shieldio_data, outfile, ensure_ascii=False)

print("数据处理完成。")
