import io
import re
from collections import Counter

import streamlit as st
from pypdf import PdfReader
from groq import Groq


STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
    "in", "into", "is", "it", "of", "on", "or", "that", "the", "to",
    "with", "your", "we", "our", "you", "will", "this", "their",
    "they", "who", "what", "which", "when", "where", "while",
    "must", "can", "may", "should", "including", "such", "using",
    "work", "working", "role", "position", "candidate", "candidates",
    "team", "teams", "company", "job", "responsibilities",
    "responsibility", "requirements", "requirement", "qualifications",
    "qualification", "preferred", "required", "strong", "excellent",
    "ability", "experience", "years", "year",
}

VAGUE_PHRASES = [
    "helped",
    "assisted",
    "responsible for",
    "worked on",
    "participated in",
]

ACTION_VERBS = {
    "analyzed", "analysed", "built", "created", "designed", "developed",
    "improved", "increased", "reduced", "led", "managed", "organized",
    "organised", "wrote", "implemented", "launched", "delivered",
    "identified", "automated", "coordinated", "produced", "trained",
    "resolved", "shared", "added", "cleaned", "presented", "maintained",
    "served", "supported", "taught", "researched", "negotiated",
}


def contains_term(text, term):
    """Find a complete word or phrase, ignoring capitalization."""
    escaped_term = re.escape(term.lower()).replace(r"\ ", r"\s+")
    pattern = rf"(?<![a-z0-9]){escaped_term}(?![a-z0-9])"
    return re.search(pattern, text.lower()) is not None


def extract_job_keywords(text, limit=20):
    """Find frequent, meaningful words and two-word phrases in a job description."""
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9+#.-]*", text.lower())
    useful_tokens = [
        token for token in tokens
        if len(token) > 2 and token not in STOP_WORDS
    ]

    word_counts = Counter(useful_tokens)

    phrase_counts = Counter()
    for first, second in zip(tokens, tokens[1:]):
        if (
            len(first) > 2
            and len(second) > 2
            and first not in STOP_WORDS
            and second not in STOP_WORDS
        ):
            phrase_counts[f"{first} {second}"] += 1

    common_words = [term for term, _ in word_counts.most_common(12)]
    common_phrases = [term for term, _ in phrase_counts.most_common(8)]

    keywords = []
    for term in common_phrases + common_words:
        if term not in keywords:
            keywords.append(term)

    return keywords[:limit]


def find_resume_bullets(text):
    """Find bullet-point or numbered lines extracted from the PDF."""
    bullets = []
    pattern = re.compile(r"^\s*(?:[•●▪◦*–-]|\d+[.)])\s+(.+?)\s*$")

    for line in text.splitlines():
        match = pattern.match(line)
        if match:
            bullet = match.group(1).strip()
            if len(bullet.split()) >= 5:
                bullets.append(bullet)

    return bullets


def review_bullet(bullet):
    """Give basic writing suggestions without inventing resume details."""
    notes = []
    lower_bullet = bullet.lower()

    if any(phrase in lower_bullet for phrase in VAGUE_PHRASES):
        notes.append("Replace vague wording with a specific action you performed.")
    else:
        first_word = re.match(r"[a-z]+", lower_bullet)
        if first_word and first_word.group(0) not in ACTION_VERBS:
            notes.append("Consider starting with a clear action verb.")

    if not re.search(r"\d", bullet):
        notes.append("Add a truthful number or result if you know one.")

    return notes


def check_ats_readiness(text, bullets):
    """Check basic resume structure; this is not a score from a real ATS."""
    checks = {
        "Selectable PDF text was found": bool(text.strip()),
        "Email address was found": bool(
            re.search(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", text)
        ),
        "Skills section heading was found": bool(
            re.search(
                r"(?im)^\s*(skills|technical skills|core competencies)\s*:?\s*$",
                text,
            )
        ),
        "Experience section heading was found": bool(
            re.search(
                r"(?im)^\s*(work experience|professional experience|experience|employment history|work history)\s*:?\s*$",
                text,
            )
        ),
        "Education section heading was found": bool(
            re.search(
                r"(?im)^\s*(education|academic background)\s*:?\s*$",
                text,
            )
        ),
        "Bullet points were detected": bool(bullets),
    }

    score = round(sum(checks.values()) / len(checks) * 100)
    return checks, score

def get_ai_feedback(resume_text, job_description):
    client = Groq(api_key=st.secrets["GROQ_API_KEY"])

    job_context = (
        job_description.strip()
        if job_description.strip()
        else "No job description provided. Give general resume feedback."
    )

    response = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a careful resume coach. Give specific suggestions and rewrite up to three bullets. "
                    "Never invent skills, experience, numbers, or "
                    "feedback. Never invent skills, experience, numbers, or "
                    "achievements. Only recommend adding experience the person "
                    "actually has."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Resume:\n{resume_text[:12000]}\n\n"
                    f"Job description:\n{job_context[:6000]}"
                ),
            },
        ],
        temperature=0.2,
        max_completion_tokens=1100,
    )

    return response.choices[0].message.content
