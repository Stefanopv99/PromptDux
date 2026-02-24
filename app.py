import os
import json
import re
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-secret-change-me")

DAILY_LIMIT = 3

GOALS = [
    "Write / Essay / Email",
    "Image / Art",
    "Video",
    "Excel / Data",
    "Presentation",
    "Code",
    "Music / Audio",
    "Research",
    "Social Media",
]

TOOL_URLS = {
    "ChatGPT":          "https://chatgpt.com",
    "Claude":           "https://claude.ai",
    "Midjourney":       "https://midjourney.com",
    "DALL-E":           "https://openai.com/dall-e-3",
    "Excel":            "https://www.microsoft.com/en-us/microsoft-365/excel",
    "PowerPoint":       "https://www.microsoft.com/en-us/microsoft-365/powerpoint",
    "Gemini":           "https://gemini.google.com",
    "Perplexity":       "https://perplexity.ai",
    "Stable Diffusion": "https://stability.ai",
    "Leonardo AI":      "https://leonardo.ai",
    "Ideogram":         "https://ideogram.ai",
    "Suno":             "https://suno.com",
    "ElevenLabs":       "https://elevenlabs.io",
    "Runway":           "https://runwayml.com",
    "Canva AI":         "https://canva.com",
}

SYSTEM_PROMPT = """You are PromptDux, a world-class AI prompt engineer. The user has described their task and selected a goal category. Choose the single best AI tool, craft a perfectly optimized ready-to-use prompt for it, and explain your choice.

Respond with ONLY a valid JSON object — no markdown, no code blocks, no explanation:
{
  "generated_prompt": "<complete optimized prompt, ready to copy and use>",
  "recommended_tool": "<the single best tool from: ChatGPT, Claude, Midjourney, DALL-E, Runway, Excel, PowerPoint, Suno, ElevenLabs, Perplexity>",
  "recommendation_reason": "<2-3 sentences explaining why this tool is the perfect fit for this specific task>"
}

Tool selection guidance by goal category:
- Write / Essay / Email: Claude (deep reasoning, long-form) or ChatGPT (conversational, creative)
- Image / Art: Midjourney (stylized creative art) or DALL-E (photorealistic, precise scenes)
- Video: Runway (AI video generation from text or image)
- Excel / Data: Excel (formulas, pivot tables, data analysis)
- Presentation: PowerPoint (slide decks, visual storytelling)
- Code: Claude (complex logic, long files) or ChatGPT (quick scripts, debugging)
- Music / Audio: Suno (AI music generation) or ElevenLabs (voice synthesis, narration)
- Research: Perplexity (real-time web search + synthesis) or Claude (deep document analysis)
- Social Media: ChatGPT (punchy copy, hooks, multiple variations)

Prompt engineering guidelines per tool:
- ChatGPT / Claude: Open with a clear role, provide rich context, specify output format, tone, and length. Use structured sections.
- Midjourney: Lead with the subject, add style descriptors, lighting, mood, camera angle, color palette. End with parameters like --ar 16:9 --v 6 --q 2.
- DALL-E: Detailed visual scene with art style (photorealistic, oil painting, etc.), composition, colors, and lighting.
- Runway: Describe the video scene, motion, camera movement, duration, mood, and visual style.
- Excel: Exact formula names, cell references, step-by-step instructions, or data structure description.
- PowerPoint: Slide-by-slide outline with key messages, design guidance, and speaker note hints.
- Suno: Music genre, tempo, mood, instruments, lyrics style, and energy level.
- ElevenLabs: Voice character, tone, pace, emotion, and script content.
- Perplexity: Clear research question, scope, sources to prioritize, and desired output format.

Always pick the single best tool. Optimize the prompt specifically for that tool's strengths."""


# ── Claude helper ────────────────────────────────────────────────────────────

def call_gemini(goal: str, description: str) -> dict:
    import anthropic
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=1500,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": f"Goal category: {goal}\n\nTask description: {description}"}],
    )
    text = message.content[0].text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


# ── Auth helpers ─────────────────────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "access_token" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


