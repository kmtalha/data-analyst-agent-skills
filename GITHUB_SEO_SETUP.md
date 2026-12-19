# GitHub SEO, AI Search (GEO) & Release Checklist

Use this checklist in your GitHub repository settings (`https://github.com/kmtalha/data-analyst-agent-skills/settings`) to maximize visibility on GitHub Search, Google Search, and AI search engines (ChatGPT, Perplexity, Gemini, Claude).

---

## 1. Repository "About" Section (Copy-Paste)

**Description (207 chars):**
```text
Multi-Agent Data Analyst Skills Suite + Local MCP Server for Antigravity, Claude Code, Cursor & Codex — DuckDB/Excel profiling, salted PII masking, read-only SQL, Power BI DAX & automated report auditing.
```

**Website:**
```text
https://github.com/kmtalha/data-analyst-agent-skills#readme
```

**Topics (paste into GitHub About → Topics):**
```text
data-analysis
agent-skills
mcp-server
multi-agent
duckdb
power-bi
dax
excel-automation
eda
claude-code
cursor
google-antigravity
ai-agents
pii-masking
python
```

---

## 2. Social Preview Banner

1. Go to **Settings → General → Social preview → Edit → Upload an image**.
2. Upload [`assets/banner.jpg`](assets/banner.jpg) so links shared on LinkedIn, X/Twitter, Reddit, Discord, and Slack display your custom dark-mode hero card.

---

## 3. AI Search / GEO Readiness Checklist

- [x] `llms.txt` at repository root with direct links, architecture summary, and 1-line install commands.
- [x] `README.md` includes clear H2/H3 structure, comparison table, Mermaid diagram, example prompts, and FAQ section (high snippet pickup for AI answer engines).
- [x] `CITATION.cff` populated with author, version, license, keywords, and repository URL.
- [x] `.agents/skills.json` configured so Antigravity and open skill runners auto-discover `skills/`.
- [x] All 6 skills live directly under `skills/<name>/SKILL.md` for `npx skills add kmtalha/data-analyst-agent-skills -y`.

---

## 4. Recommended First GitHub Release (`v1.0.0`)

Create a release tag to surface in GitHub Releases and package trackers:

```bash
git tag -a v1.0.0 -m "v1.0.0: 6-skill multi-agent data analyst suite + local DuckDB/Excel MCP server"
git push origin v1.0.0
```