@st.fragment
def resume_coach_chat():
    st.subheader("Chat with your resume coach")

    messages = st.session_state.setdefault("resume_chat_messages", [])

    for message in messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    question = st.chat_input("Ask a question about your resume")

    if question:
        messages.append({"role": "user", "content": question})

        with st.chat_message("user"):
            st.markdown(question)

        resume_context = st.session_state["chat_resume_text"]
        job_context = (
            st.session_state["chat_job_description"].strip()
            or "No job description was provided."
        )

        system_message = (
            "You are a helpful resume coach. Answer questions using the "
            "resume and job description below. Be specific, and never invent "
            "skills, experience, or achievements. Ask the user to confirm "
            "anything that is not clear.\n\n"
            f"Resume:\n{resume_context[:10000]}\n\n"
            f"Job description:\n{job_context[:5000]}"
        )

        try:
            client = Groq(api_key=st.secrets["GROQ_API_KEY"])

            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    response = client.chat.completions.create(
                        model="openai/gpt-oss-20b",
                        messages=[
                            {"role": "system", "content": system_message},
                            *messages[-8:],
                        ],
                        max_completion_tokens=600,
                    )
                    answer = response.choices[0].message.content
                    st.markdown(answer)

            messages.append({"role": "assistant", "content": answer})

        except Exception as error:
            st.error(f"Chat request failed: {error}")
def build_report(
    has_job_description,
    keyword_score,
    ats_score,
    matched_keywords,
    missing_keywords,
    ats_checks,
    bullets,
):
    lines = ["ResumeMatch AI analysis", ""]

    if has_job_description and keyword_score is not None:
        lines.append(f"Job keyword match: {keyword_score}%")
        lines.extend(["", "Job keywords found in the resume:"])
        lines.extend(f"- {term}" for term in matched_keywords or ["None found"])
        lines.extend(["", "Job keywords to review:"])
        lines.extend(f"- {term}" for term in missing_keywords or ["None found"])
    else:
        lines.append("No job description was provided; keyword comparison was skipped.")

    lines.extend(["", f"ATS readiness estimate: {ats_score}%", ""])
    lines.append("ATS-readiness checklist:")

    for check, passed in ats_checks.items():
        status = "PASS" if passed else "REVIEW"
        lines.append(f"- {status}: {check}")

    lines.extend(["", "Resume bullet feedback:"])
    if bullets:
        for bullet in bullets:
            lines.append(f"- {bullet}")
            for note in review_bullet(bullet):
                lines.append(f"  - {note}")
    else:
        lines.append("No bullet points detected.")

    lines.extend([
        "",
        "These are rule-based estimates, not a hiring decision or a score from a specific ATS.",
        "Only add skills, numbers, and achievements that are accurate.",
    ])

    return "\n".join(lines)


