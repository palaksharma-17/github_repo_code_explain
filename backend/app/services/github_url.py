from urllib.parse import urlparse


def parse_github_url(repo_url: str):
    parsed_url = urlparse(repo_url)

    if parsed_url.netloc.lower() not in ["github.com", "www.github.com"]:
        raise ValueError("URL must be a GitHub repository URL")

    path_parts = parsed_url.path.strip("/").split("/")

    if len(path_parts) < 2:
        raise ValueError("Invalid GitHub repository URL")

    owner = path_parts[0]
    repo = path_parts[1]

    if repo.endswith(".git"):
        repo = repo[:-4]

    return owner, repo