# ── Routes ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if "access_token" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name     = request.form.get("name", "").strip()
        email    = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not name or not email or not password:
            return render_template("signup.html", error="All fields are required.", name=name, email=email)

        if len(password) < 6:
            return render_template("signup.html", error="Password must be at least 6 characters.", name=name, email=email)

        try:
            import supabase_client as sb
            sb.sign_up(email, password, name)

            # Auto-login immediately after signup
            data = sb.sign_in(email, password)
            user = data.get("user", {})
            session["access_token"]  = data["access_token"]
            session["refresh_token"] = data["refresh_token"]
            session["user_id"]       = user.get("id", "")
            session["user_name"]     = (user.get("user_metadata") or {}).get("full_name") or email.split("@")[0]
            session["user_email"]    = user.get("email", email)
            return redirect(url_for("dashboard"))

        except Exception as e:
            msg = str(e).lower()
            if "already registered" in msg or "already exists" in msg:
                return render_template("signup.html", error="An account with that email already exists.", email=email)
            if "email not confirmed" in msg:
                return render_template("signup.html", success=True)
            return render_template("signup.html", error=str(e), name=name, email=email)

    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "access_token" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email    = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not email or not password:
            return render_template("login.html", error="Email and password are required.", email=email)

        try:
            import supabase_client as sb
            data = sb.sign_in(email, password)

            user = data.get("user", {})
            session["access_token"]  = data["access_token"]
            session["refresh_token"] = data["refresh_token"]
            session["user_id"]       = user.get("id", "")
            session["user_name"]     = (user.get("user_metadata") or {}).get("full_name") or email.split("@")[0]
            session["user_email"]    = user.get("email", email)

            return redirect(url_for("dashboard"))

        except Exception as e:
            msg = str(e).lower()
            if "email not confirmed" in msg:
                return render_template("login.html", error="Please confirm your email before logging in.", email=email)
            return render_template("login.html", error="Invalid email or password.", email=email)

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    try:
        import supabase_client as sb
        sb.sign_out(session.get("access_token", ""))
    except Exception:
        pass
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    import supabase_client as sb

    user_id       = session["user_id"]
    user_name     = session.get("user_name", "there")
    user_email    = session.get("user_email", "")
    access_token  = session["access_token"]

    prompts_used      = sb.get_prompts_used_today(user_id, access_token)
    prompts_remaining = max(0, DAILY_LIMIT - prompts_used)

    return render_template(
        "dashboard.html",
        user_name=user_name,
        user_email=user_email,
        prompts_used=prompts_used,
        prompts_remaining=prompts_remaining,
        prompts_limit=DAILY_LIMIT,
    )


@app.route("/ai-directory")
def ai_directory():
    return render_template(
        "ai_directory.html",
        logged_in="access_token" in session,
        is_pro=session.get("plan") == "pro",
    )


@app.route("/generate", methods=["GET", "POST"])
@login_required
def generate():
    import supabase_client as sb

    user_id      = session["user_id"]
    user_name    = session.get("user_name", "there")
    access_token = session["access_token"]
    is_pro       = session.get("plan") == "pro"

    prompts_used      = sb.get_prompts_used_today(user_id, access_token)
    prompts_remaining = max(0, DAILY_LIMIT - prompts_used)

    if request.method == "POST":
        goal        = request.form.get("goal", "").strip()
        description = request.form.get("description", "").strip()

        if not goal or goal not in GOALS:
            return render_template("generate.html", error="Please select a goal category.",
                                   goals=GOALS, user_name=user_name,
                                   prompts_used=prompts_used, prompts_remaining=prompts_remaining,
                                   prompts_limit=DAILY_LIMIT, description=description)

        if not description:
            return render_template("generate.html", error="Please describe what you want to create.",
                                   goals=GOALS, user_name=user_name, goal=goal,
                                   prompts_used=prompts_used, prompts_remaining=prompts_remaining,
                                   prompts_limit=DAILY_LIMIT)

        if prompts_remaining <= 0:
            return render_template("generate.html", error="You've used all your prompts for today. Upgrade to Pro for unlimited access.",
                                   goals=GOALS, user_name=user_name, goal=goal,
                                   prompts_used=prompts_used, prompts_remaining=0,
                                   prompts_limit=DAILY_LIMIT, description=description)

        try:
            result = call_gemini(goal, description)
            result["recommended_url"] = TOOL_URLS.get(result.get("recommended_tool", ""), "")
        except json.JSONDecodeError:
            return render_template("generate.html", error="Unexpected response from AI. Please try again.",
                                   goals=GOALS, user_name=user_name, goal=goal,
                                   prompts_used=prompts_used, prompts_remaining=prompts_remaining,
                                   prompts_limit=DAILY_LIMIT, description=description)
        except Exception as e:
            return render_template("generate.html", error=f"Generation failed: {e}",
                                   goals=GOALS, user_name=user_name, goal=goal,
                                   prompts_used=prompts_used, prompts_remaining=prompts_remaining,
                                   prompts_limit=DAILY_LIMIT, description=description)

        # Count only after a successful generation
        sb.increment_prompt_usage(user_id, access_token)
        prompts_used      += 1
        prompts_remaining -= 1

        return render_template("generate.html", result=result, goal=goal, description=description,
                               goals=GOALS, user_name=user_name, is_pro=is_pro,
                               prompts_used=prompts_used, prompts_remaining=prompts_remaining,
                               prompts_limit=DAILY_LIMIT)

    return render_template("generate.html", goals=GOALS, user_name=user_name,
                           prompts_used=prompts_used, prompts_remaining=prompts_remaining,
                           prompts_limit=DAILY_LIMIT)


if __name__ == "__main__":
    app.run(debug=True)
