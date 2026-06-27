import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import streamlit as st
import asyncio
import io
import re
from docx import Document as DocxDocument
from docx.shared import Pt
from fpdf import FPDF

from blog_writing_agent.core.graph import create_blog_graph
from blog_writing_agent.core.state import BlogState

st.set_page_config(page_title="Multi-Agent Blog Writer", layout="wide")

st.title("🚀 Multi-Agent Blog Writing System")
st.markdown("Generate production-grade blogs using LangGraph and DeepSeek.")

NODE_INFO = {
    "router":     ("🧭 Router",         "Deciding if research is needed..."),
    "planner":    ("🗂️ Planner",        "Designing the blog outline..."),
    "researcher": ("🔍 Researcher",     "Gathering research for each section..."),
    "writer":     ("✍️ Writer",         "Drafting section content..."),
    "imager":     ("🖼️ Image Curator",  "Suggesting images for each section..."),
    "reviewer":   ("🧐 Reviewer",       "Reviewing draft for grammar & SEO..."),
    "editor":     ("✅ Final Editor",   "Polishing and finalizing the blog..."),
}


def clean_markdown(text: str) -> str:
    """Strip stray code fences / leading-trailing junk the model sometimes adds."""
    text = text.strip()
    text = re.sub(r"^```(markdown|md)?\n?", "", text)
    text = re.sub(r"\n?```$", "", text)
    return text.strip()


def markdown_to_docx_bytes(md_text: str, title: str) -> bytes:
    doc = DocxDocument()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    doc.add_heading(title, level=0)

    for line in md_text.split("\n"):
        line = line.rstrip()
        if not line:
            continue
        if line.startswith("### "):
            doc.add_heading(line[4:], level=3)
        elif line.startswith("## "):
            doc.add_heading(line[3:], level=2)
        elif line.startswith("# "):
            doc.add_heading(line[2:], level=1)
        elif line.startswith(("- ", "* ")):
            doc.add_paragraph(line[2:], style="List Bullet")
        elif re.match(r"^\d+\.\s", line):
            doc.add_paragraph(re.sub(r"^\d+\.\s", "", line), style="List Number")
        else:
            doc.add_paragraph(line)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def markdown_to_pdf_bytes(md_text: str, title: str) -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.multi_cell(0, 10, title)
    pdf.ln(4)

    for line in md_text.split("\n"):
        line = line.rstrip()
        if not line:
            pdf.ln(3)
            continue
        if line.startswith("### "):
            pdf.set_font("Helvetica", "B", 13)
            pdf.multi_cell(0, 8, line[4:])
            pdf.set_font("Helvetica", "", 11)
        elif line.startswith("## "):
            pdf.set_font("Helvetica", "B", 15)
            pdf.multi_cell(0, 9, line[3:])
            pdf.set_font("Helvetica", "", 11)
        elif line.startswith("# "):
            pdf.set_font("Helvetica", "B", 17)
            pdf.multi_cell(0, 10, line[2:])
            pdf.set_font("Helvetica", "", 11)
        elif line.startswith(("- ", "* ")):
            pdf.multi_cell(0, 7, f"-  {line[2:]}")
        else:
            pdf.multi_cell(0, 7, line)

    return bytes(pdf.output(dest="S"))


with st.sidebar:
    st.header("Configuration")
    topic = st.text_input("Blog Topic", placeholder="e.g., The Future of Quantum Computing")
    research_toggle = st.checkbox("Enable Research", value=True)
    model_selection = st.selectbox("Select Model", ["DeepSeek-Chat", "GPT-4-Turbo"])
    generate_btn = st.button("Generate Blog")

if generate_btn and topic:
    st.info(f"Generating blog for: {topic}...")

    async def run_workflow(status_box):
        graph = create_blog_graph()
        initial_state = BlogState(topic=topic, research_required=research_toggle)
        final_result = {}

        async for step in graph.astream(initial_state):
            for node_name, output in step.items():
                if node_name in NODE_INFO:
                    label, desc = NODE_INFO[node_name]
                    status_box.write(f"✔️ {label}: {desc}")
                if isinstance(output, dict):
                    final_result.update(output)
        return final_result

    with st.status("Agents are working...", expanded=True) as status_box:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        result = loop.run_until_complete(run_workflow(status_box))
        status_box.update(label="All agents finished!", state="complete")

    st.success("Blog Generated Successfully!")

    final_blog_raw = result.get("final_blog", "")
    final_blog = clean_markdown(final_blog_raw) if final_blog_raw else "No content generated."
    safe_filename = re.sub(r"[^\w\-]+", "_", topic).strip("_")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Final Blog Preview")
        with st.container(border=True):
            st.markdown(final_blog)

    with col2:
        st.subheader("Agent Activity & Metadata")
        st.json(result)

    st.divider()
    st.subheader("📥 Export Options")

    dl_col1, dl_col2, dl_col3 = st.columns(3)

    with dl_col1:
        st.download_button(
            label="⬇️ Markdown (.md)",
            data=final_blog,
            file_name=f"{safe_filename}.md",
            mime="text/markdown",
            use_container_width=True,
        )

    with dl_col2:
        docx_bytes = markdown_to_docx_bytes(final_blog, topic)
        st.download_button(
            label="⬇️ Word (.docx)",
            data=docx_bytes,
            file_name=f"{safe_filename}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            use_container_width=True,
        )

    with dl_col3:
        pdf_bytes = markdown_to_pdf_bytes(final_blog, topic)
        st.download_button(
            label="⬇️ PDF (.pdf)",
            data=pdf_bytes,
            file_name=f"{safe_filename}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )

else:
    st.info("Enter a topic and click 'Generate Blog' to start.")