st.set_page_config(
    page_title="ResumeMatch AI",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

with st.sidebar:
    st.title("ResumeMatch AI")
    st.caption("Resume review workspace")
    st.divider()
    st.subheader("How it works")
    st.write("1. Upload a resume PDF.")
    st.write("2. Add a job description if you have one.")
    st.write("3. Review the available feedback.")
    st.caption("This version uses local, rule-based checks.")

st.title("Resume analyzer")
st.write("Review a resume on its own or compare it with a job description.")
st.divider()

with st.container(border=True):
    st.subheader("Start a review")

    with st.form("resume_analysis"):
        upload_column, job_column = st.columns([0.9, 1.1], gap="large")

        with upload_column:
            resume = st.file_uploader(
                "Upload your resume (PDF)",
                type=["pdf"],
                help="Use a PDF with selectable text. Scanned image-only PDFs are not supported.",
            )

        with job_column:
            job_description = st.text_area(
                "Job description (optional)",
                height=180,
                placeholder="Paste a job description here, or leave blank for a resume-only review.",
            )

        submitted = st.form_submit_button(
            "Analyze resume",
            type="primary",
            width="stretch",
        )

if submitted:
    if resume is None:
        st.warning("Please upload a resume PDF.")
    else:
        try:
            pdf = PdfReader(io.BytesIO(resume.getvalue()))

            if pdf.is_encrypted and not pdf.decrypt(""):
                raise ValueError("This PDF is password-protected.")

            resume_text = "\n".join(
                page.extract_text() or "" for page in pdf.pages
            )
        except Exception as error:
            st.error(f"Could not read this PDF: {error}")
            st.stop()

        if not resume_text.strip():
            st.error(
                "No selectable text was found. This may be a scanned PDF."
            )
            st.stop()
        st.session_state["chat_resume_text"] = resume_text
        st.session_state["chat_job_description"] = job_description
        st.session_state["resume_chat_messages"] = []
        has_job_description = bool(job_description.strip())

        if has_job_description:
            job_keywords = extract_job_keywords(job_description)
            matched_keywords = [
                term for term in job_keywords
                if contains_term(resume_text, term)
            ]
            missing_keywords = [
                term for term in job_keywords
                if term not in matched_keywords
            ]
            keyword_score = (
                round(len(matched_keywords) / len(job_keywords) * 100)
                if job_keywords
                else None
            )
        else:
            job_keywords = []
            matched_keywords = []
            missing_keywords = []
            keyword_score = None

        bullets = find_resume_bullets(resume_text)
        ats_checks, ats_score = check_ats_readiness(resume_text, bullets)

        st.header("Analysis dashboard")

        score_column, ats_column, keyword_column, bullets_column = st.columns(4)

        score_column.metric(
            "Job keyword match",
            f"{keyword_score}%" if keyword_score is not None else "N/A",
        )
        ats_column.metric("ATS readiness estimate", f"{ats_score}%")
        keyword_column.metric(
            "Job keywords found",
            f"{len(matched_keywords)} / {len(job_keywords)}"
            if has_job_description and job_keywords
            else "N/A",
        )
        bullets_column.metric("Bullets reviewed", len(bullets))

        if has_job_description:
            if keyword_score is not None:
                st.progress(keyword_score, text="Job-description keyword match")
            else:
                st.info(
                    "No keywords could be extracted from this job description."
                )
        else:
            st.info(
                "Resume-only review: add a job description whenever you want "
                "to see keyword matching."
            )

        st.progress(ats_score, text="Basic ATS-readiness checklist")

        tab_names = ["Overview"]
        if has_job_description:
            tab_names.append("Job keywords")
        tab_names.extend(["ATS checklist", "Bullet feedback"])

        tabs = st.tabs(tab_names)
        tab_by_name = dict(zip(tab_names, tabs))

        with tab_by_name["Overview"]:
            if has_job_description and keyword_score is not None:
                if keyword_score >= 80:
                    st.success(
                        "Strong keyword overlap. Review any missing terms below."
                    )
                elif keyword_score >= 60:
                    st.info(
                        "Some job-description terms match. Review the gaps and "
                        "highlight relevant experience you genuinely have."
                    )
                else:
                    st.warning(
                        "Few extracted job-description terms matched. Check "
                        "which relevant experience your resume may be missing."
                    )
            elif has_job_description:
                st.info(
                    "The app couldn't identify keywords in this job description."
                )
            else:
                st.success(
                    "Resume-only review complete. The ATS checklist and bullet "
                    "feedback are available below."
                )

            st.caption(
                "Keyword matching compares text terms, not meaning or qualifications. "
                "ATS readiness is a checklist estimate, not a score from a specific system."
            )

        if has_job_description:
            with tab_by_name["Job keywords"]:
                left_column, right_column = st.columns(2)

                with left_column:
                    with st.container(border=True):
                        st.subheader("Keywords found")
                        if matched_keywords:
                            for term in matched_keywords:
                                st.write(f"- {term}")
                        else:
                            st.write("No extracted job keywords matched.")

                with right_column:
                    with st.container(border=True):
                        st.subheader("Keywords to review")
                        if missing_keywords:
                            st.write(
                                "If these terms describe experience you have, "
                                "consider including that experience in your resume:"
                            )
                            for term in missing_keywords:
                                st.write(f"- {term}")
                        else:
                            st.write("All extracted keywords were found.")

        with tab_by_name["ATS checklist"]:
            st.write(
                "This estimate checks readable text, common resume sections, "
                "an email address, and bullet formatting."
            )

            for check, passed in ats_checks.items():
                if passed:
                    st.write(f"PASS — {check}")
                else:
                    st.write(f"REVIEW — {check}")

        with tab_by_name["Bullet feedback"]:
            if bullets:
                for bullet in bullets[:8]:
                    notes = review_bullet(bullet)

                    with st.container(border=True):
                        st.write(f"**Resume bullet:** {bullet}")

                        if notes:
                            for note in notes:
                                st.write(f"- {note}")
                        else:
                            st.write(
                                "This bullet starts with a clear action "
                                "and includes a number."
                            )

                        st.caption(
                            "Only add numbers or results that are accurate."
                        )
            else:
                st.info(
                    "No bullet points were detected. Check that the PDF has "
                    "selectable text and uses bullet or numbered lists."
                )

        report = build_report(
            has_job_description,
            keyword_score,
            ats_score,
            matched_keywords,
            missing_keywords,
            ats_checks,
            bullets[:8],
        )

        st.download_button(
            "Download analysis report",
            data=report,
            file_name="resume_match_report.txt",
            mime="text/plain",
        )
        st.subheader("AI feedback")
        with st.spinner("Groq is reviewing the resume..."):
            try:
                ai_feedback = get_ai_feedback(resume_text, job_description)
                st.markdown(ai_feedback)
                complete_report = (
                    report + "\n\nAI suggestions:\n" + ai_feedback
                )
                st.download_button(
                    "Download complete report",
                    data=complete_report,
                    file_name="resume_match_complete_report.txt",
                    mime="text/plain",
                    key="download_complete_report",
                )
            except KeyError:
                st.error(
                    "Groq API key not found. Check .streamlit/secrets.toml."
                )
            except Exception as error:
                st.error(f"Groq request failed: {error}")

        resume_coach_chat()       