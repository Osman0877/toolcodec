"""Fetch real GitHub and PyPI metrics for Claude for Open Source eligibility tracking.

Never fabricates metrics: fields unavailable via public APIs are reported explicitly.
"""

from __future__ import annotations

import argparse
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any


def _http_get_json(url: str, token: str | None = None) -> tuple[int, Any]:
    headers = {
        "User-Agent": "toolcodec-oss-tracker",
        "Accept": "application/vnd.github+json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, {"error": exc.reason}
    except urllib.error.URLError as exc:
        return 0, {"error": str(exc.reason)}


def collect_metrics(repo: str, owner: str, pypi_package: str | None) -> dict[str, Any]:
    token = os.environ.get("GITHUB_TOKEN")
    status_repo, repo_data = _http_get_json(f"https://api.github.com/repos/{repo}", token)
    status_prs, prs_data = _http_get_json(
        f"https://api.github.com/repos/{repo}/pulls?state=closed&per_page=100", token
    )
    status_ext, ext_prs_data = _http_get_json(
        f"https://api.github.com/search/issues?q=author:{owner}+type:pr+is:merged+-user:{owner}",
        token,
    )

    merged_external_prs = 0
    external_contributors: set[str] = set()
    if status_prs == 200 and isinstance(prs_data, list):
        for pr in prs_data:
            if not pr.get("merged_at"):
                continue
            author = (pr.get("user") or {}).get("login")
            if author and author.lower() != owner.lower():
                merged_external_prs += 1
                external_contributors.add(author)

    pypi_info: dict[str, Any] = {"published": False}
    if pypi_package:
        p_status, p_data = _http_get_json(f"https://pypi.org/pypi/{pypi_package}/json")
        if p_status == 200 and isinstance(p_data, dict):
            pypi_info["published"] = True
            pypi_info["latest_version"] = (p_data.get("info") or {}).get("version")
            s_status, s_data = _http_get_json(
                f"https://pypistats.org/api/packages/{pypi_package}/recent"
            )
            if s_status == 200 and isinstance(s_data, dict):
                pypi_info["recent_downloads"] = s_data.get("data")

    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "repository": repo,
        "repo_found": status_repo == 200,
        "license": (repo_data.get("license") or {}).get("spdx_id") if status_repo == 200 else None,
        "stars": repo_data.get("stargazers_count") if status_repo == 200 else None,
        "forks": repo_data.get("forks_count") if status_repo == 200 else None,
        "pushed_at": repo_data.get("pushed_at") if status_repo == 200 else None,
        "merged_external_prs": merged_external_prs,
        "unique_external_contributors": sorted(external_contributors),
        "unique_external_contributor_count": len(external_contributors),
        "author_merged_prs_external_repos": (
            ext_prs_data.get("total_count") if status_ext == 200 else None
        ),
        "pypi": pypi_info,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch real GitHub & PyPI metrics.")
    parser.add_argument("--repo", default="Osman0877/toolcodec")
    parser.add_argument("--owner", default="Osman0877")
    parser.add_argument("--pypi", default="toolcodec")
    args = parser.parse_args()

    metrics = collect_metrics(args.repo, args.owner, args.pypi)
    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
