def is_source(branch: str) -> bool:
    return branch not in {"tst", "prd"} and not branch.startswith("rescue/")
