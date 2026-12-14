"""Fixed public fixture. No network clients or provider credentials."""
import json

from langchain_core.messages import AIMessage

ROLE = "Python Developer"


def jobs(page):
    rows = [dict(id=str(i), title=ROLE, location={"display_name": "Bengaluru"},
                 company={"display_name": f"Synthetic {i}"}, description="JavaScript required.",
                 redirect_url=f"https://example.org/jobs/{i}") for i in range(6)]
    return {"count": 6, "results": rows if page == 1 else []}


class SyntheticModel:
    schema = None

    def bind_tools(self, tools):
        return self

    def with_structured_output(self, schema, **kwargs):
        self.schema = schema
        return self

    def invoke(self, prompt):
        if self.schema is None:
            return AIMessage(content="", tool_calls=[dict(
                name="search_jobs", id="demo", args=dict(keyword=ROLE, page=1, results_per_page=6,
                    max_age_days=30, location="Bangalore", country_code="IN"))])
        if isinstance(self.schema, dict):
            parsed = json.loads(prompt[-1][1])
            for row in parsed["postings"]:
                row["skills"] = [dict(name="JavaScript", requirement="required",
                                      category="language", excerpt="JavaScript required.")]
                row["status"] = "ok"
                del row["description"], row["title"]
        elif self.schema.__name__ == "Interpretation":
            parsed = dict(job_role=ROLE, location=None, country_code=None, ambiguous=[])
        else:
            parsed = dict(primary_title=ROLE, alternative_titles=[], strategy="Search exact role.")
        return dict(parsed=parsed, raw=None)
