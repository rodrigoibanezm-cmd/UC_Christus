"""Strict offline comparison of minimal reference spans; never used at inference."""
def minimal_match(note, refs, expected):
    if expected is None:
        return not refs
    if len(refs) != 1:
        return False
    start, end = refs[0]
    if not 0 <= start < end <= len(note):
        return False
    quote = note[start:end]
    # A final period is allowed but extra words or unrelated clauses are not.
    return quote == expected or (not expected.endswith(".") and quote == expected + ".")
