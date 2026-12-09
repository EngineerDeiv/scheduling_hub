def is_source(branch: str) -> bool:
    return branch not in {"test", "prod"} and not branch.startswith("rescue/")
