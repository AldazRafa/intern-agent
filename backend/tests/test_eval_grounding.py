"""The independent claim checker of the grounding evaluation (#24)."""

from evaluation.grounding_eval import CVS, supported

CHUNKS = {"cv-p1-1": "Skills\nPython, HTML, CSS", "cv-p1-2": "Helped with some cloud stuff."}


def test_a_claim_needs_its_quote_in_the_named_chunk_and_its_name_in_the_quote() -> None:
    assert supported("Python", "Python, HTML, CSS", "cv-p1-1", CHUNKS)
    assert not supported("AWS", "some cloud stuff", "cv-p1-2", CHUNKS)  # name not in the quote
    assert not supported("Python", "Python, Java", "cv-p1-1", CHUNKS)  # quote not in the chunk
    assert not supported("Python", "Python, HTML, CSS", "cv-p1-9", CHUNKS)  # chunk does not exist


def test_whitespace_case_and_dashes_do_not_matter() -> None:
    assert supported("python", "PYTHON,  html,\nCSS", "cv-p1-1", CHUNKS)


def test_five_fictional_cvs() -> None:
    assert len(list(CVS.glob("*.txt"))) == 5
