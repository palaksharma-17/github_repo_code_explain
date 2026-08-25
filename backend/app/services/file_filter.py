from pathlib import Path


# File extensions we currently want to analyze
ALLOWED_EXTENSIONS = {
    ".py",
    ".md",
    ".json",
    ".yaml",
    ".yml",
}


# Directories that should never be analyzed
IGNORED_DIRECTORIES = {
    ".git",
    "node_modules",
    "venv",
    ".venv",
    "__pycache__",
    "dist",
    "build",
    ".idea",
    ".vscode",
}


def should_include_file(file_path: str) -> bool:
    """
    Decide whether a repository file should be included
    in our code analysis.
    """

    path = Path(file_path)

    # Ignore files inside unwanted directories
    if any(part in IGNORED_DIRECTORIES for part in path.parts):
        return False

    # Only allow selected file extensions
    if path.suffix.lower() not in ALLOWED_EXTENSIONS:
        return False

    return True


def filter_repository_files(tree: list) -> list:
    """
    Filter GitHub's repository tree and return
    only relevant files.
    """

    filtered_files = []

    for item in tree:

        # We only want files, not directories
        if item.get("type") != "blob":
            continue

        file_path = item.get("path", "")

        if should_include_file(file_path):
            filtered_files.append(item)

    return filtered_files