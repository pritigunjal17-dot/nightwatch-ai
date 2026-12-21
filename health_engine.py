
from source_scanner import fetch_python_files, fetch_requirements_file
from code_analyzer import analyze_code
from dependency_scanner import scan_remote_dependencies


def run_health_scan(repo_url, branch=None, token=None):

    repository = fetch_python_files(
        repo_url,
        branch=branch,
        token=token
    )

    if not repository["success"]:
        return {
            "success": False,
            "error": repository["error"]
        }

    # Analyze Python source code
    code_report = analyze_code(repository["files"])

    # Fetch dependencies from the selected GitHub repository
    requirements = fetch_requirements_file(
        repo_url,
        branch=branch,
        token=token
    )

    if not requirements["success"]:
        return {
            "success": False,
            "error": requirements["error"]
        }

    # Scan the repository's actual dependencies
    dependency_report = scan_remote_dependencies(
        requirements["content"]
    )

    if not dependency_report["success"]:
        return {
            "success": False,
            "error": dependency_report["error"]
        }

    high = code_report["summary"]["High"]
    medium = code_report["summary"]["Medium"]
    low = code_report["summary"]["Low"]

    vulnerabilities = dependency_report["total_vulnerabilities"]

    score = max(
        0,
        100 - (high * 15) - (medium * 7) - (low * 2)
        - (vulnerabilities * 20)
    )

    return {
        "success": True,
        "repository": repo_url,
        "branch": branch,
        "files_scanned": repository["count"],
        "health_score": score,
        "code_analysis": code_report,
        "dependency_analysis": dependency_report,
        "status": (
            "Healthy" if score >= 80
            else "Needs Attention" if score >= 50
            else "Critical"
        )
    }
# TODO: Test NightWatch AI issue detection