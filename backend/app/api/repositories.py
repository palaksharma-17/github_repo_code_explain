from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.github_url import parse_github_url

from app.services.github_service import (
    get_repository,
    get_repository_tree
)

from app.services.file_filter import filter_repository_files


router = APIRouter(
    prefix="/api/repositories",
    tags=["Repositories"]
)


class RepositoryRequest(BaseModel):
    repo_url: str


@router.post("/analyze")
def analyze_repository(request: RepositoryRequest):

    try:
        # 1. Parse GitHub URL
        owner, repo = parse_github_url(request.repo_url)

        # 2. Get repository metadata
        repository = get_repository(owner, repo)

        # 3. Get complete repository tree
        tree = get_repository_tree(
            owner,
            repo,
            repository["default_branch"]
        )

        # 4. Filter relevant files
        filtered_files = filter_repository_files(
            tree["tree"]
        )

        # 5. Return result
        return {
            "repository": {
                "name": repository["name"],
                "owner": repository["owner"]["login"],
                "description": repository["description"],
                "language": repository["language"],
                "default_branch": repository["default_branch"],
                "stars": repository["stargazers_count"],
                "forks": repository["forks_count"],
            },
            "files": filtered_files
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve repository: {str(error)}"
        )