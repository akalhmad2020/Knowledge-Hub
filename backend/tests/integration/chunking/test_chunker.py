from app.infrastructure.chunking.chunker import TextChunker


def test_chunk_text_returns_chunks():
    text = """
    Artificial Intelligence is transforming many industries.

    Machine learning allows computers to learn patterns from data.

    Deep learning uses neural networks with multiple layers.

    Retrieval Augmented Generation combines information retrieval
    with large language models to provide more accurate answers.

    Knowledge bases can contain documents, articles, reports,
    and other useful sources of information.
    """

    chunker = TextChunker(
        chunk_size=200,
        chunk_overlap=50,
    )

    chunks = chunker.chunk_text(text)

    assert chunks
    assert all(chunk.text.strip() for chunk in chunks)


def test_chunks_do_not_exceed_chunk_size():
    text = """
    Artificial Intelligence is transforming many industries.

    Machine learning allows computers to learn patterns from data.

    Deep learning uses neural networks with multiple layers.

    Retrieval Augmented Generation combines information retrieval
    with large language models to provide more accurate answers.

    Knowledge bases can contain documents, articles, reports,
    and other useful sources of information.
    """

    chunker = TextChunker(
        chunk_size=200,
        chunk_overlap=50,
    )

    chunks = chunker.chunk_text(text)

    assert all(len(chunk.text) <= 200 for chunk in chunks)


def test_chunk_indexes_are_sequential():
    text = """
    First paragraph with some useful information.

    Second paragraph with additional useful information.

    Third paragraph with even more useful information.

    Fourth paragraph containing more content.
    """

    chunker = TextChunker(
        chunk_size=80,
        chunk_overlap=20,
    )

    chunks = chunker.chunk_text(text)

    indexes = [chunk.chunk_index for chunk in chunks]

    assert indexes == list(range(len(chunks)))


def test_zero_overlap():
    text = """
    Artificial Intelligence is transforming many industries.

    Machine learning allows computers to learn patterns from data.

    Deep learning uses neural networks with multiple layers.
    """

    chunker = TextChunker(
        chunk_size=100,
        chunk_overlap=0,
    )

    chunks = chunker.chunk_text(text)

    assert chunks
    assert all(len(chunk.text) <= 100 for chunk in chunks)


def test_overlap_is_present():
    text = (
        "Artificial intelligence is transforming many industries "
        "and changing the way people work. "
        "Machine learning allows computers to learn patterns "
        "from large amounts of data. "
        "Deep learning uses neural networks with multiple layers."
    )

    chunker = TextChunker(
        chunk_size=150,
        chunk_overlap=40,
    )

    chunks = chunker.chunk_text(text)

    assert len(chunks) >= 2

    for previous, current in zip(chunks, chunks[1:], strict=False):
        overlap = chunker._get_overlap_text(previous.text)

        if overlap:
            assert current.text.startswith(overlap)


def test_empty_text_returns_no_chunks():
    chunker = TextChunker(
        chunk_size=200,
        chunk_overlap=50,
    )

    assert chunker.chunk_text("") == []
    assert chunker.chunk_text("   ") == []


def test_long_paragraph_is_split():
    text = " ".join(
        f"This is sentence number {i} containing useful information."
        for i in range(50)
    )

    chunker = TextChunker(
        chunk_size=200,
        chunk_overlap=50,
    )

    chunks = chunker.chunk_text(text)

    assert len(chunks) > 1
    assert all(len(chunk.text) <= 200 for chunk in chunks)
