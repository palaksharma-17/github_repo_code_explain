import requests


GITHUB_API_URL = "https://api.github.com"


def get_repository(owner: str, repo: str):
    url = f"{GITHUB_API_URL}/repos/{owner}/{repo}"

    response = requests.get(url)

    if response.status_code == 404:
        raise ValueError("Repository not found")

    response.raise_for_status()

    return response.json() 

def get_repository_tree(owner: str, repo: str, branch: str):
    url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/git/trees/{branch}"

    params = {
        "recursive": "1"
    }

    response = requests.get(url, params=params)

    response.raise_for_status()

    return response.json()