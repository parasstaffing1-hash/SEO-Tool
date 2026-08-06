from app.services.serp_parser import parse_serp_results


def test_serp_parser_detects_features():
    results = parse_serp_results(
        [
            {
                "result_type": "ai_overview",
                "title": "AI overview",
                "metadata": {"source_count": 3},
            },
            {
                "result_type": "people_also_ask",
                "title": "Questions",
                "metadata": {"question_count": 4},
            },
        ]
    )

    assert results[0].result_type == "ai_overview"
    assert results[1].result_type == "people_also_ask"
