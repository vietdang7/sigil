"""Method 4: AST Minification & Variable Mangling for code prompts."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from openai import OpenAI
from scripts.tokens import count_tokens, count_tokens_claude_openrouter


# ============================================================================
# Lossless-ish minification (for TS/JS-like code)
# ============================================================================

def strip_comments_js(code: str) -> str:
    """Remove // line comments and /* block */ comments. Keep strings intact."""
    # Simplified — doesn't handle strings with // inside perfectly but good enough
    code = re.sub(r"//[^\n]*", "", code)
    code = re.sub(r"/\*[\s\S]*?\*/", "", code)
    return code


def collapse_whitespace_js(code: str) -> str:
    """Collapse multiple blank lines and trim trailing whitespace per line.

    Keeps indentation for readability (can go further: strip leading indent too).
    """
    lines = [line.rstrip() for line in code.split("\n")]
    # Remove consecutive blank lines
    out = []
    prev_blank = False
    for line in lines:
        if not line.strip():
            if not prev_blank:
                out.append("")
            prev_blank = True
        else:
            out.append(line)
            prev_blank = False
    return "\n".join(out)


def mangle_local_identifiers(code: str, protect_words: set = None) -> tuple[str, dict]:
    """Replace long camelCase/snake_case identifiers with short names.

    Returns (mangled_code, mapping). Protects common keywords + protect_words.
    Conservative: only mangles identifiers 10+ chars long.
    """
    if protect_words is None:
        protect_words = set()

    js_keywords = {
        "function", "return", "const", "let", "var", "if", "else", "for",
        "while", "do", "switch", "case", "break", "continue", "throw", "try",
        "catch", "finally", "class", "extends", "new", "this", "super",
        "import", "export", "from", "as", "default", "null", "undefined",
        "true", "false", "void", "typeof", "instanceof", "in", "of", "async",
        "await", "yield", "static", "public", "private", "protected",
        "interface", "type", "enum", "namespace", "declare", "readonly",
        "string", "number", "boolean", "any", "never", "unknown", "object",
        "console", "log", "error", "warn", "Math", "Array", "Object", "JSON",
        "Promise", "Map", "Set", "Date", "RegExp", "Error",
    }

    # Find all identifiers in the code
    id_re = re.compile(r"\b[a-zA-Z_][a-zA-Z0-9_]*\b")
    # Count occurrences of each identifier
    all_ids = id_re.findall(code)
    freq = {}
    for name in all_ids:
        if name in js_keywords or name in protect_words:
            continue
        # Only mangle identifiers ≥ 10 chars that appear ≥ 2 times
        if len(name) >= 10 and name[0].isalpha():
            freq[name] = freq.get(name, 0) + 1

    # Sort by frequency (highest first) so high-value mangles come first
    candidates = sorted(freq.items(), key=lambda kv: (-kv[1], -len(kv[0])))
    mapping = {}
    counter = 1
    for name, count in candidates:
        if count >= 2:
            mapping[name] = f"v{counter}"
            counter += 1

    # Apply mangling as whole-word replacement
    mangled = code
    for orig, short in mapping.items():
        mangled = re.sub(rf"\b{re.escape(orig)}\b", short, mangled)

    return mangled, mapping


def minify_code(code: str) -> tuple[str, dict]:
    """Apply M4: strip comments + collapse whitespace + mangle long identifiers."""
    s = strip_comments_js(code)
    s = collapse_whitespace_js(s)
    s, mapping = mangle_local_identifiers(s)
    return s, mapping


# ============================================================================
# Sample code
# ============================================================================

SAMPLE_CODE = """\
// User authentication and registration module
// Handles JWT-based auth and enterprise user registration

import { EnterpriseRegistrationCertificate } from "./types";

/**
 * Validates a user's authentication token and loads their profile.
 * @param authenticationToken - The JWT token from the Authorization header
 * @returns User profile if valid, null otherwise
 */
async function validateAuthenticationToken(authenticationToken: string) {
  // Step 1: verify signature
  const tokenVerificationResult = await verifyJwtSignature(authenticationToken);
  if (!tokenVerificationResult.valid) {
    console.error("Invalid token signature");
    return null;
  }

  // Step 2: load user profile from database
  const userProfileRecord = await database.findUserById(
    tokenVerificationResult.userId
  );
  if (!userProfileRecord) {
    console.error("User not found for id:", tokenVerificationResult.userId);
    return null;
  }

  // Step 3: check enterprise certification
  const enterpriseRegistrationCertificateNumber = userProfileRecord.enterpriseId;
  const enterpriseRegistrationCertificate = await EnterpriseRegistrationCertificate.find(
    enterpriseRegistrationCertificateNumber
  );

  if (!enterpriseRegistrationCertificate || !enterpriseRegistrationCertificate.isActive) {
    console.error(
      "Enterprise certificate inactive:",
      enterpriseRegistrationCertificateNumber
    );
    return null;
  }

  return {
    userId: tokenVerificationResult.userId,
    enterpriseRegistrationCertificateNumber,
    profile: userProfileRecord,
  };
}
"""

TASK = "Identify any bugs or security issues in this code. Respond in Vietnamese with a short numbered list."


def chat(client, model, user, max_tokens=400):
    r = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": user}],
        max_tokens=max_tokens,
    )
    return r.choices[0].message.content, r.usage.prompt_tokens, r.usage.completion_tokens


def main():
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        print("ERROR: OPENROUTER_API_KEY not set", file=sys.stderr)
        return 1

    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=key)
    model = "anthropic/claude-sonnet-4.5"

    natural = SAMPLE_CODE
    minified, mapping = minify_code(natural)

    print("=" * 80)
    print("SAMPLE: TypeScript auth module")
    print("=" * 80)
    print("\n--- NATURAL CODE ---")
    print(natural)
    print(f"\n  chars: {len(natural)}  cl100k: {count_tokens(natural)}  claude: {count_tokens_claude_openrouter(natural)}")

    print("\n--- MINIFIED CODE (M4) ---")
    print(minified)
    print(f"\n  chars: {len(minified)}  cl100k: {count_tokens(minified)}  claude: {count_tokens_claude_openrouter(minified)}")

    print(f"\n  Mangling map: {mapping}")

    print(f"\n--- TASK ---")
    print(TASK)

    # Send both to Claude
    print("\n" + "=" * 80)
    print("--- NATURAL → Claude ---")
    nat_resp, nat_in, nat_out = chat(client, model, f"{TASK}\n\n{natural}")
    print(f"(in={nat_in} tok, out={nat_out} tok)")
    print(nat_resp)

    print("\n--- MINIFIED → Claude (no primer needed for M4) ---")
    min_resp, min_in, min_out = chat(client, model, f"{TASK}\n\n{minified}")
    print(f"(in={min_in} tok, out={min_out} tok)")
    print(min_resp)

    # Summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    ratio_cl = count_tokens(natural) / count_tokens(minified)
    ratio_cla = count_tokens_claude_openrouter(natural) / count_tokens_claude_openrouter(minified)
    print(f"Compression ratio: cl100k {ratio_cl:.2f}x · claude {ratio_cla:.2f}x")
    print(f"Token delta (Claude, real call): natural {nat_in} vs minified {min_in} = SAVE {nat_in - min_in}")
    print(f"No primer needed for M4 — code minification is self-explanatory to LLMs.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
