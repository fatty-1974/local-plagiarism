from engine.result import MatchFragment, MatchType, SourceResult


def test_source_result_counts_unique_exact_and_lemma_words() -> None:
    source = SourceResult(
        document_id=1,
        filename="source.txt",
        path="/tmp/source.txt",
        percentage=0.0,
        matched_words=7,
        fragments=[
            MatchFragment(
                source_start=0,
                source_end=4,
                document_start=0,
                document_end=4,
                words=5,
                match_type=MatchType.EXACT.value,
            ),
            MatchFragment(
                source_start=10,
                source_end=14,
                document_start=3,
                document_end=7,
                words=5,
                match_type=MatchType.LEMMA.value,
            ),
        ],
    )

    assert source.exact_words == 5
    assert source.lemma_words == 3
