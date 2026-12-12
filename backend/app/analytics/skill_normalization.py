"""Exact whole-name aliases. Never strip significant punctuation."""
import re

GROUPS = {
    "language": ["Python", "Java", "JavaScript", "TypeScript", "C", "C++", "C#", "SQL", "R", "Go"],
    "framework": ["React", "React Native", "Angular", "Node.js", "Django", "FastAPI"],
    "database": ["PostgreSQL", "MySQL", "MongoDB"],
    "cloud": ["AWS", "Azure", "Google Cloud"],
    "devops": ["Docker", "Kubernetes", "Terraform"],
    "ai": ["Machine learning", "Deep learning"],
    "analytics": ["Microsoft Excel", "Power BI", "Tableau"],
    "soft": ["Communication", "Leadership", "Teamwork", "Problem solving"],
    "security": ["Cybersecurity"],
}
CATEGORY = {name: category for category, names in GROUPS.items() for name in names}
ALIASES = {name.casefold(): name for name in CATEGORY}
ALIASES.update({
    "js": "JavaScript", "ts": "TypeScript", "nodejs": "Node.js", "node js": "Node.js",
    "postgres": "PostgreSQL", "k8s": "Kubernetes", "ms excel": "Microsoft Excel",
    "excel": "Microsoft Excel", "amazon web services": "AWS", "google cloud platform": "Google Cloud",
    "python programming": "Python", "react.js": "React", "reactjs": "React",
    "machine-learning": "Machine learning", "deep-learning": "Deep learning",
})


def normalize(name, context=""):
    key = " ".join(name.split()).casefold()
    if key == "ml" and re.search(r"\b(machine learning|ai|neural networks?|model training)\b", context, re.I):
        return "Machine learning"
    return ALIASES.get(key, key)
