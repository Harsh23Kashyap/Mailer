"""Shared writing rules for LinkedIn DM prompts (from /humanizer --linkedin)."""

# Keep compact for token budget; covers the patterns that show up most in outreach DMs.
LINKEDIN_DM_WRITING_RULES = """
WRITING — sound like a real person sending a LinkedIn DM, not an LLM:
- Plain English. Use "is/are"; avoid "serves as", "stands as", "testament to", "underscores".
- Banned AI words/phrases: delve, landscape, pivotal, foster, leverage, seamless, vibrant, showcase,
  "I wanted to reach out", "touch base", "I hope this finds you well", "I'd be happy to",
  "Great question", "Additionally", "It's worth noting", "In order to".
- No em dashes (—). Max one hyphen clause; prefer short sentences.
- Do NOT copy the template line "The way {company} approaches real-world problem solving aligns..."
  verbatim — replace with ONE specific fact from the recipient's headline/profile.
- No rule-of-three buzzwords (innovative, impactful, passionate, cutting-edge).
- No significance inflation ("pivotal role", "marking a shift", "crucial testament").
- No superficial -ing closers ("highlighting...", "underscoring...", "showcasing...").
- Vary rhythm: mix short and medium sentences. One sincere detail beats three generic compliments.
- Confident and warm, not desperate or overly formal. No engagement bait ("Agree?").
- Facts from base_template stay accurate; bullets stay — just phrase them plainly, not like marketing copy.
""".strip()
