#!/usr/bin/env python3
import argparse, os, json, datetime, pathlib, re
from typing import List, Dict, Any
from collections import defaultdict

# Third-party (install via requirements.txt)
# feedparser for RSS, beautifulsoup4/lxml for scraping, scikit-learn for TF-IDF
import feedparser  # type: ignore
from bs4 import BeautifulSoup  # type: ignore
from sklearn.feature_extraction.text import TfidfVectorizer  # type: ignore
from sklearn.metrics.pairwise import cosine_similarity  # type: ignore

from ranker import rank_clusters
from dedupe import dedupe_items
from formatters import format_linkedin_post, sanitize_claims

def load_yaml(path: str) -> Dict[str, Any]:
    import yaml  # type: ignore
    with open(path, "r") as f:
        return yaml.safe_load(f)

def fetch_feed(url: str, since_hours: int = 168) -> List[Dict[str, Any]]:
    parsed = feedparser.parse(url)
    items = []
    cutoff = datetime.datetime.utcnow() - datetime.timedelta(hours=since_hours)
    for e in parsed.entries:
        # Try common date fields
        dt = None
        for key in ("published_parsed", "updated_parsed", "created_parsed"):
            if getattr(e, key, None):
                dt = datetime.datetime(*getattr(e, key)[:6])
                break
        if dt is None:
            # keep if no date (some feeds omit)
            dt = datetime.datetime.utcnow()
        if dt >= cutoff:
            items.append({
                "title": e.get("title", "").strip(),
                "link": e.get("link", ""),
                "summary": BeautifulSoup(e.get("summary", ""), "html.parser").get_text(" ", strip=True),
                "source": url,
                "date": dt.isoformat()
            })
    return items

def cluster_items(items: List[Dict[str, Any]], threshold: float = 0.55) -> List[List[Dict[str, Any]]]:
    """Simple TF-IDF clustering by title+summary cosine similarity."""
    if not items:
        return []
    texts = [ (it.get("title","") + " " + it.get("summary","")).strip() for it in items ]
    vec = TfidfVectorizer(stop_words="english", min_df=1)
    X = vec.fit_transform(texts)
    sim = cosine_similarity(X)
    n = len(items)
    visited = [False]*n
    clusters = []
    for i in range(n):
        if visited[i]: continue
        group = [i]
        visited[i] = True
        for j in range(i+1, n):
            if not visited[j] and sim[i,j] >= threshold:
                visited[j] = True
                group.append(j)
        clusters.append([items[k] for k in group])
    return clusters

def summarize_cluster(cluster: List[Dict[str, Any]]) -> Dict[str, Any]:
    """LLM-backed summary when USE_LLM=true; else fallback to heuristic."""
    import os
    use_llm = os.getenv('USE_LLM','false').lower() == 'true'
    if use_llm:
        from llm import summarize_trend_with_llm
        from pathlib import Path
        system_prompt = Path('prompts/trend_prompt.md').read_text(encoding='utf-8')
        try:
            return summarize_trend_with_llm(cluster, system_prompt)
        except Exception as e:
            print(f"[warn] LLM summarize failed, falling back: {e}")
    # Choose item with longest summary as canonical
    best = max(cluster, key=lambda x: len(x.get("summary","")))
    title = best["title"]
    link = best["link"]
    # naive key stat extraction (numbers/percents)
    import re
    nums = re.findall(r"(\\b\\d{1,3}(?:,\\d{3})*(?:\\.\\d+)?%?)", best.get("summary",""))
    key = nums[0] if nums else None
    summary = best.get("summary","")
    # Truncate to ~2 sentences
    sentences = re.split(r"(?<=[.!?])\\s+", summary)
    short = " ".join(sentences[:2])
    if key:
        short += f" Key stat: {key}."
    return {"title": title, "summary": short, "link": link}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="7d", help="Time window like 7d, 72h")
    ap.add_argument("--out", default="dist", help="Output directory")
    args = ap.parse_args()

    # Parse since
    m = re.match(r"^(\\d+)([dh])$", args.since)
    hours = 168
    if m:
        val, unit = int(m.group(1)), m.group(2)
        hours = val*24 if unit == "d" else val

    cfg = load_yaml("config/sources.yml")
    pol = load_yaml("config/policies.yml")

    all_items = []
    for cat, group in cfg.get("feeds", {}).items():
        for feed in group.get("items", []):
            try:
                fetched = fetch_feed(feed["url"], since_hours=hours)
                for it in fetched:
                    it["category"] = cat
                    it["source_name"] = feed["name"]
                all_items.extend(fetched)
            except Exception as e:
                print(f"[warn] feed failed: {feed['name']}: {e}")

    # Deduplicate
    deduped = dedupe_items(all_items)

    # Cluster
    clusters = cluster_items(deduped, threshold=0.55)

    # Summarize each cluster (replace with LLM in production)
    trend_candidates = [ summarize_cluster(c) | {"category": c[0].get("category","")} for c in clusters ]

    # Rank and pick top 5
    top = rank_clusters(trend_candidates, weights=cfg.get("weights", {}))[:5]

    # Apply compliance sanitization
    for t in top:
        t["summary"] = sanitize_claims(t["summary"])


    # Save sources map for first-comment: collect top clusters' links (best-effort)
    sources_map = []
    for t in top:
        # naive: group items that share the chosen link domain or title keywords
        import urllib.parse
        t_domain = urllib.parse.urlparse(t["link"]).netloc if t.get("link") else ""
        related = [it for it in deduped if (t_domain and urllib.parse.urlparse(it.get("link","")).netloc==t_domain) or (t["title"][:30].lower() in (it.get("title","").lower()+it.get("summary","").lower()))]
        links = []
        for it in related:
            if it.get("link") and it.get("link") not in links:
                links.append(it.get("link"))
            if len(links) >= 6: break
        sources_map.append({"title": t.get("title",""), "primary": t.get("link",""), "related": links})
    with open(outdir/"sources.json","w") as f:
        json.dump(sources_map, f, indent=2)

    # Format LinkedIn post
    post_md = format_linkedin_post(top, disclaimer=pol.get("disclaimer",""))

    outdir = pathlib.Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    with open(outdir/"weekly_linkedin_post.md", "w") as f:
        f.write(post_md)

    print(f"Wrote {outdir/'weekly_linkedin_post.md'}")

if __name__ == "__main__":
    main()
