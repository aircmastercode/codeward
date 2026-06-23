"""CodeWard — a safety net for AI-generated code.

Four checks, one run:
  1. Hallucinated / risky packages (slopsquatting guard)
  2. Leaked secrets
  3. AI-specific code smells (LLM-as-judge, opt-in)
  4. License & provenance risk

CodeWard *surfaces* risk for a human (or lawyer) to review. It does not give
legal opinions and does not guarantee security.
"""

__version__ = "0.1.0"
__author__ = "Tanush Singhal"
__url__ = "https://github.com/aircmastercode/codeward"
