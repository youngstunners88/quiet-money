# Intake 2026-12-03: 43 links from the owner

Four read-only reviewers read each README or page (Exa, with TinyFish as fallback). Nothing was cloned, installed or run.
Pages not read in full: skill-creator's SKILL.md, inference-sh's ai-image-generation SKILL.md, the TRIBE v2 terms page, the weights licences for TRELLIS.2 and Gemma 4, and the code behind Agent-Reach (only a blog post was read).

## Act on
| Tool | Verdict | Next step |
|---|---|---|
| anthropics/skills frontend-design | USE | Prompt text only (Apache-2.0). Review the hub page and `faceless/site.py` against it |
| PaddleOCR | TRIAL | Free on CPU, Apache-2.0. Bench PP-OCRv6-small against Haiku on the hand-checked @handle set (`faceless-bench`). Second use: a gate that flags gibberish text in AI stills |
| jlowin/fastmcp | TRIAL | Port `flow_mcp.py` on a branch with the same tool names; keep it only if CI and `test_audit.py` pass and it removes code |
| ssrajadh/sentrysearch | TRIAL | Semantic search over renders and Flow clips for the reel and long-form. Local backend, no keys, sandbox copy; a person reads the `curl \| sh` install path first |
| pbakaus/impeccable | TRIAL (detector only) | Run `detect --json site/` once in a sandbox with `DO_NOT_TRACK=1`. Never install its edit hook |
| stanfordnlp/dspy | TRIAL, gated | Only after 200+ TikTok rows in `analytics/metrics.jsonl`: one GEPA pass on the hook prompt, $1 cap |
| karpathy-skills, superpowers (debugging, verification) | Steal ideas | Write "surgical changes / verify before done" into `faceless-unblock` and `faceless-context` in our own words (karpathy has no licence) |
| hyperbrowser hypergraph | Steal the format | Map-of-contents page plus typed concept, pattern and gotcha pages with a YAML description, for `brain/concepts` |
| mendableai/firecrawl | USE (hosted, as now) | Never self-host (AGPL) or run its global `init` |

## Park
OpenMontage (AGPL, mine its ideas: reference-video analysis, storyboard board), unsloth and the Gemma 4 vision notebook (no GPU, no labelled data yet), MiroShark (AGPL, "forecasting" framing), autoagent, n8n (Sustainable Use licence), Portkey gateway, OmniRoute (read its free-tier list only), Scrapling (bot-block bypass), site2cli, tavily-mcp (key goes in a header, never in the URL), xmcp (can post and DM; X API costs), Feynman (telemetry on), graphify, agent-skills-for-context-engineering, iamfakeguru/claude-md (its installer would overwrite CLAUDE.md and settings), CDSecurity skills.

## Kill
G0DM0D3 (jailbreak tooling), QuantAgent (trading signals, rule 2), geo-satellite-trader (Polymarket war bets, rule 2), TRIBE v2 (CC-BY-NC; predicts brain activity, not retention), TRELLIS.2 (24 GB GPU, no fit), letta claude-subconscious (sends full transcripts to a third party), inference-sh image skills (a paid image route with no cap), claude-deep-research-skill (no licence, duplicates what we have), worldbuildlabs.com (a World-chain accelerator, not a tool), gitagent (same pattern we already run), camel-ai/owl and huginn (rejected before), SocratiCode, codedb, Agent-Reach (adds nothing over Exa, Firecrawl and TinyFish; `faceless-trends` should stop citing it).

## For quiet-tiktok (same day, same list): what each tool did for the TikTok posting MCP
Every listed repo had a verdict earlier today; none was re-reviewed. Nothing was cloned, installed or run. This is what each meant for this job.

| Tool | For this job | Why |
|---|---|---|
| jlowin/fastmcp | Not used (TRIAL stands) | `tiktok_mcp.py` copies `flow_mcp.py`'s 60-line stdio server so both MCPs stay identical; a FastMCP port is the separate trial above |
| xdevplatform/xmcp | Steal the shape only | One tool per platform action, read-only status first, auth held outside the server. No code taken |
| Composio (already in use) | USE | Its TikTok toolkit wraps TikTok's Content Posting API (`TIKTOK_UPLOAD_VIDEO` with `is_aigc`, `brand_organic_toggle`, `privacy_level`; creator info; publish status) and holds the tokens. It needs the owner's own TikTok app |
| Upload-Post (already in `faceless-publish`) | USE as the paid fallback | Public posting today with `is_aigc`; $16-24 a month, so it waits on the owner's yes |
| hyperbrowser, Scrapling, site2cli | KILL for posting | The browser route breaks TikTok's terms and risks the account; Scrapling's selling point is bot-block bypass |
| firecrawl, tavily-mcp, Agent-Reach | Not needed | TikTok's, Composio's and Upload-Post's docs were read directly (developers.tiktok.com, docs.composio.dev, docs.upload-post.com) |
| CDSecurity skills | Park (unchanged) | Its checks were applied by hand instead: no token stored by us, keys kept out of git/ffprobe, caption text never reaches a shell, ref arguments allowlisted |
| superpowers, karpathy-skills, claude-md, context-engineering | Not installed | Working discipline only: tests first on the gate, verify on a real pack before claiming done |
| anthropics/skills skill-creator | USE (as before) | Shape of `.claude/skills/faceless-tiktok-cloud`; `python -m faceless skills` passes |
| SocratiCode, graphify | Not used | grep over a known module set was enough |
| n8n, huginn | Park / Kill (unchanged) | A cloud Claude session plus the MCP covers scheduling; no second workflow engine |
| The rest of the "probably not" list, and G0DM0D3 | Verdicts above stand | Unrelated to posting. G0DM0D3: kill, never used |
