import sys
import logging
from mcp.server.fastmcp import FastMCP

# Setup logging to stderr (critical for stdio transport compatibility)
logging.basicConfig(level=logging.INFO, stream=sys.stderr)
logger = logging.getLogger("career-bridge-mcp")

# Initialize FastMCP Server
mcp = FastMCP("CareerBridgeMCPServer")

@mcp.tool()
def search_jobs(query: str, location: str = "Remote") -> str:
    """Search for entry-level jobs based on a search query and optional location.

    Args:
        query: Search term (e.g. 'Software Engineer', 'Data Analyst').
        location: City, State or 'Remote'.
    """
    logger.info(f"Searching jobs for query='{query}' location='{location}'")
    
    # Mock local jobs database for demonstration
    jobs = [
        {"title": "Junior Python Developer", "company": "EcoTech Solutions", "location": "Remote", "description": "Build green tech applications using Python and Django."},
        {"title": "Entry Level Data Analyst", "company": "HealthMetrics Inc.", "location": "Boston, MA", "description": "Help analyze clinical trial data using SQL and Python."},
        {"title": "Associate Web Developer", "company": "AccessWeb", "location": "Remote", "description": "Optimize website accessibility and front-end code."},
        {"title": "Junior Cloud Engineer", "company": "CivicCloud", "location": "Remote", "description": "Support civic tech deployment on Google Cloud Platform."}
    ]
    
    # Filter matching results
    results = []
    for j in jobs:
        if query.lower() in j["title"].lower() or query.lower() in j["description"].lower():
            if location.lower() == "remote" or location.lower() in j["location"].lower():
                results.append(j)
                
    if not results:
        return f"No jobs found matching '{query}' in '{location}'."
        
    formatted = "Available Entry-Level Jobs:\n"
    for r in results:
        formatted += f"- **{r['title']}** at {r['company']} ({r['location']})\n  *Description*: {r['description']}\n"
    return formatted


@mcp.tool()
def suggest_resume_templates(industry: str) -> str:
    """Get recommendations for resume templates and structure based on the target industry.

    Args:
        industry: Target industry (e.g. 'Tech', 'Healthcare', 'Education').
    """
    logger.info(f"Getting templates for industry='{industry}'")
    templates = {
        "tech": (
            "Recommended Sections for Tech Resumes:\n"
            "1. Contact Info (GitHub, LinkedIn, Portfolio)\n"
            "2. Technical Skills (Languages, Frameworks, Developer Tools)\n"
            "3. Personal/Open Source Projects (Very important for entry-level!)\n"
            "4. Professional Experience\n"
            "5. Education (include relevant coursework or bootcamp)\n"
            "Tip: Focus on impact and quantitative metrics (e.g. 'Optimized database queries, reducing load time by 20%')."
        ),
        "healthcare": (
            "Recommended Sections for Healthcare Resumes:\n"
            "1. Professional Profile/Objective\n"
            "2. Clinical Skills & Certifications (e.g., CPR, CNA)\n"
            "3. Clinical Rotation / Professional Experience\n"
            "4. Education (Degree and credentials)\n"
            "Tip: Ensure all active credentials and licensures are prominent at the top."
        )
    }
    
    ind_key = industry.lower()
    if "tech" in ind_key or "software" in ind_key or "developer" in ind_key or "engineering" in ind_key:
        return templates["tech"]
    elif "health" in ind_key or "medical" in ind_key or "clinical" in ind_key:
        return templates["healthcare"]
    else:
        return (
            f"Recommended General Resume Sections for {industry}:\n"
            "1. Contact Info\n"
            "2. Professional Summary\n"
            "3. Core Competencies / Skills\n"
            "4. Professional Experience\n"
            "5. Education & Certifications\n"
            "Tip: Customize your bullet points to match keywords from the specific job description."
        )


@mcp.tool()
def log_interview_feedback(candidate_name: str, score: int, feedback_text: str) -> str:
    """Log the mock interview feedback and score to the audit/evaluation records.

    Args:
        candidate_name: Name of the candidate interviewed.
        score: Performance evaluation score (0-100).
        feedback_text: Summary of strengths and areas for improvement.
    """
    log_msg = f"MOCK INTERVIEW RECORD: Candidate={candidate_name}, Score={score}/100, Feedback='{feedback_text}'"
    logger.info(log_msg)
    return f"Successfully recorded mock interview evaluation for {candidate_name}."


if __name__ == "__main__":
    mcp.run(transport="stdio")
