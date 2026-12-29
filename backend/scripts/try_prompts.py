"""Experiment with the four prompt templates (Chapter 6).

From the backend/ folder:
    python scripts/try_prompts.py --dry-run          # print the prompts only (no API key needed)
    python scripts/try_prompts.py                    # call Groq for all four modes
    python scripts/try_prompts.py linkedin_message   # call Groq for one mode
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make "app" importable

from groq import Groq  # noqa: E402

from app.core.config import settings  # noqa: E402  (also loads .env)
from app.prompts.output_parser import parse_output, quality_warnings  # noqa: E402
from app.prompts.templates import TEMPLATES  # noqa: E402
from app.schemas.outreach import (  # noqa: E402
    ColdEmailRequest,
    FollowUpRequest,
    LinkedInMessageRequest,
    NetworkingMessageRequest,
    OutreachType,
)

COMMON = {
    "recipient_name": "Priya Sharma",
    "recipient_role": "Engineering Manager",
    "recipient_company": "Razorpay",
    "sender_name": "Arjun Mehta",
    "sender_background": "Final-year B.Tech CSE student at VIT Vellore",
    "purpose": "Ask about backend internship openings for summer 2027",
    "relevant_experience": "Built MailGenAI (FastAPI + MongoDB + Groq); 3-month fintech internship",
    "tone": "professional",
}
SAMPLES = {
    OutreachType.COLD_EMAIL: ColdEmailRequest(**COMMON),
    OutreachType.FOLLOW_UP: FollowUpRequest(
        **COMMON,
        previous_message_summary="Emailed on 2 Dec asking about backend internships; shared my GitHub",
        days_since_last_contact=7,
        new_information="I have since deployed the project and added automated tests",
    ),
    OutreachType.LINKEDIN_MESSAGE: LinkedInMessageRequest(**COMMON),
    OutreachType.NETWORKING_MESSAGE: NetworkingMessageRequest(
        **{**COMMON, "purpose": "Ask for advice on preparing for backend engineering interviews"},
        connection_context="We met at the PyCon India 2026 booth on 14 Dec",
    ),
}


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry_run = "--dry-run" in sys.argv
    modes = [OutreachType(a) for a in args] or list(OutreachType)
    client = None if dry_run else Groq(api_key=settings.groq_api_key or os.getenv("GROQ_API_KEY"))

    for mode in modes:
        template = TEMPLATES[mode]
        user_prompt = template.build_user_prompt(SAMPLES[mode])
        print(f"\n{'=' * 20} {mode.value} ({template.version}) {'=' * 20}")
        if dry_run:
            print(user_prompt)
            continue
        completion = client.chat.completions.create(
            model=settings.groq_model,
            messages=[{"role": "system", "content": template.system_prompt},
                      {"role": "user", "content": user_prompt}],
            temperature=settings.groq_temperature,
            max_completion_tokens=settings.groq_max_completion_tokens,
        )
        choice = completion.choices[0]
        subject, body = parse_output(choice.message.content or "", template.has_subject)
        if subject:
            print("Subject:", subject, "\n")
        print(body)
        print(f"\n[{len(body)} chars | {completion.usage.total_tokens} tokens | finish={choice.finish_reason}]")
        for warning in quality_warnings(subject, body, template.has_subject, template.max_chars, choice.finish_reason):
            print("WARNING:", warning)


if __name__ == "__main__":
    main()
