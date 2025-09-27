# LinkedIn Digital-Health News Agent (Starter Kit)

This repo is a **production-ready starter** for an AI agent that compiles the **Top 5 digital health trends** each week and outputs **LinkedIn-optimized posts** (concise, skimmable, high-signal).

## What it does
1. **Collects sources** (FDA/CMS/HHS/ONC, Epic/Oracle/Cerner, Microsoft/Google/Apple, STAT, Fierce, MobiHealthNews, Becker's, Rock Health, etc.).
2. **Deduplicates & clusters** headlines into themes.
3. **Ranks** by impact (regulatory > payer > funding > vendor > care-delivery), cross-source mentions, and recency.
4. **Summarizes** each trend into a 2–3 sentence executive blurb with a key stat/quote and a **single authoritative link**.
5. **Formats** into one LinkedIn-ready post + optional carousel/“document post” outline and hashtags.
6. **Exports**: `dist/weekly_linkedin_post.md` and `dist/weekly_onepager.pdf` (optional).

> NOTE: The summarization step expects you to plug in your LLM of choice (OpenAI, Azure OpenAI, Anthropic, etc.).

## Quickstart
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python src/agent.py --since 7d --out dist/
```

## Config
- Edit `config/sources.yml` to tweak feeds and weightings.
- Use `config/policies.yml` to enforce regulated-content guardrails for healthcare claims/compliance.
- Optional: add your own keyword allow/block lists in `config/keywords.yml`.

## LinkedIn Output
- **Length target**: 800–1,200 characters (fits “See more” fold nicely).
- **Style**: bold hook, numbered trends, 1 stat/quote each, 1 authoritative link per trend, 3–6 relevant hashtags at end.
- **Cadence**: weekly (Mon 8:00 AM ET) or your preference; schedule with cron/GitHub Actions.

## Files
- `src/agent.py` — Orchestrates the pipeline.
- `src/ranker.py` — Heuristic ranking combining weights + cross-source counts.
- `src/dedupe.py` — Title/URL text similarity to merge dupes.
- `src/formatters.py` — LinkedIn-specific formatting and hashtag selection.
- `prompts/*` — Prompt scaffolds for your LLM.
- `config/*` — Sources, policies, and keywords.
- `examples/sample_output.md` — Example LinkedIn post structure.

## Healthcare & Compliance Guardrails (must-read)
See `config/policies.yml` for rules to avoid improper claims. Prefer **regulatory filings, .gov, and primary sources**; avoid clinical efficacy claims without citations and context. When unsure, “frame as report,” not “endorse as fact.”

---

(c) 2025-09-26 — MIT License


## 🔌 LLM Wiring
Set environment variables (see `.env.example`). Toggle `USE_LLM=true` to enable model-generated summaries.
- Providers: **OpenAI**, **Azure OpenAI**, **Anthropic** (Claude). Choose via `PROVIDER`.

## 🤖 Auto-post via GitHub Actions
Add these repository **Secrets**:
- `PROVIDER`, `MODEL`
- One of: `OPENAI_API_KEY` | `AZURE_OPENAI_API_KEY`+`AZURE_OPENAI_ENDPOINT` | `ANTHROPIC_API_KEY`
- (Optional for posting) `LINKEDIN_ACCESS_TOKEN`, `LINKEDIN_PERSON_URN`

The workflow runs **Mondays 8:00 AM ET** and will generate `dist/weekly_linkedin_post.md`. If LinkedIn secrets are set, it will post automatically.

## 📝 Local Post Test
```bash
export $(grep -v '^#' .env | xargs)  # if you create a .env from .env.example
python src/agent.py --since 7d --out dist
python src/post_to_linkedin.py --text-file dist/weekly_linkedin_post.md  # requires LinkedIn token+URN
```



## 📄 PDF Export (great for LinkedIn Document/Carousel posts)
Create a clean one‑pager PDF from your weekly post:
```bash
python src/export_pdf.py --md dist/weekly_linkedin_post.md --pdf dist/weekly_linkedin_post.pdf
```
Then post as a document with your caption:
```bash
python src/post_to_linkedin.py --text-file dist/weekly_linkedin_post.md --doc-path dist/weekly_linkedin_post.pdf
```


## 🎨 Styled, brandable 2‑column PDF
Use the brand config (colors, optional logo) for a polished one‑pager:
```bash
python src/export_pdf_styled.py --md dist/weekly_linkedin_post.md --pdf dist/weekly_linkedin_post.pdf --brand config/brand.yml
# Then post it:
python src/post_to_linkedin.py --text-file dist/weekly_linkedin_post.md --doc-path dist/weekly_linkedin_post.pdf
```
Edit `config/brand.yml` (and drop your logo at `assets/logo.png`). Links remain clickable.

## ⚡ One‑click run (no coding)
From a GitHub Codespace or your terminal:
```bash
bash scripts/run.sh
# Windows: powershell -ExecutionPolicy Bypass -File scripts/run.ps1
```
Outputs:
- `dist/weekly_linkedin_post.md` (caption to paste)
- `dist/weekly_linkedin_post.pdf` (styled 2‑column PDF)
- `dist/first_comment.txt` (extra links w/ UTM tags)
- `dist/momentum.json` (4‑week counts; rendered as a sparkline in the PDF header)

## 📈 4‑week momentum sparkline
We compute weekly item counts across your sources and render a tiny sparkline in the PDF header (top‑right). This helps your audience see trend **momentum** at a glance.

## 💬 Auto‑generate the first comment
Run:
```bash
python src/generate_first_comment.py
```
It reads `dist/sources.json` and builds `dist/first_comment.txt` with 1–2 extra links per trend, UTM‑tagged as `utm_source=linkedin&utm_medium=comment`.

