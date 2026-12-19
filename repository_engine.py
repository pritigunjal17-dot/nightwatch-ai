
from urllib.parse import urlparse
from github import Github, GithubException


def parse_github_url(repo_url):
    parsed = urlparse(repo_url.strip())

    if parsed.netloc.lower() not in ("github.com", "www.github.com"):
        raise ValueError("Please enter a valid GitHub URL")

    parts = parsed.path.strip("/").split("/")

    if len(parts) != 2:
        raise ValueError("URL must contain owner and repository name")

    owner, repo_name = parts
    repo_name = repo_name.removesuffix(".git")

    return owner, repo_name


def inspect_repository(repo_url, token=None, branch=None):

    try:
        owner, repo_name = parse_github_url(repo_url)

        if token:
            github = Github(login_or_token=token, timeout=20)
        else:
            github = Github(timeout=20)

        repo = github.get_repo(f"{owner}/{repo_name}")

        selected_branch = branch or repo.default_branch

        branch_info = repo.get_branch(selected_branch)

        languages = repo.get_languages()

        recent_commits = []

        for commit in repo.get_commits(sha=selected_branch)[:5]:
            recent_commits.append({
                "message": commit.commit.message.split("\n")[0],
                "sha": commit.sha[:7]
            })

        root_files = repo.get_contents("", ref=selected_branch)

        file_names = [item.name for item in root_files]

        dependency_files = [
            name for name in file_names
            if name in [
                "requirements.txt",
                "pyproject.toml",
                "Pipfile",
                "package.json",
                "pom.xml",
                "Cargo.toml",
                "go.mod"
            ]
        ]

        return {
            "success": True,
            "repository": repo.full_name,
            "description": repo.description,
            "default_branch": repo.default_branch,
            "selected_branch": selected_branch,
            "stars": repo.stargazers_count,
            "open_issues": repo.open_issues_count,
            "languages": languages,
            "recent_commits": recent_commits,
            "root_files": file_names,
            "dependency_files": dependency_files
        }

    except ValueError as error:
        return {"success": False, "error": str(error)}

    except GithubException as error:
        return {"success": False, "error": str(error)}

    except Exception as error:
        return {"success": False, "error": str(error)}
